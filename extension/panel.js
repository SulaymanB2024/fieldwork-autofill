'use strict';
const $=s=>document.querySelector(s);
const $$=s=>Array.from(document.querySelectorAll(s));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icons={
 settings:'<path d="M3 6h4m4 0h10M3 12h10m4 0h4M3 18h3m4 0h11"/><circle cx="9" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
 globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4.3" ry="9"/><path d="M3 12h18"/>',
 reload:'<path d="M20 10a8 8 0 1 0 0 5M20 4v6h-6"/>',
 go:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
 aim:'<circle cx="12" cy="12" r="7"/><path d="M12 2v5m0 10v5M2 12h5m10 0h5"/><circle cx="12" cy="12" r="1"/>',
 undo:'<path d="m8 5-5 5 5 5M4 10h10a6 6 0 0 1 0 12"/>',
 fill:'<path d="M4 6h15M4 12h9m-9 6h5m3 0 3 3 6-8"/>'
};
const svg=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]}</svg>`;
$('#settings').innerHTML=svg('settings',21);
$('#globe').innerHTML=svg('globe',16);
$('#rescan').innerHTML=svg('reload');
let stopEpoch=-1,resumeRevision=null,localSuggestions=false,resumeName=null,profile={},memory=[],tab=null,data=null,filter='all',busy=false,route='app',dirty=false,notice,epoch=0,problem='',lastAction='';
let editingBase='',pendingPdf=null,readingPdf=false,pdfSequence=0,ownSave='',saving=false;
// Object order in chrome.storage can differ from the editor. Compare all saved
// values before dispatch and before replacing an older draft from another panel.
const snapshot=value=>JSON.stringify(value,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
  ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
const identityFields=['email','firstName','lastName','fullName','schoolEmail'];
const identityPart=(p,k)=>String(p[k]||'').trim().toLowerCase();
const sameOwner=(a,b)=>identityFields.every(k=>identityPart(a,k)===identityPart(b,k));
// A fresh selection belongs to a draft. Blank fields can be completed before
// Save. Existing identifying facts, including extracted ones, must stay put.
const acceptsDraft=(owner,next)=>identityFields.every(k=>!identityPart(owner,k)||identityPart(owner,k)===identityPart(next,k));
const noDocument={resume:null,resumeName:null,resumeText:null,resumeRevision:null};
const lockedEdit=fn=>navigator.locks.request('fieldwork-profile-edit',fn);
const displayedAnswers=new WeakMap();
// All profile and answer writes share the same lock across extension windows.
// Re-read inside it so another student's data can never be restored by a stale
// click, and unrelated answers added elsewhere survive a local confirmation.
async function editSaved(change){
  const expected=snapshot(profile);
  return lockedEdit(async()=>{
    const saved=await chrome.storage.local.get(['profile','memory','localSuggestions']);
    if(expected!==snapshot(saved.profile||{})||expected!==snapshot(profile))
      throw Error('Profile changed in another window. Check the saved details.');
    return change(FWLearn.prune(saved.memory||[]),!!saved.localSuggestions);
  });
}
async function editAnswers(change){
  await editSaved(async(live,enabled)=>{
    const next=change(live,enabled).slice(0,100);
    await chrome.storage.local.set({memory:next});
    memory=next;
  });
}
const labels={
 firstName:'First name',lastName:'Last name',preferredName:'Preferred name',middleName:'Middle name',fullName:'Full legal name override',
 schoolEmail:'Student email',student:'Currently a student',degreeLevel:'Degree level',expectedGraduation:'Expected graduation',email:'Personal email',phone:'Phone with calling code',phoneCode:'Calling code, e.g. +1',phoneCountry:'Phone country',
 location:'Location, e.g. Boston, MA',address:'Street address',address2:'Apartment or suite',city:'City',state:'State or province',postalCode:'Postal code',country:'Country',
 linkedin:'LinkedIn URL',github:'GitHub URL',website:'Website',portfolio:'Portfolio URL',
 company:'Company',jobTitle:'Job title',yearsExperience:'Years of experience',school:'School or university',schoolCountry:'School country',graduationTerm:'Graduation term, e.g. Spring 2028',degree:'Degree',major:'Field of study',gpa:'GPA',gpaScale:'GPA scale, e.g. 4.0',startDate:'Start month',endDate:'End month',current:'I currently work here',description:'Description'
};
const groups=[
 ['Identity & contact','firstName lastName preferredName middleName fullName email phone phoneCode phoneCountry'],
 ['Academic details','schoolEmail student degreeLevel expectedGraduation'],
 ['Location','location country state city postalCode address address2'],
 ['Links','linkedin github website portfolio'],['Current role','company jobTitle yearsExperience']
];
const rows={experience:'company jobTitle location startDate endDate current description',education:'school schoolCountry degree major startDate endDate graduationTerm gpa gpaScale'};
function notify(msg,ms=4000){
  clearTimeout(notice);$('#notification').hidden=false;$('#notification').textContent=msg;
  notice=setTimeout(()=>$('#notification').hidden=true,ms);
}
function btn(action,txt,css='primary',attrs=''){return `<button type="button" data-action="${action}" class="${css}" ${attrs}>${txt}</button>`}
function foot(html,caption=''){
  $('#actions').innerHTML=html?`<div class="pair">${html}</div>${caption?`<div class="sub">${esc(caption)}</div>`:''}`:'';
}
function inp(key,val=''){
  const label=labels[key],attr=`data-prop="${key}"`,v=esc(val);
  if(key==='student')return `<label>${label}<select ${attr}><option value="">Unspecified</option><option ${val===true||val==='Yes'?'selected':''}>Yes</option><option ${val===false||val==='No'?'selected':''}>No</option></select></label>`;
  if(key==='current')return `<label class="check"><input type="checkbox" ${attr} ${val===true?'checked':''}>${label}</label>`;
  const type=({schoolEmail:'email',expectedGraduation:'month',email:'email',phone:'tel',yearsExperience:'number',linkedin:'url',website:'url',github:'url',portfolio:'url',startDate:'month',endDate:'month'})[key]||'text';
  return `<label>${label}${key==='description'?`<textarea rows="3" maxlength="3000" ${attr}>${v}</textarea>`:`<input type="${type}" value="${v}" maxlength="300" ${key==='yearsExperience'?'min="0" max="100" step="any"':''} ${attr}>`}</label>`;
}
function record(type,r,index){
  return `<div class="stack named" data-record="${type}"><div class="spaced"><b>${type==='experience'?'Role':'School'} ${index+1}</b>${btn('remove','Remove','textButton')}</div>${rows[type].split(' ').map(k=>inp(k,r[k])).join('')}</div>`;
}
function editor(p){
  editingBase=snapshot(profile);
  $('#editor').innerHTML=groups.map(([title,keys],i)=>`<details ${i===0?'open':''}><summary>${title}</summary><div class="stack">${keys.split(' ').map(k=>inp(k,p[k])).join('')}</div></details>`).join('')+
  Object.keys(rows).map(type=>`<details><summary>${type==='experience'?'Work history':'Education'}</summary><div class="stack"><div class="sub">Add the latest record first. Add missing rows on the application before filling.</div><div data-rows="${type}">${Array.isArray(p[type])?p[type].map((r,i)=>record(type,r||{},i)).join(''):''}</div>${btn('add:'+type,'+ Add '+(type==='experience'?'role':'school'),'secondary')}</div></details>`).join('');
}
function collect(){
  const p={};
  const get=(e,obj)=>{
    const val=e.type==='checkbox'?e.checked:e.value.trim();
    if(val!=='')obj[e.dataset.prop]=e.dataset.prop==='student'?val==='Yes':val;
  };
  for(const e of $$('#editor [data-prop]'))if(!e.closest('[data-record]'))get(e,p);
  for(const type of Object.keys(rows)){
    const a=$$('[data-record="'+type+'"]').map(el=>{const obj={};el.querySelectorAll('[data-prop]').forEach(e=>get(e,obj));if(obj.current)delete obj.endDate;return obj}).filter(obj=>Object.keys(obj).some(k=>k!=='current'));
    if(a.length)p[type]=a;
  }
  return p;
}
// Answers asked once and used on every site.
const askTitles={work:'Work',family:'Family',declare:'Usual declarations',personal:'About you',optional:'If you want'};
const askNotes={personal:'Fieldwork never guesses these. Leave any blank and it will stop and ask you on the form.',declare:'These are set to the usual answers. Change any that are wrong for you.'};
function askRow(a,v){
  if(a.options&&a.options.length===2)return `<div class="ask" role="group" aria-label="${esc(a.label)}"><span>${esc(a.label)}</span><span class="seg">${a.options.map(o=>`<label><input type="radio" name="ask-${a.key}" value="${esc(o)}" data-ask="${a.key}" ${v===o?'checked':''}><span>${esc(o)}</span></label>`).join('')}</span></div>`;
  if(a.options)return `<label class="ask"><span>${esc(a.label)}</span><select data-ask="${a.key}"><option value="">${a.value?'Choose':'Ask me'}</option>${a.options.map(o=>`<option ${v===o?'selected':''}>${esc(o)}</option>`).join('')}</select></label>`;
  return `<label>${esc(a.label)}${a.hint?`<div class="sub">${esc(a.hint)}</div>`:''}<input type="${a.date?'date':'text'}" data-ask="${a.key}" maxlength="300" value="${esc(v||'')}"></label>`;
}
function showUsual(){
  const saved=profile.answers||{},now=saved.confirmed?saved:{...FWBank.defaults(),...saved};
  $('#asks').innerHTML=Object.entries(askTitles).map(([g,title])=>`<div class="card asks"><h3>${title}</h3>${askNotes[g]?`<div class="sub">${askNotes[g]}</div>`:''}${FWBank.asks.filter(a=>a.group===g).map(a=>askRow(a,now[a.key])).join('')}</div>`).join('');
}
async function saveUsual(){
  const answers={confirmed:new Date().toISOString().slice(0,10)};
  for(const e of $$('#asks [data-ask]')){
    if(e.type==='radio'&&!e.checked)continue;
    const v=e.value.trim();if(v)answers[e.dataset.ask]=v;
  }
  await lockedEdit(async()=>{
    const saved=(await chrome.storage.local.get('profile')).profile||{};
    if(snapshot(saved)!==snapshot(profile))throw Error('Another panel changed the profile. Open your answers again.');
    const next={...profile,answers};
    ownSave=snapshot(next);
    await chrome.storage.local.set({profile:next});
    profile=next;editingBase=snapshot(profile);
  });
  data=null;navigate('app');notify('Saved. Used on every site from now on.',2600);
  await inspect();
}
function navigate(to,deferAppRender=false){
  if(busy||guiding)return;
  if(to!=='app')clearReview();
  route=to;for(const id of ['app','profile','usual','manage'])$('#'+id).hidden=id!==to;
  $('#fillTab').setAttribute('aria-pressed',to==='app');$('#profileTab').setAttribute('aria-pressed',to==='profile');
  if(to==='profile'){
    if(!dirty)editor(profile);showResume();
    foot(btn('discard','Reload saved','secondary')+btn('save','Save profile '+svg('go')),'Changing your name or email clears the previous PDF and saved answers.');
  }else if(to==='usual'){
    showUsual();
    foot(btn('back','Later','secondary')+btn('saveUsual','Looks right '+svg('go')),'You check everything again before you submit.');
  }else if(to==='manage'){
    foot(btn('back','Back to application','secondary'));
    $('#localSuggestions').checked=localSuggestions;
    const learned=localSuggestions?FWIntelligence.fit(memory,profile).documents:0;
    $('#learningCount').textContent=localSuggestions?
      'Learning from '+learned+' confirmed page'+(learned===1?'':'s')+'.':'Cross-site learning is off.';
    $('#saved').innerHTML=memory.map((x,i)=>`<div class="card"><div class="sub">${esc(x.scope)}</div><h3>${esc(x.label)}</h3>${x.link?'<p class="sub">'+esc(labels[x.link])+' · '+Number(x.votes)+'/2 confirmations · '+(x.auto&&x.votes>=2?'Linked':'Review')+'</p>':''}<div class="row"><span>${esc(x.value)}</span>${btn('delete:'+i,'Forget','textButton')}</div></div>`).join('')||'<div class="card sub">No saved answers.</div>';
    $$('#saved [data-action]').forEach((el,i)=>displayedAnswers.set(el,memory[i]));
  } else if(!deferAppRender)render();
  window.scrollTo(0,0);
}
async function saveProfile(){
  if(saving)return;
  if(readingPdf)return notify('Wait for the PDF check before saving.');
  for(const e of $$('#editor [data-prop]')){
    if(!e.checkValidity()){e.closest('details').open=true;e.focus();e.reportValidity();return}
  }
  const next=collect();if(!Object.keys(next).length)return notify('Add a name or another fact before saving.');
  if(pendingPdf&&!acceptsDraft(pendingPdf.owner,next))return notify('Identity changed. Choose the PDF again or discard the selection before saving.',7000);
  // Usual answers belong to one person. A new name or email starts them over.
  if(profile.answers&&sameOwner(profile,next))next.answers=profile.answers;
  const pending=pendingPdf;
  saving=true;
  try{
    const switched=await lockedEdit(async()=>{
      const saved=await chrome.storage.local.get(['profile','memory','resumeRevision']);
      if(snapshot(saved.profile||{})!==editingBase||(saved.resumeRevision||null)!==resumeRevision)
        throw Error('Another panel changed the profile or PDF. Reload saved details before editing.');
      const changed=!sameOwner(saved.profile||{},next);
      const retained=changed?[]:FWIntelligence.forget(saved.memory||[],next);
      const doc=pending?{resume:pending.file,resumeName:pending.file.name,resumeText:pending.text||null,resumeRevision:pending.revision}
        :changed?noDocument:{};
      ownSave=snapshot(next);
      // One storage change. A different profile can never inherit the previous
      // file, even briefly between a profile update and a separate removal.
      await chrome.storage.local.set({profile:next,memory:retained,...doc});
      if('resumeName' in doc){resumeName=doc.resumeName;resumeRevision=doc.resumeRevision}
      memory=retained;profile=next;editingBase=snapshot(profile);
      return changed;
    });
    pendingPdf=null;dirty=false;data=null;navigate('app');
    notify(switched&&!resumeName?'Profile saved. Choose a PDF for this profile when ready.':'Profile saved on this device.',2500);
    await inspect();
  }finally{saving=false;ownSave=''}
}
const statuses={ready:'Ready',filled:'Filled',suggested:'Confirm first',essay:'Writing',preserved:'Kept',review:'Review',file:'Attachment',undone:'Undone',covered:'Not needed'};
const usual=()=>!!profile.answers?.confirmed;
// Once the student has set their usual answers, an optional box with nothing to put in it is not a task.
const spare=f=>usual()&&f.status==='review'&&!f.required&&!f.value&&!f.quickChoice&&['unknown','fact'].includes(f.policy)&&['text','textarea','url'].includes(f.kind);
const pending=f=>['suggested','review','file'].includes(f.status)&&!spare(f);
const manualRequired=f=>f.required&&(pending(f)||f.status==='essay');
let guideAfter='',guiding=false,guideToken='';
const rowKey=f=>f.documentId+'/'+f.id;
// Only ordinary, unanswered text editors have a document-local draft token.
// The rendered editor and any hidden draft live only in the current panel.
let reviewDrafts=new Map();
function clearReview(){
  reviewDrafts.clear();
  $('#review').innerHTML='';
}
// Only group explicit, required work authorization and sponsorship choices
// already admitted by the page engine. Never infer an answer from another row.
function directQuestion(f){
  if(!f.required||f.policy!=='manual'||!f.scope||!f.documentId||!f.id||
     !['radio','toggle','select'].includes(f.kind)||
     !(f.status==='review'&&f.quickChoice||f.status==='filled'&&f.confirmedChoice&&f.proof))return false;
  const q=FWLearn.norm(f.label).replace(/[?*.\s]+$/g,'');
  return /^are you (?:currently |legally |currently legally )?authori[sz]ed to work in (?:the )?(?:u\.?s(?:\.?a)?|united states(?: of america)?|canada|uk|united kingdom|australia|india|germany|ireland)$/.test(q)||
    /^(?:will|do) you (?:now or in the future,? |currently )?(?:need|require) (?:employment |work )?(?:visa )?sponsorship(?: now(?: or in the future)?| in the future| for employment)?$/.test(q);
}
function decisionSet(fields){
  if(!['pending','all'].includes(filter)||!completeRead(data))return [];
  const rows=fields.map((f,i)=>[f,i]).filter(([f])=>directQuestion(f));
  if(rows.length<2||new Set(rows.map(([f])=>f.label)).size!==rows.length||
     rows.some(([f])=>f.documentId!==rows[0][0].documentId||f.frameId!==rows[0][0].frameId||
       f.scope!==rows[0][0].scope))return [];
  return rows;
}
function decisionMarkup(rows){
  const open=rows.some(([f])=>f.quickChoice);
  return '<section class="card decisions" aria-labelledby="decisions-title">'+
    '<h2 id="decisions-title">Your answers · Required</h2>'+
    (open?'<div class="sub" id="decision-help">Sites may save each answer immediately. Fieldwork won’t remember it. Focus a question and press Y or N, or use its buttons.</div>':'')+
    rows.map(([f,i])=>{
      const named='role="group" aria-labelledby="question-'+i+'"';
      const title='<h3 id="question-'+i+'">'+esc(f.label)+'</h3>';
      if(f.confirmedChoice)return '<article class="decision" data-receipt="'+i+'" tabindex="-1" '+named+'>'+
        title+'<div class="confirmed" role="status">'+esc(f.value)+' · Checked on page</div></article>';
      return '<article class="decision" data-question="'+i+'" tabindex="0" '+named+
        ' aria-keyshortcuts="Y N" aria-describedby="decision-help">'+title+
        '<div class="pair toolbar"><div class="pair" data-choice>'+['Yes','No'].map(value=>btn('decide:'+i+':'+value,value,'secondary')).join('')+'</div>'+
        btn('focus:'+i,svg('aim'),'icon','aria-label="Show field on page" title="Show on page"')+'</div></article>';
    }).join('')+'</section>';
}
function reviewCards(fields,sorted,model){
  const old=reviewDrafts,seen=new Set(),duplicates=new Set();
  reviewDrafts=new Map();
  for(const f of fields){
    const key=rowKey(f);
    if(seen.has(key))duplicates.add(key);
    seen.add(key);
  }
  const clean=tab?.id&&tab.url&&!data.cancelled&&!data.interrupted&&!data.blockedSubmission&&
    !data.errors?.length&&!data.blocked?.length;
  let owner;
  // Check hidden cards as well. A dropped or changed prompt cannot recover
  // its former answer when a later filter makes it visible again.
  if(clean)for(const f of fields){
    if(f.status!=='review'||f.policy!=='unknown'||!['text','email','tel','url'].includes(f.kind)||
       !Array.isArray(f.options)||f.options.length||f.quickChoice||f.learned||f.explicitLink||
       !f.documentId||!f.id||!Number.isInteger(f.frameId)||f.frameId<0||
       !Number.isSafeInteger(f.draftToken)||f.draftToken<1||duplicates.has(rowKey(f)))continue;
    owner??=snapshot([tab.id,tab.url,profile,localSuggestions]);
    const key=rowKey(f),prior=old.get(key);
    const proposal=model?.predict(f);
    const shape=snapshot([f,proposal,memory.find(x=>x.id===f.memoryId&&x.expires>Date.now())]);
    const entry={owner,shape,proposal};
    if(prior?.owner===owner&&prior.shape===shape){
      const input=prior.card?.querySelector('[data-value]');
      const optedOut=f.source==='saved'&&prior.card?.querySelector('[data-remember]')?.checked===false;
      // Store an explicit empty edit just like any other text. Never transfer
      // approval to remember, teach, link, attach, or submit anything.
      if(input&&(prior.value!==undefined||input.value!==(f.value||'')||optedOut))entry.value=input.value;
      else entry.value=prior.value;
    }
    reviewDrafts.set(key,entry);
  }
  const group=clean&&!duplicates.size?decisionSet(fields):[],members=new Set(group.map(([f])=>f));
  let shown=false;
  $('#review').innerHTML=sorted.map(([f,i])=>{
    if(members.has(f)){
      if(shown)return '';
      shown=true;
      return decisionMarkup(group);
    }
    const entry=reviewDrafts.get(rowKey(f));
    return fieldCard(f,i,entry?entry.proposal:model?.predict(f));
  }).join('');
  if(!reviewDrafts.size)return;
  for(const button of $$('#review [data-action^="apply:"]')){
    const f=fields[Number(button.dataset.action.slice(6))];
    if(!f)continue;
    const entry=reviewDrafts.get(rowKey(f));
    if(!entry)continue;
    const card=button.closest('article');
    if(!card)continue;
    entry.card=card;
    if(entry.value===undefined)continue;
    card.querySelector('[data-value]').value=entry.value;
    const link=card.querySelector('[data-link]'),details=card.querySelector('details.answer');
    if(link)link.value='';
    if(details)details.open=true;
    for(const control of card.querySelectorAll('[data-remember],[data-auto]'))control.checked=false;
    button.insertAdjacentHTML('beforebegin','<div class="sub">Unsaved draft. Review and confirm to fill.</div>');
  }
}
function fieldCard(f,i,proposal=null){
  const saved=f.source==='saved',family=f.policy==='suggest';
  let html=`<div class="qhead"><div><span class="status ${esc(f.status)}">${statuses[f.status]||'Review'}${f.required?' · Required':''}</span><h3>${esc(f.label)}</h3></div>${btn('focus:'+i,svg('aim'),'icon','aria-label="Show field on page" title="Show on page"')}</div>`;
  if((f.said||f.value)&&f.status!=='suggested')html+=`<div class="value">${esc(f.said||f.value)}</div>`;
  html+=`<div class="sub">${esc(f.reason)}${f.record!=null&&f.record>=0?' · Record '+(f.record+1):''}</div>`;
  if(f.quickChoice&&f.status==='review'){
    html+='<div class="answer stack" data-choice><div class="sub">Your choice goes on the page now. Fieldwork won’t remember it.</div><div class="pair">'+
      ['Yes','No'].map(x=>btn('decide:'+i+':'+x,'Answer '+x,'secondary')).join('')+'</div></div>';
  }
  if(f.status==='file')html+=`<div class="answer stack"><div class="sub">The website can receive your file immediately. PDF only, up to 5 MB.</div>${resumeName?'<div class="sub">Saved · '+esc(resumeName)+'</div>':''}<label>${resumeName?'Or choose another PDF':'Résumé'}<input type="file" accept=".pdf,application/pdf" data-file></label>${btn('attach:'+i,'Attach to this page','secondary')}</div>`;
  if((family||f.policy==='unknown')&&pending(f)&&!['checkbox','file','combo','rich','radiogroup'].includes(f.kind)){
    const answer=f.options?.length?`<select data-value><option value="">Choose…</option>${f.options.map(x=>`<option ${x===f.value?'selected':''} value="${esc(x)}">${esc(x)}</option>`).join('')}</select>`:`<input maxlength="500" data-value value="${esc(f.value)}">`;
    const link=f.learnable?.length?`<label>Link to profile<select data-link><option value="">Manual answer</option>${f.learnable.map(k=>`<option value="${esc(k)}" ${f.link===k?'selected':''}>${esc(labels[k])}</option>`).join('')}</select></label><label class="check"><input type="checkbox" data-auto>Autofill this exact question after two confirmations on this site</label>`:'';
    const c=`<div class="answer stack">${link}<label>${family?'Suggested answer':'Your answer'}${answer}</label>
    ${f.memoryId?'<label class="check"><input type="checkbox" data-remember '+(saved?'checked':'')+'>Remember suggestion on this site for 30 days</label>':'<div class="sub">Employer unclear. This answer stays on this page.</div>'}
    ${btn('apply:'+i,'Confirm and fill','secondary')}</div>`;
    if(proposal){
      html+=`<div class="answer stack" data-proposal><strong>Suggested from ${proposal.support} confirmed pages</strong>
        <div class="sub">${esc(labels[proposal.key])}</div><div class="value">${esc(profile[proposal.key])}</div>
        ${btn('suggest:'+i,'Review suggestion','secondary')}</div>`;
    }
    html+=family||saved?c:`<details class="answer"><summary>Answer here</summary>${c}</details>`;
  }
  return `<article class="card">${html}</article>`;
}
// A file is never part of an ordinary fill. Offer a separate, explicit action
// only for the one required standalone résumé on the reviewed top document.
function uniqueResume(result){
  if(!result||result.cancelled||result.blockedSubmission||result.errors?.length||result.blocked?.length)return null;
  const matches=result.fields.filter(x=>x.kind==='file'&&x.key==='resume');
  const f=matches[0];
  return matches.length===1&&f.status==='file'&&f.frameId===0&&f.documentId?f:null;
}
async function savedPdf(){
  const {resume,resumeRevision:revision,profile:saved}=await chrome.storage.local.get(['resume','resumeRevision','profile']);
  if(!resume||!resumeRevision||resume.name!==resumeName||revision!==resumeRevision||snapshot(saved||{})!==snapshot(profile))
    throw Error('Profile or PDF changed. Reopen Fieldwork and review the selected file.');
  return resume;
}
function render(){
  if(route!=='app')return;
  const fields=data?.fields||[],count=fn=>fields.filter(fn).length;
  const filled=count(f=>f.status==='filled'),ready=count(f=>f.status==='ready'),review=count(pending),essays=count(f=>f.status==='essay'),kept=count(f=>f.status==='preserved');
  const profileReady=Object.keys(profile).length>0;
  const sum=$('#summary');
  $('#domain').textContent=tab?.url&&/^https?:/.test(tab.url)?new URL(tab.url).hostname:'Current tab';
  $('#warning').innerHTML='';$('#filters').innerHTML='';$('#review').innerHTML='';
  if(!profileReady||!fields.length&&!(busy&&lastAction==='scan'))reviewDrafts.clear();
  $('#rescan').disabled=busy;
  if(!profileReady){
    sum.innerHTML='<div class="lead"><div class="sub">Welcome to Fieldwork</div><h1>Fill once. Review here.</h1><p class="hint">Start with your contact details. Add work history and education whenever you’re ready.</p></div><h2>How it works</h2><div class="card"><h3>1. Open an application</h3><p>Click the toolbar icon to let Fieldwork read this tab.</p><h3>2. Check the preview</h3><p>See which blank fields match your profile. Existing answers stay in place.</p><h3>3. Fill and review</h3><p>Confirm suggestions and finish personal declarations yourself. You control submission.</p></div>';
    return foot(btn('setup','Set up my profile '+svg('go')),'Local storage · No sign-in required');
  }
  if(!data||!fields.length){
    sum.innerHTML=`<div class="lead"><div class="sub">${esc(profile.firstName||'Profile saved')}</div><h1>${busy?'Checking this page…':problem?'Page access needed':data?'No accessible fields':'Ready to scan'}</h1><p class="hint">${esc(problem||'Open an application and click the Fieldwork toolbar icon. If the form loads in stages, scan again after each step.')}</p></div>`;
  }else{
    const post=lastAction==='fill',k=post?filled:ready,n=fields.length;
    sum.innerHTML=`<div class="lead"><div class="summary"><div><div class="sub">${post?'Read back on this page':'Application preview'}</div><h1>${k} ${post?'filled':'ready to fill'}</h1></div><div class="ring" style="--pct:${k*100/n}%"><div>${k}/${n}</div></div></div><div class="counts">${[[review,'Review'],[kept,'Kept'],[essays,'Writing']].map(([v,l])=>`<div><strong>${v}</strong><span class="sub">${l}</span></div>`).join('')}</div></div>`;
    if(!usual()&&!busy){
      // Name the gain on this page. A question counts only when the usual answers cover it.
      const more=count(f=>['review','suggested'].includes(f.status)&&FWBank.concept(f.label,{options:(f.options||[]).map(label=>({label}))}));
      if(more||count(f=>['review','suggested'].includes(f.status)&&f.kind!=='file'))sum.insertAdjacentHTML('beforeend',`<div class="card stack" id="askOnce"><div><h3>${more>1?`Employers ask ${more} of these every time`:'Employers ask the same questions every time'}</h3><div class="sub">Answer them once and Fieldwork fills them on every site.</div></div>${btn('usual','Set my usual answers','secondary')}</div>`);
    }
    const checks=post?fields.map((f,i)=>[f,i]).filter(([f])=>f.status==='filled'&&f.check):[];
    if(checks.length)sum.insertAdjacentHTML('beforeend',`<div class="card" id="checks"><h3>Check these ${checks.length}</h3><div class="sub">Filled from your usual answers. Fix any that don’t fit this employer.</div>${checks.map(([f,i])=>`<div class="checkrow"><div><div class="sub">${esc(f.label)}</div><b>${esc(f.said||f.value)}</b></div>${btn('focus:'+i,svg('aim'),'icon','aria-label="Show field on page" title="Show on page"')}</div>`).join('')}</div>`);
    const groups=[['all','All',()=>true],['pending','Review',pending],['profile',post?'Filled':'Ready',f=>post?f.status==='filled':f.status==='ready'],['essay','Writing',f=>f.status==='essay'],...(usual()?[['spare','Optional',spare]]:[])];
    if(!count(groups.find(g=>g[0]===filter)?.[2]||(()=>false)))filter='all';
    $('#filters').innerHTML=groups.filter(([k,l,fn])=>count(fn)>0).map(([k,l,fn])=>btn('filter:'+k,l+' '+count(fn),'','aria-pressed="'+(filter===k)+'"')).join('');
    const fn=groups.find(g=>g[0]===filter)[2];
    const sorted=fields.map((f,i)=>[f,i]).filter(([f])=>fn(f)).sort(([a],[b])=>Number(b.status==='suggested')-Number(a.status==='suggested')||Number(b.required)-Number(a.required));
    const model=localSuggestions?FWIntelligence.fit(memory,profile):null;
    reviewCards(fields,sorted,model);
  }
  const warnings=[];
  if(data?.cancelled)warnings.push('Stopped. Check any edits already made.');
  if(data?.blocked?.length)warnings.push('An embedded application may need its own tab. Open the employer’s direct application link and click Fieldwork there.');
  if(data?.errors?.length)warnings.push('Part of this page could not be read.');
  if(data?.lostAnswers)warnings.push('An earlier answer could no longer be verified. Check the updated form.');
  if(fields.some(f=>f.status==='suggested'))warnings.push('Check the family employment answer. A suggested “No” is still unconfirmed.');
  if(kept&&lastAction==='undo')warnings.push('Later edits and uploads may remain. Review the page.');
  $('#warning').innerHTML=warnings.map(x=>`<div class="note">${esc(x)}</div>`).join('');
  const undo=data?.undos?btn('undo',svg('undo')+' Undo','secondary','title="Undo last native field changes"'):'';
  const left=count(manualRequired);
  if(busy)foot(btn('cancel','Stop','secondary'),'Checking the page…');
  else if(left&&!ready&&lastAction==='fill')
    foot(undo+btn('nextRequired','Next required '+svg('go')),'Skip answered fields · Scan again after the form changes.');
  else if(ready&&lastAction!=='fill'&&resumeName&&resumeRevision&&uniqueResume(data))
    foot(btn('fill','Skip résumé','secondary')+btn('fillPdf',svg('fill')+' Fill '+ready+' + résumé'),'Sites may autosave. Fieldwork never submits.');
  else foot(undo+(ready?btn('fill',svg('fill')+' Fill '+ready+' blank'+(ready===1?'':'s')):btn('scan',svg('reload')+' Scan again')),ready?'Sites may autosave. Fieldwork never submits.':'Review the page before you submit.');
}
async function current(){return (await chrome.tabs.query({active:true,currentWindow:true}))[0]}
let undoTrail;
async function send(options,withProfile=true){
  if(!tab?.id)throw Error('Choose an application tab first.');
  const bound=tab,requestEpoch=epoch;
  const expected=withProfile?snapshot(profile):null;
  const [target,saved]=await Promise.all([current(),withProfile?
    chrome.storage.local.get(['profile','memory','localSuggestions']):null]);
  if(tab!==bound||requestEpoch!==epoch||bound.id!==target?.id||bound.url!==target?.url)throw Error('Tab changed. Scan again.');
  if(saved&&(expected!==snapshot(saved.profile||{})||expected!==snapshot(profile)))throw Error('Profile changed. Scan again.');
  if(saved){
    memory=FWLearn.prune(saved.memory||[]);
    localSuggestions=!!saved.localSuggestions;
  }
  if(undoTrail?.tabId===tab.id&&['scan','fill','apply','decide','undo'].includes(options.mode))
    options={...options,undoTrail};
  if(['fill','apply','decide','undo'].includes(options.mode))undoTrail=undefined;
  const r=await chrome.runtime.sendMessage({op:'run',tabId:tab.id,profile:withProfile?profile:{},options:{targetURL:tab.url,memory:withProfile?memory:[],localSuggestions:withProfile&&localSuggestions,...options}});
  if(tab===bound&&epoch===requestEpoch&&(r?.undoTrail||r?.error))undoTrail=r?.undoTrail;
  if(!r||r.error)throw Error(r?.error||'Open the toolbar extension again to reconnect.');
  return r;
}
async function inspect(initialTab){
  if(busy||guiding||!Object.keys(profile).length)return;
  guideAfter='';
  const run=++epoch;busy=true;data=null;problem='';lastAction='scan';filter='all';
  try{
    const selected=initialTab??await current();
    if(epoch!==run)return;
    tab=selected;render();
    const r=await send({mode:'scan'});
    if(epoch===run)data=r;
  }
  catch(e){if(epoch===run)problem=e.message}
  finally{if(epoch===run){busy=false;render()}}
}
async function guide(){
  if(guiding||busy||!data)return;
  const list=data.fields.filter(f=>f.required),base=data,session=epoch;
  const start=list.findIndex(f=>rowKey(f)===guideAfter)+1;
  // Rotate before grouping. On wrap the same document can appear twice,
  // separated by another frame whose questions come first.
  const queue=list.slice(start).concat(list.slice(0,start));
  const changed='The question changed. Scan the page again.';
  if(queue.some(f=>!f.id||!f.documentId)||new Set(queue.map(rowKey)).size!==queue.length)return notify(changed);
  const stale=()=>session!==epoch||data!==base||route!=='app';
  guideToken=crypto.randomUUID();guiding=true;
  try{
    for(let n=0;n<queue.length;){
      if(stale())return;
      const {documentId,id}=queue[n];
      const first=n;
      while(n<queue.length&&queue[n].documentId===documentId)n++;
      const ids=queue.slice(first,n).map(f=>f.id);
      const result=await send({mode:'focus',skipAnswered:true,documentId,id,ids,guideToken},false);
      if(stale())return;
      if(result.blockedSubmission)return notify('A submit event was blocked. Check the page.');
      if(result.interrupted||result.cancelled)return notify('Navigation stopped. Check the active field.');
      // Accept only a full answered run or an answered prefix followed by
      // precisely one confirmed focus, all in the requested document.
      const fields=result.fields;
      if(result.frames!==1||!Array.isArray(result.errors)||result.errors.length||
         result.blockedSubmission!==false||result.interrupted!==false||result.cancelled!==false||
         !Array.isArray(fields)||!fields.length||fields.length>ids.length||
         fields.some((r,i)=>r?.documentId!==documentId||r.id!==ids[i]||
           !Number.isInteger(r.frameId)||r.frameId!==queue[first+i].frameId||
           r.status!=='answered'&&!(r.status==='focused'&&i===fields.length-1)))return notify(changed);
      if(fields.at(-1).status==='focused'){
        const f=queue[first+fields.length-1];
        guideAfter=rowKey(f);
        return notify(f.label,2700);
      }
      if(fields.length!==ids.length)return notify(changed);
    }
    notify('No more empty required fields found in this scan. Check the page for new questions.');
  }catch(error){
    if(!stale())throw error;
  }finally{guiding=false;guideToken=''}
}
function completeRead(result){
  return result?.cancelled===false&&result.interrupted===false&&result.blockedSubmission===false&&
    Array.isArray(result.errors)&&!result.errors.length&&Array.isArray(result.blocked)&&!result.blocked.length&&
    Number.isInteger(result.frames)&&result.frames>0&&Array.isArray(result.fields);
}
function samePrompt(a,b){
  return !!a&&!!b&&!!a.documentId&&!!a.id&&Number.isInteger(a.frameId)&&a.frameId>=0&&
    ['documentId','id','frameId','label','kind','required','scope','policy','key'].every(k=>a[k]===b[k]);
}
// A click may reach the site and still fail to stick. Require an independent
// read of the same write in the same document before confirming or teaching.
function verifiedAnswer(f,opts,result,scan){
  if(!completeRead(result)||result.frames!==1||result.fields.length!==1||!completeRead(scan))return false;
  const row=result.fields[0];
  if(!samePrompt(f,row)||row.status!=='filled'||row.source!=='confirmed'||
     !Number.isSafeInteger(row.proof)||row.proof<1||!row.value||typeof row.value!=='string')return false;
  if(opts.mode==='decide'?row.value.toLowerCase()!==opts.value.toLowerCase():row.value!==opts.value)return false;
  const [target,duplicate]=scan.fields.filter(x=>x?.documentId===f.documentId&&x.id===f.id);
  return !duplicate&&samePrompt(row,target)&&target.status==='preserved'&&target.proof===row.proof;
}
async function operate(mode,f=null,card=null,decision=''){
  if(busy)return;
  const run=++epoch;
  const includePdf=mode==='fillPdf';
  const reviewed=includePdf&&resumeRevision&&uniqueResume(data);
  if(includePdf&&!reviewed)return notify('Scan for a single required résumé first.');
  if(includePdf)mode='fill';
  const opts={mode};
  if(mode==='undo')opts.undoHead=data?.undoHead;
  let preference,receipt;
  if(mode==='fill')opts.preview=data.fields.map(({documentId,id})=>({documentId,id}));
  if(f){opts.documentId=f.documentId;opts.id=f.id}
  if(mode==='focus'){
    const result=await send(opts,false);
    if(epoch!==run)return;
    if(result.blockedSubmission)notify('A submit event was blocked. Check the page.');
    return;
  }
  if(mode==='decide'){
    if(!f?.quickChoice||!['Yes','No'].includes(decision))return;
    opts.value=decision;
  }
  if(mode==='apply'){
    if(f.draftToken)opts.draftToken=f.draftToken;
    opts.link=card.querySelector('[data-link]')?.value;
    if(localSuggestions && f.features)opts.reviewFeatures=f.features;
    opts.value=card.querySelector('[data-value]').value.trim();
    if(!opts.value)return notify('Choose or enter an answer first.');
    if(f.memoryId)preference={
      remember:!!card.querySelector('[data-remember]')?.checked,
      automatic:!!card.querySelector('[data-auto]')?.checked,
      prior:snapshot(memory.find(x=>x.id===f.memoryId))
    };
  }
  if(mode==='attach'){
    const file=card.querySelector('[data-file]').files[0];
    if(file)opts.file=await FWResume.pack(file);
    else if(resumeName){
      opts.file=await savedPdf();
    }else return notify('Choose a PDF up to 5 MB.');

  }
  if(epoch!==run)return;
  if(includePdf||mode==='attach'||mode==='undo')reviewDrafts.clear();
  if(mode==='decide'||mode==='apply')$('#notification').hidden=true;
  busy=true;foot(btn('cancel','Stop','secondary'),includePdf?'Filling and attaching your résumé…':'Checking this page…');
  try{
    let result=await send(opts);
    if(run!==epoch)return;
    if(result.blockedSubmission){
      data=null;problem='A submit event was blocked during autofill. Check the form and scan again.';
      notify(problem,7000);return;
    }
    if(result.interrupted){
      data=null;problem='Paused for your edits. Finish typing, then scan again.';
      notify(problem,5000);return;
    }
    let message='';
    if(mode==='undo'||mode==='fill'){
      const demote=new Set(result.fields.filter(x=>mode==='undo'?(x.learned||x.explicitLink):(x.learned&&x.status==='review')).map(x=>x.memoryId));
      if(demote.size)await editAnswers(live=>FWLearn.revoke(live,demote));
      if(epoch!==run)return;
    }
    if(includePdf&&epoch===run&&stopEpoch!==run){
      const next=uniqueResume(result);
      if(!next||next.documentId!==reviewed.documentId||next.id!==reviewed.id||next.label!==reviewed.label){
        message='PDF skipped. Review the résumé field again.';
      }else{
        try{
          const file=await savedPdf();
          if(epoch!==run)return;
          if(stopEpoch!==run){
            const action=await send({mode:'attach',documentId:next.documentId,id:next.id,file});
            if(epoch!==run)return;
            if(action.blockedSubmission){
              data=null;problem='Submit event blocked. Inspect the page before continuing.';
              notify(problem,7000);return;
            }
            const response=action.fields[0];
            if(response&&response.id===next.id&&response.documentId===next.documentId){
              Object.assign(next,response);
            }
            message=response?.status==='filled'?'Résumé attached. Check the answers, then submit.':response?.reason||'Check the résumé on the page.';
          }
        }catch(error){
          if(epoch!==run)return;
          message='Check the résumé field. '+error.message;
        }
      }
    }
    if(mode==='undo'){
      message='Reverted '+result.reverted+' native fields. Check for later edits.';
      const scanned=await send({mode:'scan'});
      if(epoch!==run)return;
      data=scanned;
    }else if(mode==='fill'){
      // A scan cannot see inside a closed menu. Remember what this fill tried and left blank.
      const tried=new Set(data.fields.filter(x=>x.status==='ready').map(rowKey));
      for(const x of result.fields)if(x.status==='review'&&tried.has(rowKey(x)))x.unfilled=true;
      data=result;filter=result.fields.some(pending)?'pending':'all';window.scrollTo(0,0)}
    else{
      const row=result.fields?.[0];
      if(result.cancelled||stopEpoch===run){
        data=null;problem='Stopped. Check any edits already made on the page.';
        notify(problem);return;
      }
      const scanned=await send({mode:'scan'});
      if(epoch!==run)return;
      if(stopEpoch===run||scanned.cancelled||scanned.interrupted||scanned.blockedSubmission){
        data=null;problem='Verification stopped. Check the page for edits, then scan again.';
        notify(problem);return;
      }
      const verified=verifiedAnswer(f,opts,result,scanned);
      if(verified&&preference){
        const {remember,automatic}=preference;
        const link=opts.link&&profile[opts.link]===opts.value?opts.link:'';
        await editAnswers((live,enabled)=>{
          if(epoch!==run||stopEpoch===run)throw Error('Stopped. Check any edits already made on the page.');
          if(snapshot(live.find(x=>x.id===f.memoryId))!==preference.prior)
            throw Error('Saved answer changed. Check the page and review your preferences.');
          const prior=live.filter(x=>x.id!==f.memoryId);
          if(remember){
            const old=live.find(x=>x.id===f.memoryId);
            const item=FWLearn.vote(f,opts.value,link,automatic,old);
            // Teach only on a successful user-confirmed exact write, never from a prediction.
            prior.unshift(enabled&&link&&row.features&&row.explicitLink&&row.value===opts.value?
              FWIntelligence.teach(item,f,profile,old):item);
          }
          return prior;
        });
        if(epoch!==run)return;
      }
      message=mode==='attach'?row?.reason||'Check the file on the page.':
        verified&&stopEpoch!==run?'Answer confirmed.':'Could not verify that answer. Check the page before continuing.';
      const previous=data.fields.filter(x=>x.status==='filled'&&rowKey(x)!==rowKey(f));
      if(verified)previous.push(row);
      let retained=0;
      if(completeRead(scanned)&&stopEpoch!==run)for(const x of scanned.fields){
        const old=previous.find(v=>samePrompt(v,x));
        if(old&&x.status==='preserved'&&old.proof&&old.proof===x.proof){
          retained++;
          Object.assign(x,{status:'filled',value:old.value,reason:old.reason,source:old.source});
          if(old.confirmedChoice||old===row&&mode==='decide')x.confirmedChoice=true;
          if(old===row&&x.confirmedChoice&&card?.hasAttribute?.('data-question')){
            receipt=x;
            message='';
          }
        }
      }
      scanned.lostAnswers=retained<previous.length;
      const unfilled=data.fields.filter(x=>x.unfilled);
      for(const x of scanned.fields){
        const old=x.status==='ready'&&unfilled.find(v=>samePrompt(v,x));
        if(old)Object.assign(x,{status:'review',reason:old.reason,unfilled:true});
      }
      data=scanned;
    }
    lastAction=mode==='undo'?'undo':'fill';
    if(message)notify(message);
  }catch(e){
    if(epoch===run){notify(e.message);problem=e.message;data=null}
  }
  finally{
    if(run===epoch){
      const keep=receipt&&card?.isConnected&&card.contains(document.activeElement);
      busy=false;render();
      // Restore the student's own position, never focus a new answer.
      if(keep){
        const el=$('[data-receipt="'+data.fields.indexOf(receipt)+'"]');
        if(el)el.focus({preventScroll:true});
        else notify('Answer confirmed.');
      }
    }
  }
}
async function act(k,el){
  const [op,arg,answer]=k.split(':');
  if(op==='cancel'){stopEpoch=epoch;await send({mode:'cancel'},false);return}
  if(busy||guiding)return;
  switch(op){
    case 'nextRequired':return guide();
    case 'decide':return operate(op,data?.fields[arg],el.closest('article'),answer);
    case 'scan':return inspect();
    case 'setup':navigate('profile');break;
    case 'usual':navigate('usual');break;
    case 'saveUsual':return saveUsual();
    case 'back':navigate('app');break;
    case 'save':return saveProfile();
    case 'discard':
      if(dirty&&!confirm('Discard unsaved edits and reload your saved profile?'))return;
      ++pdfSequence;readingPdf=false;pendingPdf=null;dirty=false;
      ({profile={},resumeName=null,resumeRevision=null}=await chrome.storage.local.get(['profile','resumeName','resumeRevision']));
      navigate('profile');return;
    case 'add':{
      const target=$('[data-rows="'+arg+'"]');
      target.insertAdjacentHTML('beforeend',record(arg,{},target.children.length));target.lastElementChild.querySelector('input').focus();dirty=true;break;
    }
    case 'remove':el.closest('[data-record]').remove();dirty=true;break;
    case 'delete':{
      const shown=displayedAnswers.get(el);
      if(!shown)return;
      await editAnswers(live=>live.filter(x=>x.id!==shown.id||snapshot(x)!==snapshot(shown)));
      data=null;navigate('manage');break;
    }
    case 'suggest':{
      const f=data?.fields[arg],card=el.closest('article');
      const proposal=localSuggestions&&f&&FWIntelligence.fit(memory,profile).predict(f);
      if(!proposal)return notify('Suggestion expired. Scan the form again.');
      const editor=card.querySelector('details.answer');
      if(!editor||!editor.querySelector('[data-link]'))return;
      editor.open=true;
      const answer=editor.querySelector('[data-value]');
      if(answer.value.trim()||editor.querySelector('[data-link]').value){
        answer.focus();return notify('Keeping your draft. Confirm or clear it first.');
      }
      editor.querySelector('[data-link]').value=proposal.key;
      answer.value=profile[proposal.key];
      // This edits only the local review card. Never preapprove saving or future autofill.
      editor.querySelector('[data-auto]').checked=false;
      editor.querySelector('[data-remember]').checked=false;
      answer.focus();break;
    }
    case 'filter':filter=arg;render();break;
    default:return operate(op,data?.fields[arg],el.closest('.card'));
  }
}
function handle(fn){return (...xs)=>Promise.resolve().then(()=>fn(...xs)).catch(e=>notify(e.message||'Unable to finish. Try again.'))}
document.addEventListener('click',handle(e=>{
  const el=e.target.closest('[data-action]');
  if(!el?.isConnected)return;
  if(el.closest('[data-question]')&&(!e.isTrusted||e.detail>1))return;
  return act(el.dataset.action,el);
}));
document.addEventListener('keydown',e=>{
  if(busy||guiding||route!=='app'||!e.isTrusted||e.defaultPrevented||e.isComposing||e.repeat||
     e.ctrlKey||e.shiftKey||e.altKey||e.metaKey||!/^[yn]$/i.test(e.key))return;
  const row=e.target;
  if(row!==document.activeElement||!row.isConnected||!row.matches('#review article[data-question]'))return;
  const f=data?.fields[Number(row.dataset.question)];
  if(!f?.quickChoice||!directQuestion(f))return;
  e.preventDefault();
  operate('decide',f,row,e.key.toLowerCase()==='y'?'Yes':'No').catch(err=>notify(err.message));
});
$('#editor').addEventListener('input',e=>{
  dirty=true;
  if(pendingPdf&&identityFields.includes(e.target.dataset.prop))showResume();
});
$('#editor').addEventListener('submit',handle(e=>{e.preventDefault();return saveProfile()}));
$('#settings').onclick=()=>navigate(route==='manage'?'app':'manage');
$('#profileTab').onclick=()=>navigate('profile');
$('#fillTab').onclick=handle(async()=>{navigate('app');if(!data)await inspect()});
$('#rescan').onclick=handle(()=>inspect());
$('#localSuggestions').onchange=handle(async()=>{
  const input=$('#localSuggestions');
  if(busy){input.checked=localSuggestions;return notify('Finish the current action first.')}
  input.disabled=true;
  try{
    const enabled=input.checked;
    await editSaved(async live=>{
      const retained=enabled?live:FWIntelligence.forget(live);
      await chrome.storage.local.set({localSuggestions:enabled,memory:retained});
      localSuggestions=enabled;memory=retained;
    });
    data=null;navigate('manage');
  }finally{input.checked=localSuggestions;input.disabled=false}
});
$('#forget').onclick=handle(async()=>{
  if(!memory.length||!confirm('Clear all saved question suggestions?'))return;
  const confirmed=snapshot(memory);
  await editSaved(async live=>{
    if(confirmed!==snapshot(live))throw Error('Answers changed in another window. Check them before clearing.');
    await chrome.storage.local.remove('memory');
    memory=[];
  });
  data=null;navigate('manage');
});
$('#reset').onclick=handle(async()=>{
  if(!confirm('Delete your local profile, PDF and all saved suggestions?'))return;
  const revision=resumeRevision;
  await editSaved(async()=>{
    const saved=await chrome.storage.local.get('resumeRevision');
    if((saved.resumeRevision||null)!==revision)throw Error('PDF changed. Reload saved details.');
    ++pdfSequence;readingPdf=false;pendingPdf=null;
    await chrome.storage.local.remove(['profile','memory','resume','resumeName','resumeText','resumeRevision','localSuggestions']);
    localSuggestions=false;resumeRevision=null;resumeName=null;profile={};memory=[];data=null;dirty=false;editor({});
  });
  navigate('app');
});
$('#download').onclick=()=>{
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(profile,null,2)],{type:'application/json'}));a.download='fieldwork-profile.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
$('#import').onclick=()=>$('#json').click();
$('#json').onchange=handle(async()=>{
  const f=$('#json').files[0];$('#json').value='';
  if(!f)return;
  if(f.size>500000)throw Error('Profile JSON must be smaller than 500 KB.');
  const obj=JSON.parse(await f.text());
  if(!obj||Array.isArray(obj)||typeof obj!=='object'||!Object.keys(obj).some(k=>k in labels||Object.hasOwn(rows,k)))throw Error('Select a Fieldwork profile JSON.');
  if(dirty&&!confirm('Replace the unsaved edits in this form?'))return;
  ++pdfSequence;readingPdf=false;pendingPdf=null;
  editor(obj);showResume();dirty=true;notify('Imported into the editor. Review, then save.');
});
function stopPreviousTab(){
  if((!busy&&!guiding)||!tab?.id)return;
  stopEpoch=epoch;
  const options={mode:'cancel',targetURL:tab.url};
  if(guiding)options.guideToken=guideToken;
  chrome.runtime.sendMessage({op:'run',tabId:tab.id,profile:{},options}).catch(()=>{});
}
async function tabChange(){
  stopPreviousTab();
  undoTrail=undefined;
  clearReview();
  const run=++epoch;
  busy=false;data=null;lastAction='';problem='';guideAfter='';
  const selected=await current();
  if(epoch!==run)return;
  tab=selected;
  if(route==='app')render();
}
chrome.tabs.onActivated.addListener(handle(async event=>{
  if(tab?.windowId==null||tab.windowId===event.windowId)await tabChange();
}));
chrome.storage.onChanged.addListener(handle((changes,area)=>{
  if(area!=='local')return;
  if(changes.memory)memory=FWLearn.prune(changes.memory.newValue||[]);
  if(changes.localSuggestions)localSuggestions=!!changes.localSuggestions.newValue;
  if(!changes.profile)return;
  const next=changes.profile.newValue||{};
  if(snapshot(next)===ownSave||snapshot(next)===snapshot(profile))return;
  stopPreviousTab();++epoch;++pdfSequence;readingPdf=false;pendingPdf=null;
  busy=false;data=null;profile=next;problem='';lastAction='';
  // An open panel must never combine a previous selection with a new identity.
  resumeName=null;resumeRevision=null;
  if(route==='app')render();
  if(route==='profile'){if(!dirty)editor(profile);showResume()}
  if(route==='manage')navigate('manage');
  notify('Profile changed in another window. Reload saved details or scan again.',7000);
}));
chrome.tabs.onUpdated.addListener((id,change)=>{if(tab?.id===id&&(change.status==='loading'||change.url))handle(tabChange)()});
handle(async()=>{
  const opening=epoch;
  const [selected]=await Promise.all([current(),lockedEdit(async()=>{
    ({profile={},memory=[],resumeName=null,resumeRevision=null,localSuggestions=false}=await chrome.storage.local.get(['profile','memory','resumeName','resumeRevision','localSuggestions']));
    const live=FWLearn.prune(memory);
    if(live.length!==memory.length||live.some((row,i)=>memory[i]!==row)){
      memory=live;await chrome.storage.local.set({memory});
    }
  })]);
  // A switch of tab, identity or section while loading cancels automatic discovery.
  if(epoch!==opening||route!=='app'){if(!busy)navigate(route);return}
  tab=selected;
  const preview=Object.keys(profile).length>0;
  navigate('app',preview);
  if(preview)await inspect(selected);
})();

function showResume(){
 let caption=resumeName||'No PDF stored';
 if(pendingPdf){
   const person=Object.fromEntries(identityFields.map(k=>[k,$('#editor [data-prop="'+k+'"]').value.trim()]));
   const name=person.fullName||[person.firstName,person.lastName].filter(Boolean).join(' ');
   const target=[name,person.email,person.schoolEmail].filter(Boolean).join(' · ');
   caption=pendingPdf.file.name+' · '+(acceptsDraft(pendingPdf.owner,person)
     ?(target?'Save profile to use with '+target:'Review details, then save your profile')
     :'Identity changed. Choose the PDF again or discard the selection.');
 }
 $('#resumeName').textContent=caption;
 $('#removeResume').hidden=!(pendingPdf||resumeName);
 $('#removeResume').textContent=pendingPdf?'Discard selection':'Remove';
}
$('#removeResume').onclick=handle(async()=>{
  if(saving)return;
  ++pdfSequence;readingPdf=false;
  if(pendingPdf){pendingPdf=null;showResume();return}
  await lockedEdit(async()=>{
    const saved=await chrome.storage.local.get('resumeRevision');
    if((saved.resumeRevision||null)!==resumeRevision)throw Error('PDF changed. Reload saved details.');
    await chrome.storage.local.remove(['resume','resumeName','resumeText','resumeRevision']);
  });
  resumeName=null;resumeRevision=null;showResume();notify('Saved PDF removed. Review the profile fields separately.');
});
$('#pdf').onchange=handle(async()=>{
 const file=$('#pdf').files[0];$('#pdf').value='';if(!file)return;
 if(saving)return;
 const sequence=++pdfSequence;
 readingPdf=true;pendingPdf=null;
 notify('Reading contact information on this device…');
 try{
   const before=collect(),resume=await FWResume.pack(file);
   const facts=await FWResume.extract(file).catch(()=>({}));
   if(sequence!==pdfSequence)return;
   if(!acceptsDraft(before,collect()))throw Error('Identity changed during import. Choose the PDF again.');
   let count=0;
   for(const [key,val] of Object.entries(facts)){
     const e=$('#editor [data-prop="'+key+'"]');
     if(e&&!e.value.trim()){
       e.value=val;e.closest('details').open=true;dirty=true;count++;
       if(identityFields.includes(key))before[key]=val;
     }
   }
   pendingPdf={file:resume,text:facts.text||'',revision:crypto.randomUUID(),owner:before};dirty=true;
   notify(count?count+' blank fields populated. Review and save your profile.':'PDF selected. Review and save your profile.');
 }finally{if(sequence===pdfSequence){readingPdf=false;showResume()}}
});
$('#review').addEventListener('change',e=>{
 const card=e.target.closest('article');if(!card)return;
 if(e.target.matches('[data-link]')&&e.target.value){
   card.querySelector('[data-value]').value=profile[e.target.value];card.querySelector('[data-remember]').checked=true;
 }
 if(e.target.matches('[data-auto]')&&e.target.checked)card.querySelector('[data-remember]').checked=true;
});
