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
let resumeName=null,profile={},memory=[],tab=null,data=null,filter='all',busy=false,route='app',dirty=false,notice,epoch=0,problem='',lastAction='';
const labels={
 firstName:'First name',lastName:'Last name',preferredName:'Preferred name',middleName:'Middle name',fullName:'Full legal name override',
 schoolEmail:'Student email',student:'Currently a student',degreeLevel:'Degree level',expectedGraduation:'Expected graduation',email:'Personal email',phone:'Phone with calling code',phoneCode:'Calling code, e.g. +1',phoneCountry:'Phone country',
 location:'Location, e.g. Boston, MA',address:'Street address',address2:'Apartment or suite',city:'City',state:'State or province',postalCode:'Postal code',country:'Country',
 linkedin:'LinkedIn URL',github:'GitHub URL',website:'Website',portfolio:'Portfolio URL',
 company:'Company',jobTitle:'Job title',yearsExperience:'Years of experience',school:'School or university',degree:'Degree',major:'Field of study',gpa:'GPA',startDate:'Start month',endDate:'End month',current:'I currently work here',description:'Description'
};
const groups=[
 ['Identity & contact','firstName lastName preferredName middleName fullName email phone phoneCode phoneCountry'],
 ['Academic details','schoolEmail student degreeLevel expectedGraduation'],
 ['Location','location country state city postalCode address address2'],
 ['Links','linkedin github website portfolio'],['Current role','company jobTitle yearsExperience']
];
const rows={experience:'company jobTitle location startDate endDate current description',education:'school degree major startDate endDate gpa'};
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
function navigate(to){
  if(busy)return;
  route=to;for(const id of ['app','profile','manage'])$('#'+id).hidden=id!==to;
  $('#fillTab').setAttribute('aria-pressed',to==='app');$('#profileTab').setAttribute('aria-pressed',to==='profile');
  if(to==='profile'){
    if(!dirty)editor(profile);showResume();
    foot(btn('save','Save profile '+svg('go')),'Stored locally in this browser');
  }else if(to==='manage'){
    foot(btn('back','Back to application','secondary'));
    $('#saved').innerHTML=memory.map((x,i)=>`<div class="card"><div class="sub">${esc(x.scope)}</div><h3>${esc(x.label)}</h3>${x.link?'<p class="sub">'+esc(labels[x.link])+' · '+Number(x.votes)+'/2 confirmations · '+(x.auto&&x.votes>=2?'Linked':'Review')+'</p>':''}<div class="row"><span>${esc(x.value)}</span>${btn('delete:'+i,'Forget','textButton')}</div></div>`).join('')||'<div class="card sub">No saved answers.</div>';
  } else render();
  window.scrollTo(0,0);
}
function saveProfile(){
  for(const e of $$('#editor [data-prop]')){
    if(!e.checkValidity()){e.closest('details').open=true;e.focus();e.reportValidity();return}
  }
  const next=collect();if(!Object.keys(next).length)return notify('Add a name or another fact before saving.');
  return chrome.storage.local.set({profile:next}).then(async()=>{
    if(profile.email!==next.email||profile.firstName!==next.firstName||profile.lastName!==next.lastName){
      memory=[];await chrome.storage.local.remove('memory');
    }
    dirty=false;profile=next;data=null;navigate('app');notify('Profile saved on this device.',1800);await inspect();
  });
}
const statuses={ready:'Ready',filled:'Filled',suggested:'Confirm first',essay:'Writing',preserved:'Kept',review:'Review',file:'Attachment',undone:'Undone'};
const pending=f=>['suggested','review','file'].includes(f.status);
function fieldCard(f,i){
  const saved=f.source==='saved',family=f.policy==='suggest';
  let html=`<div class="qhead"><div><span class="status ${esc(f.status)}">${statuses[f.status]||'Review'}${f.required?' · Required':''}</span><h3>${esc(f.label)}</h3></div>${btn('focus:'+i,svg('aim'),'icon','aria-label="Show field on page" title="Show on page"')}</div>`;
  if(f.value&&f.status!=='suggested')html+=`<div class="value">${esc(f.value)}</div>`;
  html+=`<div class="sub">${esc(f.reason)}${f.record!=null&&f.record>=0?' · Record '+(f.record+1):''}</div>`;
  if(f.status==='file')html+=`<div class="answer stack"><div class="sub">The website can receive your file immediately. PDF only, up to 5 MB.</div>${resumeName?'<div class="sub">Saved · '+esc(resumeName)+'</div>':''}<label>${resumeName?'Or choose another PDF':'Résumé'}<input type="file" accept=".pdf,application/pdf" data-file></label>${btn('attach:'+i,'Attach to this page','secondary')}</div>`;
  if((family||f.policy==='unknown')&&pending(f)&&!['checkbox','file','combo','rich','radiogroup'].includes(f.kind)){
    const answer=f.options?.length?`<select data-value><option value="">Choose…</option>${f.options.map(x=>`<option ${x===f.value?'selected':''} value="${esc(x)}">${esc(x)}</option>`).join('')}</select>`:`<input maxlength="500" data-value value="${esc(f.value)}">`;
    const link=f.learnable?.length?`<label>Link to profile<select data-link><option value="">Manual answer</option>${f.learnable.map(k=>`<option value="${esc(k)}" ${f.link===k?'selected':''}>${esc(labels[k])}</option>`).join('')}</select></label><label class="check"><input type="checkbox" data-auto>Autofill this exact question after two confirmations on this site</label>`:'';
    const c=`<div class="answer stack">${link}<label>${family?'Suggested answer':'Your answer'}${answer}</label>
    <label class="check"><input type="checkbox" data-remember ${saved?'checked':''}>Remember suggestion on this site for 30 days</label>
    ${btn('apply:'+i,'Confirm and fill','secondary')}</div>`;
    html+=family||saved?c:`<details class="answer"><summary>Answer here</summary>${c}</details>`;
  }
  return `<article class="card">${html}</article>`;
}
function render(){
  if(route!=='app')return;
  const fields=data?.fields||[],count=fn=>fields.filter(fn).length;
  const filled=count(f=>f.status==='filled'),ready=count(f=>f.status==='ready'),review=count(pending),essays=count(f=>f.status==='essay'),kept=count(f=>f.status==='preserved');
  const profileReady=Object.keys(profile).length>0;
  const sum=$('#summary');
  $('#domain').textContent=tab?.url&&/^https?:/.test(tab.url)?new URL(tab.url).hostname:'Current tab';
  $('#warning').innerHTML='';$('#filters').innerHTML='';$('#review').innerHTML='';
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
    const groups=[['all','All',()=>true],['pending','Review',pending],['profile',post?'Filled':'Ready',f=>post?f.status==='filled':f.status==='ready'],['essay','Writing',f=>f.status==='essay']];
    if(!count(groups.find(g=>g[0]===filter)?.[2]||(()=>false)))filter='all';
    $('#filters').innerHTML=groups.filter(([k,l,fn])=>count(fn)>0).map(([k,l,fn])=>btn('filter:'+k,l+' '+count(fn),'','aria-pressed="'+(filter===k)+'"')).join('');
    const fn=groups.find(g=>g[0]===filter)[2];
    const sorted=fields.map((f,i)=>[f,i]).filter(([f])=>fn(f)).sort(([a],[b])=>Number(b.status==='suggested')-Number(a.status==='suggested')||Number(b.required)-Number(a.required));
    $('#review').innerHTML=sorted.map(([f,i])=>fieldCard(f,i)).join('');
  }
  const warnings=[];
  if(data?.cancelled)warnings.push('Stopped. Check any edits already made.');
  if(data?.blocked?.length)warnings.push('An embedded application may need its own tab. Open the employer’s direct application link and click Fieldwork there.');
  if(data?.errors?.length)warnings.push('Part of this page could not be read.');
  if(fields.some(f=>f.status==='suggested'))warnings.push('Check the family employment answer. A suggested “No” is still unconfirmed.');
  if(kept&&lastAction==='undo')warnings.push('Later edits and uploads may remain. Review the page.');
  $('#warning').innerHTML=warnings.map(x=>`<div class="note">${esc(x)}</div>`).join('');
  const undo=data?.undos?btn('undo',svg('undo')+' Undo','secondary','title="Undo last native field changes"'):'';
  if(busy)foot(btn('cancel','Stop','secondary'),'Checking the page…');
  else foot(undo+(ready?btn('fill',svg('fill')+' Fill '+ready+' blank'+(ready===1?'':'s')):btn('scan',svg('reload')+' Scan again')),ready?'Sites may autosave. Fieldwork never submits.':'Review the page before you submit.');
}
async function current(){return (await chrome.tabs.query({active:true,currentWindow:true}))[0]}
async function send(options,withProfile=true){
  if(!tab?.id)throw Error('Choose an application tab first.');
  const target=await current();
  if(tab.id!==target?.id||tab.url!==target?.url)throw Error('Tab changed. Scan again.');
  const r=await chrome.runtime.sendMessage({op:'run',tabId:tab.id,profile:withProfile?profile:{},options:{targetURL:tab.url,memory:withProfile?memory:[],...options}});
  if(!r||r.error)throw Error(r?.error||'Open the toolbar extension again to reconnect.');
  return r;
}
async function inspect(){
  if(busy||!Object.keys(profile).length)return;
  const run=++epoch;busy=true;data=null;problem='';lastAction='scan';filter='all';
  try{tab=await current();render();const r=await send({mode:'scan'});if(epoch===run)data=r}
  catch(e){if(epoch===run)problem=e.message}
  finally{if(epoch===run){busy=false;render()}}
}
async function operate(mode,f=null,card=null){
  if(busy)return;
  const run=++epoch;
  const opts={mode};
  if(mode==='fill')opts.preview=data.fields.map(({documentId,id})=>({documentId,id}));
  if(f){opts.documentId=f.documentId;opts.id=f.id}
  if(mode==='focus')return send(opts,false);
  if(mode==='apply'){
    opts.link=card.querySelector('[data-link]')?.value;
    opts.value=card.querySelector('[data-value]').value.trim();
    if(!opts.value)return notify('Choose or enter an answer first.');
  }
  if(mode==='attach'){
    const file=card.querySelector('[data-file]').files[0];
    if(file)opts.file=await FWResume.pack(file);
    else if(resumeName){
      const stored=(await chrome.storage.local.get('resume')).resume;
      if(!stored||stored.name!==resumeName)return notify('The saved résumé changed. Reopen Fieldwork.');
      opts.file=stored;
    }else return notify('Choose a PDF up to 5 MB.');

  }
  busy=true;foot(btn('cancel','Stop','secondary'),'Checking this page…');
  try{
    const result=await send(opts);
    if(run!==epoch)return;
    if(result.blockedSubmission){
      data=null;problem='A submit event was blocked during autofill. Check the form and scan again.';
      notify(problem,7000);return;
    }
    let message='';
    if(mode==='undo'||mode==='fill'){
      const demote=new Set(result.fields.filter(x=>x.learned&&(mode==='undo'||x.status==='review')).map(x=>x.memoryId));
      if(demote.size){memory=FWLearn.revoke(memory,demote);await chrome.storage.local.set({memory})}
    }
    if(mode==='undo'){
      message='Reverted '+result.reverted+' native fields. Check for later edits.';
      data=await send({mode:'scan'});
    }else if(mode==='fill'){data=result;filter=result.fields.some(pending)?'pending':'all';window.scrollTo(0,0)}
    else{
      const row=result.fields[0];
      if(mode==='apply'&&row?.status==='filled'){
        const prior=memory.filter(x=>x.id!==f.memoryId);
        if(card.querySelector('[data-remember]').checked){
          const ref=card.querySelector('[data-link]')?.value;
          const link=ref&&profile[ref]===opts.value?ref:'';
          prior.unshift(FWLearn.vote(f,opts.value,link,card.querySelector('[data-auto]')?.checked,memory.find(x=>x.id===f.memoryId)));
        }
        memory=prior.slice(0,100);await chrome.storage.local.set({memory});
      }
      message=row?.status==='filled'?'Answer confirmed.':row?.reason||'Check the page.';
      const scanned=await send({mode:'scan'});
      const previous=[...data.fields.filter(x=>x.status==='filled'),...result.fields];
      for(const x of scanned.fields){
        const old=previous.find(v=>v.documentId===x.documentId&&v.id===x.id&&v.label===x.label);
        if(old&&x.status==='preserved'&&old.status==='filled')Object.assign(x,{status:'filled',value:old.value,reason:old.reason,source:old.source});
      }
      data=scanned;
    }
    lastAction=mode==='undo'?'undo':'fill';
    if(message)notify(message);
  }catch(e){notify(e.message);if(epoch===run){problem=e.message;data=null}}
  finally{if(run===epoch){busy=false;render()}}
}
async function act(k,el){
  const [op,arg]=k.split(':');
  if(op==='cancel'){await send({mode:'cancel'},false);return}
  if(busy)return;
  switch(op){
    case 'scan':return inspect();
    case 'setup':navigate('profile');break;
    case 'back':navigate('app');break;
    case 'save':return saveProfile();
    case 'add':{
      const target=$('[data-rows="'+arg+'"]');
      target.insertAdjacentHTML('beforeend',record(arg,{},target.children.length));target.lastElementChild.querySelector('input').focus();dirty=true;break;
    }
    case 'remove':el.closest('[data-record]').remove();dirty=true;break;
    case 'delete':memory.splice(Number(arg),1);await chrome.storage.local.set({memory});data=null;navigate('manage');break;
    case 'filter':filter=arg;render();break;
    default:return operate(op,data?.fields[arg],el.closest('.card'));
  }
}
function handle(fn){return (...xs)=>Promise.resolve().then(()=>fn(...xs)).catch(e=>notify(e.message||'Unable to finish. Try again.'))}
document.addEventListener('click',handle(e=>{
  const el=e.target.closest('[data-action]');if(el)return act(el.dataset.action,el);
}));
$('#editor').addEventListener('input',()=>{dirty=true});
$('#editor').addEventListener('submit',handle(e=>{e.preventDefault();return saveProfile()}));
$('#settings').onclick=()=>navigate(route==='manage'?'app':'manage');
$('#profileTab').onclick=()=>navigate('profile');
$('#fillTab').onclick=handle(async()=>{navigate('app');if(!data)await inspect()});
$('#rescan').onclick=handle(inspect);
$('#forget').onclick=handle(async()=>{
  if(memory.length&&!confirm('Clear all saved question suggestions?'))return;
  memory=[];data=null;await chrome.storage.local.remove('memory');navigate('manage');
});
$('#reset').onclick=handle(async()=>{
  if(!confirm('Delete your local profile, PDF and all saved suggestions?'))return;
  resumeName=null;profile={};memory=[];data=null;dirty=false;editor({});await chrome.storage.local.remove(['profile','memory','resume','resumeName']);navigate('app');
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
  editor(obj);dirty=true;notify('Imported into the editor. Review, then save.');
});
async function tabChange(){
  ++epoch;busy=false;data=null;lastAction='';problem='';tab=await current();
  if(route==='app')render();
}
chrome.tabs.onActivated.addListener(handle(tabChange));
chrome.tabs.onUpdated.addListener((id,change)=>{if(tab?.id===id&&(change.status==='loading'||change.url))handle(tabChange)()});
handle(async()=>{
  ({profile={},memory=[],resumeName=null}=await chrome.storage.local.get(['profile','memory','resumeName']));
  const live=memory.filter(x=>x.expires>Date.now());if(live.length!==memory.length){memory=live;await chrome.storage.local.set({memory})}
  tab=await current();navigate('app');await inspect();
})();

function showResume(){
 $('#resumeName').textContent=resumeName||'No PDF stored';$('#removeResume').hidden=!resumeName;
}
$('#removeResume').onclick=handle(async()=>{await chrome.storage.local.remove(['resume','resumeName']);resumeName=null;showResume();notify('Saved PDF removed. Review the profile fields separately.')});
$('#pdf').onchange=handle(async()=>{
 const file=$('#pdf').files[0];$('#pdf').value='';if(!file)return;
 const resume=await FWResume.pack(file);
 await chrome.storage.local.set({resume,resumeName:resume.name});resumeName=resume.name;showResume();
 notify('Reading contact information on this device…');
 try{
   const facts=await FWResume.extract(file);
   if(resumeName!==file.name)return;
   let count=0;
   for(const [key,val] of Object.entries(facts)){
     const e=$('#editor [data-prop="'+key+'"]');
     if(e&&!e.value.trim()){e.value=val;e.closest('details').open=true;dirty=true;count++}
   }
   notify(count?count+' blank fields populated. Review and save your profile.':'PDF saved. No additional unambiguous contact fields found.');
 }catch{notify('PDF saved. Could not extract selectable text. Enter details manually.')}
});
$('#review').addEventListener('change',e=>{
 const card=e.target.closest('article');if(!card)return;
 if(e.target.matches('[data-link]')&&e.target.value){
   card.querySelector('[data-value]').value=profile[e.target.value];card.querySelector('[data-remember]').checked=true;
 }
 if(e.target.matches('[data-auto]')&&e.target.checked)card.querySelector('[data-remember]').checked=true;
});
