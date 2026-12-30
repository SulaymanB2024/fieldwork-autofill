// This module lives in Chrome's isolated world. No page event can invoke run().
(()=>{
'use strict';
if(globalThis.fieldwork)return;
const {norm,clean,matches,choose,classify,aliases}=globalThis.FWPolicy;
const all=(root,s)=>Array.from(root.querySelectorAll(s));
const pause=ms=>new Promise(done=>setTimeout(done,ms));
const attr=(e,k)=>e?.getAttribute(k)||'';
const tag=e=>e?.tagName?.toLowerCase();
const text=e=>clean(e?.innerText||e?.textContent||'').slice(0,350);
const refs=(e,attribute='aria-labelledby')=>attr(e,attribute).split(/\s+/).filter(Boolean).map(id=>text(e.getRootNode().getElementById(id))).filter(Boolean).join(' ');
const selector='input:not([type=hidden],[type=button],[type=submit],[type=reset],[type=image],[type=range],[type=color],[type=password],[type=search]),select,textarea,[role=combobox]:not(input),[role=radiogroup]:not(:has(input)),[contenteditable=true][role=textbox],button[type="button"][aria-haspopup="listbox"]:is([id*="address--countryRegion"],[id*="address--state"]),[data-automation-id*="address--countryRegion"] button[type="button"][aria-haspopup="listbox"]';
const ids=new WeakMap(), changed=new WeakSet(), rootsSeen=new WeakSet(), tx=[], signatures=new Map();
const verifiedWrites=new WeakMap(),draftOwners=new WeakMap();
let writeNumber=0,draftNumber=0;
let uid=1, active=null, lastEditingAt=-Infinity;
const editable='input:not([type=hidden]),textarea,select,[contenteditable]:not([contenteditable=false])';
function userKey(event){
  return event.isTrusted&&!['Shift','Control','Alt','Meta','CapsLock'].includes(event.key);
}
function id(e){if(!ids.has(e))ids.set(e,String(uid++));return ids.get(e)}
function watch(root){
  if(rootsSeen.has(root))return;rootsSeen.add(root);
  // Track only the time of an edit gesture. Never retain keystrokes or text.
  root.addEventListener('keydown',event=>{
    if(userKey(event)&&event.target.closest?.(editable))lastEditingAt=performance.now();
  },true);
  for(const type of ['input','change','beforeinput'])root.addEventListener(type,e=>{
    if(e.isTrusted&&e.target!==active?.own)changed.add(e.target)
  },true);
}
function visible(e){
  if(!e?.isConnected||e.closest('[inert],[hidden],[aria-hidden="true"]'))return false;
  const s=getComputedStyle(e),r=e.getBoundingClientRect();
  if(s.visibility!=='visible'||s.display==='none'||s.opacity==='0'||r.width<2||r.height<2||r.right<0||r.bottom+scrollY<0)return false;
  for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement)if(getComputedStyle(p).opacity==='0')return false;
  return true;
}
function labelText(e,omit=null,popupHeading=null){
  if(!e)return '';
  const parts=[];let size=0;
  function collect(n){
    if(n===omit||size>480)return;
    if(n.nodeType===3){parts.push(n.data);size+=n.length;return}
    if(n.nodeType!==1||n.matches('input,textarea,select,button,script,style,svg,[role=option],[role=combobox],.error,[role=alert]')||
       n!==popupHeading&&n.getAttribute('aria-hidden')==='true')return;
    for(const c of n.childNodes)collect(c);
  }
  collect(e);
  return clean(parts.join(' ')).slice(0,330);
}
// These native location widgets mount the results next to or inside the label.
// Keep the question, its qualifiers and surrounding ownership checks live.
// Exclude only the search menu owned by this exact input.
function locationPrompt(e,checking){
  if(!e.matches('input.ashby-application-form-input-autocomplete,input#location-input.location-input'))return '';
  if(e.matches('#location-input.location-input')){
    const label=e.closest('label'),field=e.closest('.application-field');
    if(!label||!field||field.parentElement!==label||e.labels?.length!==1||e.labels[0]!==label||
       label.querySelectorAll(selector).length!==1||label.querySelectorAll(':scope > .application-label').length!==1)return '';
    const pane=field.querySelector(':scope > .dropdown-container');
    if(!pane?.querySelector(':scope > .dropdown-results'))return '';
    return labelText(label,pane);
  }
  const row=e.closest('.ashby-application-form-field-entry[data-field-path="_systemfield_location"]');
  const prompt=row?.querySelector(':scope > label.ashby-application-form-question-title[for="_systemfield_location"]');
  if(!prompt||row.querySelectorAll(selector).length!==1||
     Array.from(e.labels||[]).some(label=>label!==prompt))return '';
  const id=attr(e,'aria-controls');
  const menu=id&&e.getRootNode().getElementById(id);
  const owned=menu&&row.contains(menu)&&!menu.contains(prompt)&&!menu.contains(e)&&menu.matches('[role=listbox]');
  // A portalled list can temporarily hide its neighbours from the accessibility
  // tree. Re-read only the original visible system heading during the final
  // equality check. This cannot discover or authorize a hidden prompt at scan.
  const portal=checking&&menu&&menu.matches('[role=listbox]')&&!row.contains(menu)&&
    attr(e,'aria-expanded')==='true'&&e.getRootNode().activeElement===e&&
    !prompt.closest('[hidden],[inert]')&&prompt.getClientRects().length&&
    getComputedStyle(prompt).visibility==='visible'&&getComputedStyle(prompt).opacity!=='0';
  return labelText(row,owned?menu:null,portal?prompt:null);
}
function nearby(e,group=false){
  for(let p=e.parentElement,i=0;p&&i<4&&p!==document.body;p=p.parentElement,i++){
    if(!group&&p.querySelectorAll(selector).length>1)break;
    if(p.matches('form,main,body'))break;
    // In a group, the label of one choice is not the question.
    const label=all(p,':scope > :is(legend,label,.application-label,[class*="question-title"],[class*="field-label"],[class*="fieldLabel"],[class*="QuestionLabel"],[data-automation-id="formLabel"],h3,h4,h5,p)')
      .find(x=>!group||!x.control);
    const t=labelText(label);
    if(t&&t.length<270&&!/^(yes|no|select)$/i.test(t))return t;
    if(!group){
      const raw=labelText(p);
      if(raw&&raw.length<180&&!/^(select|choose|optional|required|type here|search)[.\s…*]*$/i.test(raw))return raw;
    }
  }
  return '';
}
function section(e,placeHeadings=[],heads){
  let fallback='',nearest='';
  for(let branch=e,p=e.parentElement,i=0;p&&i<7&&p!==document.body;branch=p,p=p.parentElement,i++){
    // Adjacent records can share a parent. A preceding heading at the
    // same level belongs to this branch, a following one does not.
    let headings=heads?.get(p);
    if(!headings){
      headings=all(p,':scope > :is(legend,h2,h3,h4,h5,h6,[role=heading],.section-title)').reverse();
      heads?.set(p,headings);
    }
    const heading=headings.find(h=>h===branch||(h.compareDocumentPosition(branch)&Node.DOCUMENT_POSITION_FOLLOWING));
    const t=text(heading),title=norm(t);
    if(t&&FWAcademic.otherScope?.(title))return t;
    if(t&&/\b(?:relocat\w*|address|location|city|state|province|region|office)\b/.test(title))placeHeadings.push(t);
    if(!nearest&&t&&t.length<180&&(FWPolicy.jobHeading(title)||/experience|employment|work history|work record|education|reference|emergency|academic|demographic|supervisor|contact details|personal information|work entry|school \d|professor|landlord|parent|guardian|mother|father|next of kin/.test(title)))nearest=t;
    const mark=norm([p.className,p.id,attr(p,'data-automation-id')].join(' '));
    if((FWAcademic.otherScope?.(mark)||/\b(reference|emergency|supervisor|professor|landlord|guardian)\b/.test(mark))&&p!==e.form)return mark;
    if(!fallback&&/\b(education|experience|employment|work history)\b/.test(mark)&&p!==e.form)fallback=mark;
    if(p===e.form)break;
  }
  return nearest||fallback;
}
// Many portals clear the native input after an upload. Check the surrounding
// document state at preview and again immediately before assigning any bytes.
function existingUpload(e,scope=null){
  if(e.files?.length||e.value)return true;
  const box=scope||e.closest('[role=group],.ashby-application-form-field-entry,li.application-question,.file-upload,.field-wrapper,.form-group,.form-field,.upload-field,fieldset')||
    (e.parentElement?.matches('form,body')?null:e.parentElement);
  if(!box)return false;
  const action=/^(?:remove|delete|replace|change file|clear|supprimer|retirer|reemplazar|eliminar|quitar|entfernen|remover)\b/i;
  if(all(box,'button,[role=button],a,[data-testid],[title]').some(x=>visible(x)&&(
    action.test(clean(x.innerText))||[attr(x,'aria-label'),attr(x,'title')].some(t=>action.test(clean(t))||/\b(?:remove|delete|replace)\b/i.test(t))||
    /remove|delete|replace/i.test(attr(x,'data-testid')))))return true;
  if(all(box,'textarea').some(x=>visible(x)&&x.value.trim()))return true;
  if(all(box,'input[type=hidden]').some(x=>x.value.trim()&&
      /(?:attachment|resume|document|uploaded[_-]?file|file[_-]?(?:id|url|name)|\bcv\b)/i.test(x.name+' '+x.id)))return true;
  if(box.matches('[data-uploaded=true]')||box.querySelector('[data-uploaded=true],[data-file-name]:not([data-file-name=""])'))return true;
  // A bare list of accepted extensions is not evidence of an existing upload.
  return /[\p{L}\p{N}_)\]-]\.(?:pdf|docx?|rtf|odt|txt)\b/iu.test(box.innerText||'');
}
// A visible, accessible single-document upload group can legitimately own a
// visually hidden native input. Never surface a bare hidden input or traverse
// an unrelated group to infer the document role.
function fileOwner(e){
  if(e.type!=='file'||e.closest('[inert],[hidden]'))return null;
  const container=e.closest('[role=group][aria-labelledby],.ashby-application-form-field-entry,li.application-question,.file-upload');
  if(!container||!visible(container)||container.querySelectorAll('input[type=file]').length!==1)return null;
  const prompts=attr(container,'aria-labelledby').trim().split(/\s+/).filter(Boolean)
    .map(k=>e.getRootNode().getElementById(k)).filter(x=>x&&container.contains(x)&&visible(x));
  const prompt=prompts.length===1?prompts[0]:container.querySelector('.ashby-application-form-question-title,.application-label,.upload-label,.file-upload__label');
  if(!prompt||!visible(prompt))return null;
  const label=labelText(prompt);
  if(!label||label.length>210)return null;
  const required=attr(container,'aria-required')==='true'||!!prompt.querySelector('.required,[class*=required]')||/[✱*]/.test(label);
  const existing=existingUpload(e,container);
  const trigger=all(container,'button[type=button],label,[role=button]').find(x=>visible(x)&&
    (x.control===e||/^(attach|upload|choose|select|add file|browse|joindre|anexar|anhängen|adjuntar|fichier|hochladen)\b/i.test(clean(x.innerText||attr(x,'aria-label')))));
  return {label,required,existing,trigger};
}
function fileVisible(e){
  return !!(visible(e)||Array.from(e.labels||[]).some(visible)||fileOwner(e)?.trigger);
}
function pdfCompatible(e){
  const types=attr(e,'accept').toLowerCase().split(',').map(x=>x.trim()).filter(Boolean);
  return !e.multiple&&!e.webkitdirectory&&(!types.length||types.some(x=>['.pdf','application/pdf','application/*','*/*'].includes(x)));
}
function guestMobile(e,label){
  // Some guest contact sections inherit the account view's ID prefix.
  // A telephone label, input type, name and autocomplete must agree. The
  // neighbouring identity fields must also identify this as guest entry.
  if(e.type!=='tel'||attr(e,'autocomplete')!=='tel'||!/^login view (?:mobile|phone)$/.test(norm(e.id))||
     !/^(?:phone|mobile|telephone)$/.test(norm(e.name))||!/^(?:mobile|phone|telephone) number$/.test(norm(label)))return false;
  const box=e.parentElement;
  if(!box||e.getRootNode().querySelector('input[type=password],input[autocomplete="one-time-code"],input[autocomplete=username]')||
     /\b(login|sign in|log in|verify|verification|one time|password|passcode|account|authentication)\b/.test(norm([attr(box,'aria-label'),attr(e.form,'aria-label'),labelText(box)].join(' '))))return false;
  if(all(e.form||box,'button,[type=submit],[role=button]').some(b=>
    /\b(log ?in|sign ?in|sign ?up|register|verify|code|account|password|authenticate)\b/.test(
      norm([text(b),b.value,attr(b,'aria-label')].join(' ')))))return false;
  return ['FirstName','LastName','Email'].every(key=>{
    const input=box.querySelector(':scope > #guest'+key);
    return input&&input.form===e.form&&visible(input)&&!input.disabled&&norm(attr(input,'aria-label'))===norm(key);
  });
}
// Answers the student gave once, reused on every site. Every description of a question in this
// document consults the same set, so a later recheck reaches the same concept and choice.
let student=null;
const follow=new WeakMap();
let hereUrl='',here=null;
function employers(){
  if(hereUrl===location.href&&here)return here;
  const parts=location.pathname.split('/').filter(Boolean),host=location.hostname,found=[];
  const board=new URLSearchParams(location.search).get('for');
  if(board)found.push(board);
  if(/(^|\.)(greenhouse\.io|lever\.co|ashbyhq\.com|smartrecruiters\.com|workable\.com)$/.test(host)&&parts[0]&&parts[0]!=='embed')found.push(parts[0]);
  if(/myworkdayjobs\.com$|recruitee\.com$|bamboohr\.com$|icims\.com$/.test(host))found.push(host.split('.')[0].replace(/^careers-/,''));
  const titled=clean(document.title).match(/\bat ([^|–—-]{2,50})/);
  if(titled)found.push(titled[1]);
  const site=document.querySelector('meta[property="og:site_name"]')?.content;
  if(site&&!/greenhouse|lever|ashby|workday/i.test(site))found.push(site);
  hereUrl=location.href;
  return here=[...new Set(FWBank.names(found.join(',')))];
}
// The page's location line, then its job data, then a title that names a country.
// Greenhouse's embedded form knows the job's location but does not show it. The worker reads it from the page.
let hiddenPlace=null;
function jobPlace(){
  const shown=text(document.querySelector('.job__location,.posting-categories .location,.posting-categories .sort-by-time,[data-automation-id=locations]'));
  if(shown.replace(/\b(?:hybrid|remote|on-?site|in-?office|flexible|multiple locations|various)\b|[^\p{L}]/giu,''))return shown.slice(0,200);
  for(const s of all(document,'script[type="application/ld+json"]'))try{
    const spots=[].concat(JSON.parse(s.textContent)?.jobLocation||[]).map(x=>x?.address).filter(Boolean)
      .map(a=>[a.addressLocality,a.addressRegion,typeof a.addressCountry==='string'?a.addressCountry:a.addressCountry?.name].filter(Boolean).join(', ')).filter(Boolean);
    if(spots.length)return spots.join('; ').slice(0,200);
  }catch{}
  if(hiddenPlace?.url===location.href)return hiddenPlace.place;
  return FWBank.jobNations(document.title).length?document.title.slice(0,200):'';
}
// Radio and button groups often put the question beside the control, not in its label.
function rowPrompt(e){
  const row=e.closest('li.application-question,.ashby-application-form-field-entry');
  if(!row)return '';
  const title=row.querySelector('.application-label');
  if(title)return labelText(title);
  const walk=document.createTreeWalker(row,NodeFilter.SHOW_TEXT),parts=[];
  for(let n;n=walk.nextNode();){
    if(e.compareDocumentPosition(n)&Node.DOCUMENT_POSITION_FOLLOWING||e.closest('label')?.contains(n))break;
    if(clean(n.data)&&visible(n.parentElement))parts.push(clean(n.data));
  }
  return clean(parts.join(' ')).slice(0,900);
}
// Boxes that belong to one question, such as a list of languages or a race question.
function boxGroup(e,box){
  const owner=box||e.closest('li.application-question,.ashby-application-form-field-entry');
  const boxes=owner?all(owner,'input[type=checkbox]'):[];
  return boxes.length>1?{owner,boxes}:null;
}
const second=new WeakMap();
function known(e,kind,peers,label,group,sec,box){
  if(!student?.answers?.confirmed||kind==='file'||kind==='password')return null;
  if(follow.has(e))return follow.get(e);
  const ctx={employers:employers(),place:jobPlace(),job:document.title,kind,record:/\b(?:education|experience|employment|work history)\b/i.test(sec||'')};
  if(kind==='checkbox'){
    const many=boxGroup(e,box);
    if(many){
      const prompt=group||text(many.owner.querySelector('.application-label,.ashby-application-form-question-title,legend,label'));
      ctx.options=many.boxes.map(b=>({e:b,label:clean(Array.from(b.labels||[]).map(labelText).join(' ')||attr(b,'aria-label')||b.value)}));
      const got=prompt&&FWBank.resolve(prompt,student,ctx);
      if(got?.concept==='languages'){
        const mine=ctx.options.find(o=>o.e===e),spoken=FWBank.names(got.value).some(n=>FWBank.squash(mine.label).startsWith(n));
        return spoken?{key:'ask:languages',policy:'fact',ask:'languages',answer:'true',basis:got.basis,check:true,said:mine.label}
          :{key:'ask:languages',policy:'covered',reason:'Not one of your languages'};
      }
      const hit=got&&FWBank.pick(ctx.options,got.concept,got.value);
      if(!hit)return null;
      return hit.e===e?{key:'ask:'+got.concept,policy:'fact',ask:got.concept,answer:'true',basis:got.basis,check:got.check,said:hit.label}
        :{key:'ask:'+got.concept,policy:'covered',reason:'Another choice answers this question'};
    }
    const alone=[group,label].filter((x,i,a)=>x&&a.indexOf(x)===i);
    for(const prompt of [label,alone.join(' ')]){
      const got=FWBank.resolve(prompt,student,ctx);
      // One lone box can only say yes, so it must be a notice and never a question with a No.
      if(got&&['notices','future'].includes(got.concept)&&got.value==='Yes')
        return {key:'ask:'+got.concept,policy:'fact',ask:got.concept,answer:'true',basis:got.basis,check:true,said:'Agreed'};
    }
    return null;
  }
  const native=['select','radio','radiogroup','toggle'].includes(kind);
  if(native)ctx.options=list({e,kind,peers});
  let got=FWBank.resolve(label,student,ctx);
  if(!got&&group&&group!==label)got=FWBank.resolve(group+' '+label,student,ctx);
  if(!got||native&&!FWBank.pick(ctx.options,got.concept,got.value,student))return null;
  if(kind==='date'&&!/^\d{4}-\d\d-\d\d$/.test(got.value)||kind==='number'&&!/^\d+(?:\.\d+)?$/.test(got.value)||['email','tel'].includes(kind)||kind==='url'&&got.concept!=='link'||kind==='month'&&!/^\d{4}-\d\d$/.test(got.value))return null;
  return {key:'ask:'+got.concept,policy:'fact',ask:got.concept,answer:got.value,basis:got.basis,check:got.check};
}
// "If yes, explain" needs nothing once the question before it is answered No.
function settleFollowUps(fields){
  let prior=null;const seen=new Set(fields.map(f=>f.e));
  // The scan lists fields by type. The question before this one is a matter of page order.
  const ordered=[...fields].sort((a,b)=>a.e.compareDocumentPosition(b.e)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1);
  for(const f of ordered){
    const when=FWBank.followUp(f.label);
    if(f.ask==='referrer'&&!f.required&&f.before===''){
      const note={key:'ask:followUp',policy:'covered',reason:f.basis||'Nobody referred you'};
      follow.set(f.e,note);Object.assign(f,note,{value:'',source:'answers'});
      if(f.signature)f.signature=signature(f);
      continue;
    }
    if(!when||!['text','textarea','combo','select'].includes(f.kind)){if(f.policy!=='covered')prior=f;continue}
    if(f.before!=='')continue;
    // A menu that already holds an answer can drop out of the scan. It is still the question before this one.
    const between=all(document,'input[role=combobox]').filter(e=>e!==f.e&&!seen.has(e)&&e.compareDocumentPosition(f.e)&Node.DOCUMENT_POSITION_FOLLOWING&&
      (!prior||prior.e.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING)&&selectedText(e)).at(-1);
    if(between)prior={e:between,kind:'combo',options:[],before:selectedText(between)};
    if(!prior)continue;
    const said=prior.before!==''?(prior.kind==='select'?clean(prior.e.selectedOptions?.[0]?.label):prior.options.find(o=>o.value===prior.before||o.e.checked)?.label||prior.before):
      prior.ask?(prior.match?.label||prior.value):'';
    const kind=FWBank.kindOf(said);
    // "If other, please say where": the menu had no Internships.com entry, so the box names it.
    const named=when==='other'&&prior.ask==='source'&&['text','textarea'].includes(f.kind);
    const spare=named||when==='yes'&&kind==='no'||when==='no'&&kind==='yes'||when==='other'&&said&&!/\bother\b/i.test(said);
    if(!spare){if(follow.delete(f.e))Object.assign(f,describe(f.e,f.peers));continue}
    const note=named?{key:'ask:source',policy:'fact',ask:'followUp',answer:FWBank.home,basis:'Where you found the job'}:
      f.required&&['text','textarea'].includes(f.kind)?
      {key:'ask:followUp',policy:'fact',ask:'followUp',answer:'N/A',basis:'Not needed after “'+clean(said).slice(0,40)+'”'}:
      {key:'ask:followUp',policy:'covered',reason:'Not needed after “'+clean(said).slice(0,40)+'”'};
    follow.set(f.e,note);
    Object.assign(f,note,{value:note.answer||'',source:'answers'});
    if(f.signature)f.signature=signature(f);
  }
}
// Ten boxes under one question are one question, not ten things left to do.
function gather(fields){
  const groups=new Map();
  for(const f of fields)if(f.kind==='checkbox'){
    const many=boxGroup(f.e,f.e.closest('fieldset,[role=group],[role=radiogroup]'));
    if(many)groups.set(many.owner,[...groups.get(many.owner)||[],f]);
  }
  for(const [owner,list] of groups){
    if(list.length<2||list.some(f=>f.ask))continue;
    const open=list.filter(f=>f.before==='');
    if(!open.length||open.some(f=>f.policy==='fact'))continue;
    const prompt=clean(list[0].group||text(owner.querySelector('.application-label,.ashby-application-form-question-title,legend,label'))).replace(/\s*[*✱]$/,'');
    if(!prompt)continue;
    const answered=open.length<list.length;
    open.forEach((f,i)=>{
      if(!answered&&!i){f.prompt=prompt;return}
      f.policy='covered';f.reason=answered?'You chose another answer':'Part of “'+prompt.slice(0,60)+'”';
    });
  }
}
function describe(e,peers,checking=false,inventory){
  const input=tag(e)==='input';
  const kind=peers?(tag(e)==='button'?'toggle':'radio'):tag(e)==='select'?'select':attr(e,'role')==='combobox'||attr(e,'aria-autocomplete')==='list'?'combo':input?e.type:e.isContentEditable?'rich':tag(e);
  const box=e.closest('fieldset,[role=group],[role=radiogroup]');
  let legend=box&&(refs(box)||attr(box,'aria-label')||text(box.querySelector(':scope > legend')))||'';
  // Some forms title a group with a loose label that points at nothing.
  if(!legend&&box&&kind==='checkbox'&&box.matches('fieldset')&&box.querySelectorAll('input[type=checkbox]').length>1){
    const loose=box.querySelector(':scope > label');
    if(loose&&!loose.control&&loose.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_FOLLOWING)legend=labelText(loose);
  }
  let label=clean(refs(e)||attr(e,'aria-label')||locationPrompt(e,checking)||Array.from(e.labels||[]).map(labelText).join(' '));
  const hint=clean([e.name,e.id,attr(e,'data-automation-id')].filter(Boolean).join(' '));
  if(peers)label=legend||nearby(e,true)||label;
  // A radio's individual Yes/No label doesn't identify the question. Only use
  // the public application row when ownership and the full prompt are clear.
  if(kind==='radio'&&/^(?:jobs|jobs\.eu)\.lever\.co$/.test(location.hostname)&&!legend){
    const row=e.closest('li.application-question');
    const prompt=row?.querySelector('.application-label,.text');
    if(prompt&&peers.length===2&&peers.every(x=>x.closest('li.application-question')===row)&&
       row.querySelectorAll('input[type=radio]').length===peers.length&&!prompt.querySelector('input')&&visible(prompt)){
      const question=labelText(prompt);
      // Keep consent, complex enrollment criteria and declarations out of this fallback.
      if(classify({label:question,kind}).key==='student')label=question;
    }
  }
  if(kind==='radio'&&student?.answers?.confirmed&&!legend&&list({e,kind,peers}).some(o=>o.label===label))label=rowPrompt(e)||label;
  if(kind==='toggle'){
    const outer=e.parentElement?.parentElement;
    label=legend||text(outer?.querySelector('label,.ashby-application-form-question-title,legend'))||labelText(outer)||label;
  }
  if(!label)label=nearby(e);
  if(/^(type here|start typing|search|(?:select|choose)(?: an? option)?|enter|your answer|type your response|hello example com)$/i.test(norm(label)))label='';
  if(!label&&/^[\p{L} ]+$/u.test(attr(e,'placeholder')))label=attr(e,'placeholder');
  const upload=kind==='file'?fileOwner(e):null;
  if(upload){
    // Keep independently named controls that contradict the visible title in the safety check.
    const direct=clean(attr(e,'aria-label')||Array.from(e.labels||[]).map(labelText).join(' '));
    if(direct&&!/^(attach|upload|choose file|select file|joindre|anexar|anhängen|adjuntar)$/i.test(direct)&&
       !norm(direct).includes(norm(upload.label)))label=upload.label+' '+direct;
    else label=upload.label;
  }
  let group=legend;
  if(!label&&legend)label=legend;
  const placeHeadings=[];
  let sec=section(e,placeHeadings,inventory?.heads);
  ({label,section:sec,group}=FWWorkday.describe(e,{label,section:sec,group}));
  if(ghRow(e)&&!FWAcademic.otherScope?.(norm(sec)))sec='Education';
  const entry=e.closest('.ashby-application-form-field-entry');
  if(entry){
    const prompt=entry.querySelector('.ashby-application-form-question-title,label');
    const heading=prompt?labelText(prompt):'';
    if(/\b(phd|ph d|doctoral|doctorate|postdoctoral|dissertation)\b/.test(norm(heading)))sec='Doctoral program';
  }
  const prompt={label,hint:guestMobile(e,label)?clean([e.name,attr(e,'data-automation-id')].join(' ')):hint,
    get placeContext(){return [...placeHeadings,attr(e,'title'),attr(e,'placeholder'),attr(e,'aria-description'),refs(e,'aria-describedby')].join(' ')},
    group,kind,section:sec,autocomplete:attr(e,'autocomplete').split(' ').at(-1)};
  const base=classify(prompt);
  let q=base.differentOwner?base:FWStudent.inspect(prompt)||FWAcademic.classify(prompt,base)||base;
  if(FWAcademic.isStudy?.(q)){
    const labels=[attr(e,'aria-label'),refs(e),...Array.from(e.labels||[]).map(n=>labelText(n))];
    const help=[attr(e,'title'),attr(e,'aria-description'),attr(e,'placeholder')];
    for(const key of attr(e,'aria-describedby').split(/\s+/).filter(Boolean)){
      const linked=e.getRootNode().getElementById(key);
      // An ID that names nothing describes nothing, such as an error not shown yet.
      // One found only outside this root is a note the control fails to reach.
      if(!linked&&!document.getElementById(key))continue;
      if(linked?.matches?.('[aria-live],[role=status]'))continue;
      const note=linked?.textContent?.trim()??null;
      // A menu's own prompt says nothing about the question and leaves the page once a search starts.
      if(note&&/^(?:please )?(?:(?:select|choose)(?: one| an option)?|search|type here|start typing)$/.test(norm(note)))continue;
      help.push(note);
    }
    q=FWAcademic.constrain(q,prompt,labels,help);
    if(q.academicContext&&q.key==='gpa'){
      q.academicContext+=JSON.stringify(['min','max','step','pattern','maxlength','minlength'].map(k=>attr(e,k)));
    }
  }
  if(kind==='file'){
    const present=upload?.existing??existingUpload(e);
    if(!pdfCompatible(e)||present)q={key:'',policy:'manual',reason:present?'Document already present':'Choose this document on the site'};
  }
  const owner=e.form;
  let protectedForm=owner&&inventory?.protectedForms.get(owner);
  if(owner&&protectedForm===undefined){
    protectedForm=!!owner.querySelector('input[type=password]');
    inventory?.protectedForms.set(owner,protectedForm);
  }
  if(protectedForm||e.closest('[role=search],nav,header,footer')||/^(sign in|log in|create account|subscribe|job alerts)/i.test(clean(attr(e.form,'aria-label'))))q={key:'',policy:'manual',reason:'Outside application scope'};
  const again=second.get(e);
  if(again&&q.policy==='fact'&&again.semantic===norm(label||e.name||e.id||''))q=again.note;
  if(q.reason!=='Outside application scope'&&['manual','unknown','suggest','essay'].includes(q.policy)&&!q.differentOwner){
    const saved=known(e,kind,peers,label,group,sec,box);
    if(saved)q=saved;
  }
  const semantic=norm(label||e.name||e.id||'');
  const required=!!(upload?.required||e.required||attr(e,'aria-required')==='true'||peers?.some(p=>p.required)||
    attr(box,'aria-required')==='true'||entry?.querySelector('.ashby-application-form-question-title-required')||
    /[*✱]|\brequired\b/i.test(label));
  const title=clean(label.replace(/[*✱]/g,''))||e.name||e.id||'Unlabeled field';
  return {e,peers,kind,section:sec,label:title.slice(0,250),required,id:id(e),semantic,group,...q};
}
function tree(){
  // Discard shared observations when this synchronous inventory finishes.
  // Every direct recheck and every later snapshot inspects the live tree.
  const inventory={heads:new Map(),protectedForms:new Map()};
  const inspect=(e,peers)=>describe(e,peers,false,inventory);
  const roots=[document],items=[];
  for(const root of roots){
    const start=items.length;
    watch(root);
    for(const host of all(root,'*'))if(host.shadowRoot&&visible(host)&&roots.length<55)roots.push(host.shadowRoot);
    const radios=new Map();
    for(const e of all(root,selector)){
      if(e.matches('input[type=hidden],[role=combobox]:has(input),[role=combobox]:has(select)')||e.disabled||e.matches(':disabled')||attr(e,'aria-disabled')==='true'||e.readOnly&&attr(e,'role')!=='combobox')continue;
      if(!visible(e)&&!(e.type==='file'&&fileVisible(e))&&!(e.type==='radio'&&Array.from(e.labels||[]).some(visible)))continue;
      if(e.type==='radio'){
        const k=(e.form?id(e.form):'doc')+'_'+(e.name||id(e));
        if(!radios.has(k))radios.set(k,[]);
        radios.get(k).push(e);
      }else items.push(inspect(e));
    }
    const ordinary=items.length;
    for(const b of all(root,'button[type=button][data-option="yes"][aria-pressed]')){
      const peers=all(b.parentElement,'button[type=button][data-option][aria-pressed]').filter(o=>visible(o)&&!o.disabled);
      if(peers.length===2&&peers.some(o=>attr(o,'data-option')==='no'))items.push(inspect(b,peers));
    }
    for(const peers of radios.values())items.push(inspect(peers[0],peers));
    // Grouped controls are discovered last. Restore the page's question
    // order so Tab and Next required don't jump across intervening prompts.
    if(items.length>ordinary&&items.length-start>1){
      const ordered=items.splice(start).sort(({e:a},{e:b})=>{
        const order=a.compareDocumentPosition?.(b);
        if(!order||order&Node.DOCUMENT_POSITION_DISCONNECTED)return 0;
        return order&Node.DOCUMENT_POSITION_FOLLOWING?-1:1;
      });
      for(const item of ordered)items.push(item);
    }
  }
  return items;
}
function list(f){
  if(f.kind==='select')return Array.from(f.e.options).filter(o=>!o.matches(':disabled')&&o.value!=='').map(o=>({e:o,label:clean(o.label),value:o.value}));
  if(f.kind==='toggle')return f.peers.map(o=>({e:o,label:text(o),value:attr(o,'data-option')}));
  if(f.peers)return f.peers.map(o=>({e:o,label:clean(refs(o)||attr(o,'aria-label')||labelText(o.labels?.[0])||o.value),value:o.value}));
  if(f.kind==='radiogroup')return all(f.e,'[role=radio]').filter(visible).map(o=>({e:o,label:text(o),value:attr(o,'data-value')||text(o)}));
  return [];
}
function selectedText(e){
  const box=e.closest('[class*="__control"],[class*="value-container"],[class*="control--"]')||e.parentElement;
  return text(box?.querySelector('[class*="single-value"],[class*="singleValue"],[data-selected-value]'))||
    (box?.querySelectorAll?all(box,'[class*="multi-value__label"],[class*="multiValueLabel"]').map(text).filter(Boolean).join(', '):'')||clean(attr(e,'aria-valuetext'));
}
function comboText(e){
  const stored=selectedText(e)||clean(e.value||'');
  if(stored||e.matches('input,textarea'))return stored;
  // Some closed menus render only a text node. Treat unknown display text
  // as an answer, even if the widget has no value property or change events.
  const shown=clean((e.innerText||'').replace(/[\u200B\uFEFF]/g,''));
  if(!shown||shown===attr(e,'aria-placeholder'))return '';
  const prompt=norm(shown);
  if(/^(?:please )?(?:select|choose)(?: (?:an? )?(?:option|value|item|one|country|state|province|city|location|degree|school))?$/.test(prompt))return '';
  return shown;
}
function read(f){
  const {e,kind}=f;
  if(FWWorkday.handles(f))return FWWorkday.read(f);
  if(kind==='toggle')return list(f).find(o=>attr(o.e,'aria-pressed')==='true')?.value||'';
  if(f.peers){
    // Native radio clicks also deselect checked peers the visible scan omitted.
    // Match only this named group in the same tree and form, including late mounts.
    const selected=f.peers.find(o=>o.checked)||e.name&&all(e.getRootNode(),'input[type=radio]:checked')
      .find(o=>o.name===e.name&&o.form===e.form);
    return selected?(selected.value||'checked'):'';
  }
  if(kind==='radiogroup')return list(f).find(o=>attr(o.e,'aria-checked')==='true')?.value||'';
  if(kind==='checkbox')return e.checked?'true':'';
  if(kind==='select')return e.selectedIndex===-1?'':e.value;
  if(kind==='combo')return comboText(e);
  if(kind==='rich')return text(e);
  if(kind==='file')return e.files?.[0]?.name||'';
  return e.value??'';
}
function signature(f,options){
  const doc=f.kind==='file'?[f.e.id,attr(f.e,'accept'),pdfCompatible(f.e),fileOwner(f.e)?.label,!!f.required]:null;
  const date=f.academic?.key==='endDate'?FWAcademic.dateHint(f):null;
  return JSON.stringify([doc,date,f.academicContext,f.phoneFormat,f.stateFormat,f.addressCountry,f.semantic, f.key, f.group,f.kind, f.e.name,attr(f.e,'aria-controls'), f.section,
    f.collection,f.row,f.recordGroup,(options||list(f)).map(o=>[o.label,o.value])]);
}
function viewKey(f){
  const e=f.e,form='form' in e?e.form:e.closest('form');
  return JSON.stringify([f.semantic,f.label,f.group,f.section,f.kind,f.required,
    e.name,attr(e,'role'),id(e.getRootNode()),form?id(form):null]);
}
// The panel receives only a document-local generation number. The context
// stays here. It can veto a stale confirmation but never approve a write.
function draftContext(f,afterWrite=false){
  const e=f.e,evidence=[];
  if(!afterWrite&&f.before!==''||f.options.length||
     e.readOnly||e.multiple||e.list||attr(e,'list')||attr(e,'aria-controls')||attr(e,'aria-owns')||
     !e.parentNode||!FWLearn.eligible?.(f,evidence)||!connected(f))return;
  if(!draftOwners.has(e.parentNode))draftOwners.set(e.parentNode,++draftNumber);
  return JSON.stringify([evidence,draftOwners.get(e.parentNode),e.id,e.placeholder,e.title,e.maxLength,
    e.minLength,e.pattern,attr(e,'autocomplete'),attr(e,'data-automation-id'),attr(e,'aria-description'),
    attr(e,'aria-labelledby'),attr(e,'aria-describedby'),refs(e,'aria-describedby'),
    attr(e.form,'action'),attr(e.form,'aria-label')]);
}
function bindDraft(f,item,prior,binding){
  if(item.status!=='review'||item.policy!=='unknown')return;
  binding.draftContext=draftContext(f);
  if(!binding.draftContext)return;
  const same=prior?.draftToken&&prior.url===binding.url&&prior.signature===binding.signature&&
    prior.view===binding.view&&prior.draftContext===binding.draftContext;
  item.draftToken=binding.draftToken=same?prior.draftToken:++draftNumber;
}
let scopeUrl='',scopeId='';
function scope(){
  if(scopeUrl!==location.href){scopeUrl=location.href;scopeId=FWLearn.site(scopeUrl)}
  return scopeId;
}
function ghRow(e){
  if(!/(^|\.)greenhouse\.io$/.test(location.hostname))return null;
  return e.id.match(/^(?:school|degree|discipline|(?:end|start)-(?:year|month))--(\d+)$/);
}
function rowType(f){
  if(f.key==='schoolEmail'||f.key==='email'&&/^(?:your )?personal e ?mail(?: address)?(?: optional| required)?$/.test(f.semantic)&&
     /^(?:education|academic information|student information)$/.test(norm(f.section)))return null;
  const t=norm(f.section+' '+f.e.name+' '+f.e.id);
  const job=!['yearsExperience','email','phone','firstName','lastName','fullName'].includes(f.key);
  if(job&&(FWPolicy.jobHeading(norm(f.section))||FWPolicy.jobHeading(norm(f.group))))return 'experience';
  if((f.key==='endDate'&&/graduat/.test(f.semantic))||/\b(education|school|academic|university)\b/.test(t)||['school','degree','major','gpa'].includes(f.key))return 'education';
  if(job&&/\b(experience|employment(?! application)|work history|work record|job \d|employer \d|work entry)\b/.test(t))return 'experience';
  return null;
}
function jobConstraint(title){
  const s=norm(title).replace(/^(?:your|the) /,'').replace(/ (?:details|information)$/,'');
  if(!FWPolicy.jobHeading(s))return '';
  const ordinal=/^(penultimate|antepenultimate) (?:position|job|role|employment|employer|company)$/.exec(s);
  if(ordinal)return ordinal[1]==='penultimate'?2:3;
  const ranked=/^(?:(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th) )?most recent (?:position|job|role|employment|employer|company)$/.exec(s);
  if(ranked){
    const n=ranked[1]||'first';
    return ({first:1,second:2,third:3,fourth:4,fifth:5})[n]||Number(n[0]);
  }
  if(/^(?:employment|job|role|position|employer|company) (?:immediately )?before (?:(?:your|the) )?current(?: (?:role|job|position|employment|employer|company|one))?$/.test(s))return 'before';
  if(/^(?:current|present) (?:employment|employer|job|role|position|company|work experience)$/.test(s))return 'current';
  if(/^(?:previous|prior|former|past|earlier) (?:employment|employer|job|role|position|company|work experience|experience)(?: \d+)?$/.test(s))return 'past';
  if(/^(?:employment|work|professional|job|experience|employer|company)(?: employment| history| record| entry| experience)?(?: \d+)?$/.test(s))return '';
  return 'review';
}
function rolePeriod(row){
  const headers=row.flatMap(f=>[f.section,f.group]);
  for(const f of row){
    if(['company','jobTitle'].includes(f.key)&&/\b(current|present|most recent|last)\b/.test(f.semantic)){
      headers.push(f.semantic.replace(/^(?:your |the )/,'').replace(/ (?:name|title)$/,''));
    }
  }
  const values=new Set(headers.map(jobConstraint).filter(Boolean));
  return values.size>1?'review':[...values][0]||'';
}
// Use an explicit rank only if the profile dates prove a single timeline.
// An undated entry, overlap, future start or simultaneous end is ambiguous.
function timeline(records,now=new Date()){
  const month=x=>typeof x==='string'&&/^(?:19|20)\d{2}-(0[1-9]|1[0-2])$/.test(x);
  const today=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0');
  const rows=[];
  for(const [index,r] of records.entries()){
    const start=r?.startDate,current=r?.current===true||r?.current==='Yes';
    const end=current?'9999-12':r?.endDate;
    if(!month(start)||start>today||current&&r.endDate||
       !current&&(!month(end)||start>end||end>today))return [];
    rows.push({start,end,current,index});
  }
  rows.sort((a,b)=>b.end.localeCompare(a.end));
  if(rows.some((r,i)=>i>0&&r.end>=rows[i-1].start))return [];
  return rows;
}
function inPeriod(record,period){
  if(period==='review'||period==='before'||typeof period==='number')return false;
  if(!period)return true;
  const current=record.current===true||record.current==='Yes';
  if(period==='current')return current&&!record.endDate;
  return !current&&(record.current===false||record.current==='No'||!!record.endDate);
}
function structuredIndex(e){
  // education[1][school] is a row and field. A trailing ID like school-20
  // is only a control counter. Never join the name and ID to find a row.
  const syntax=/\b(?:education|experience|jobs|work|employment|schools?) (\d+) (?:school|institution|university|degree|major|discipline|gpa|company|employer|name|job|role|title|start|end|location|description|current)\b/;
  return ghRow(e)||norm(e.name).match(syntax)||norm(e.id).match(syntax);
}
function assignRows(fields,p){
  const buckets={education:new Map(),experience:new Map()};
  const memberships=[],shapes={education:new Map(),experience:new Map()};
  for(const f of fields){
    if(f.policy!=='fact')continue;
    const type=rowType(f);if(!type)continue;
    const explicit=FWWorkday.row(f.e);
    const numbered=explicit?null:structuredIndex(f.e);
    const parents=[];
    // Field-level layout wrappers (including .row, .entry and role=group)
    // are common. A record boundary needs more evidence than a CSS name.
    if(!numbered&&!explicit){
      for(let box=f.e.parentElement;box&&box!==document.body&&box!==f.e.form;box=box.parentElement){
        if(!box.matches('fieldset,section,article,li,tr,[data-row],[data-index],[role=group],.row,[class*="entry" i],[class*="record" i],[class*="experience" i],[class*="education" i]'))continue;
        parents.push(box);
        if(!shapes[type].has(box))shapes[type].set(box,new Map());
        const counts=shapes[type].get(box);
        counts.set(f.key,(counts.get(f.key)||0)+1);
      }
    }
    memberships.push({type,f,explicit,numbered,parents});
  }
  for(const {type,f,explicit,numbered,parents} of memberships){
    let box=explicit;
    for(const ancestor of parents){
      const keys=shapes[type].get(ancestor);
      // A section with multiple employers/schools spans more than one
      // record. A two-column layout within one employer still binds once.
      if(['company','jobTitle','school'].some(k=>keys.get(k)>1))break;
      if(keys.size>1)box=ancestor;
      if(box&&ancestor.matches('fieldset,article,li,tr,[data-row],[data-index]'))break;
    }
    if(type==='education'&&(numbered||explicit||box?.matches('[data-row],[data-index]')))f.academicRow=true;
    // One school can also have a separate summary GPA or graduation prompt.
    const singular=type==='education'&&p.education?.length===1&&
      ['endDate','gpa','major','school','degree','degreeLevel'].includes(f.key)&&
      !numbered&&!box&&!/second|other|previous|prior|earlier|high school/.test(f.semantic);
    const key=singular?'summary':numbered?'n'+numbered[1]:box?id(box):f.section||'single';
    f.recordGroup=key;
    const map=buckets[type];if(!map.has(key))map.set(key,[]);
    map.get(key).push(f);
  }
  for(const [type,map] of Object.entries(buckets)){
    const records=Array.isArray(p[type])?p[type]:[];
    if(map.has('summary')&&map.size===2&&map.has('n0')){
      map.get('n0').push(...map.get('summary'));map.delete('summary');
    }
    const ordered=[...map.entries()];
    // Explicitly numbered collection controls can be rendered out of order.
    // Unnumbered sections retain document order. Existing values win below.
    if(ordered.every(([k])=>/^n\d+$/.test(k)))
      ordered.sort(([a],[b])=>Number(a.slice(1))-Number(b.slice(1)));
    const rows=ordered.map(([,row])=>row);
    if(!records.length&&type!=='experience')continue;
    const used=new Set();
    const periods=rows.map(row=>type==='experience'?rolePeriod(row):'');
    const orderedDates=periods.some(Boolean)?timeline(records):[];
    const candidates=rows.map((row,idx)=>{
      if(type==='experience'&&['company','jobTitle'].some(key=>row.filter(f=>f.key===key).length>1))return [];
      const observed=row.filter(f=>clean(read(f))&&['company','jobTitle','school','major','degree'].includes(f.key));
      const fits=r=>observed.every(f=>matches(f.kind==='select'?f.e.selectedOptions[0]?.label:read(f),r[f.key],f.key));
      // An unnumbered current-program question is not a request for record
      // zero. Existing linked answers must also belong to the active row.
      if(type==='education'&&records.length>1&&row.some(f=>f.academic?.current)&&
         !row.some(f=>f.academicRow||/\beducation \d+\b/.test(norm(f.section)))){
        const current=FWStudent.enrollment(p);
        if(!current?.active||!fits(records[current.index]))return [];
        row.forEach(f=>{if(f.academic?.current)f.activeStudy=true});
        return [current.index];
      }
      const request=periods[idx];
      if(request==='before'||typeof request==='number'){
        const role=request==='before'?(orderedDates[0]?.current?orderedDates[1]:null):orderedDates[request-1];
        // A promotion can create two job records at the same employer.
        // Employer rank is then ambiguous even with unambiguous role dates.
        const companies=typeof request==='number'&&request>1&&row.some(f=>
          [f.section,f.group].some(s=>/\b(?:employer|company)\b/.test(norm(s))))?
          orderedDates.slice(0,request).map(r=>norm(records[r.index].company)):[];
        if(!role||companies.some(c=>!c)||new Set(companies).size!==companies.length||!fits(records[role.index])){
          row.forEach(f=>{f.reason='Check the order and dates of these jobs'});
          periods[idx]='review';
          return null;
        }
        return [role.index];
      }
      if(request==='review'){
        row.forEach(f=>{f.reason='Confirm which job this section describes'});
        return null;
      }
      if(request==='current'&&!observed.length&&records.filter(r=>inPeriod(r,'current')).length>1){
        row.forEach(f=>{f.reason='Choose one of the current jobs in your profile'});
        periods[idx]='review';
        return null;
      }
      if(!observed.length)return null;
      return records.map((r,i)=>inPeriod(r,request)&&fits(r)?i:-1).filter(i=>i>=0);
    });
    const bind=(row,i)=>row.forEach(f=>{f.record=records[i]||{};f.row=i;f.collection=type;});
    // Resolve constrained records first. Never reuse a record or break a tie by score.
    const pending=new Set(rows.map((r,i)=>i).filter(i=>candidates[i]));
    for(let k=0;k<rows.length&&pending.size;k++){
      const forced=new Map();
      for(const i of pending){
        const left=candidates[i].filter(j=>!used.has(j));
        if(left.length===1)forced.set(left[0],forced.has(left[0])?null:i);
      }
      let progress=false;
      for(const [j,i] of forced)if(i!=null){bind(rows[i],j);pending.delete(i);used.add(j);progress=true}
      if(!progress)break;
    }
    // Explicitly dated sections have priority over generic work history.
    // The editor asks for most recent first within each such section.
    for(const constrained of [true,false])rows.forEach((row,i)=>{
      if(row[0].record||Boolean(periods[i])!==constrained)return;
      const available=periods[i]==='past'&&orderedDates.length?orderedDates.map(r=>r.index):records.map((_,n)=>n);
      const j=pending.size?-1:(available.find(n=>!used.has(n)&&inPeriod(records[n],periods[i]))??-1);
      bind(row,j);if(j>=0)used.add(j);
    });
  }
}
function fact(f,p){
  if(f.ask){f.source='answers';return f.answer}
  const student=FWStudent.answer(f,p);
  if(student){
    f.reason=student.reason;
    if(student.value){
      f.basis=student.reason;
      f.source='derived';
      if(f.key==='currentHighestLevel')f.matchKey='degreeLevel';
    }
    return student.value;
  }
  const academic=FWAcademic.resolve(f,p);
  if(academic){
    f.academic=academic;
    if(academic.reason)f.reason=academic.reason;
    return academic.value;
  }
  const r=f.record||p,k=f.key, label=norm(f.label);
  if(!f.record&&['company','jobTitle'].includes(k)&&rowType(f)==='experience')return '';
  if(FWPolicy.addressKeys.has(k)&&(!f.record&&rowType(f)||f.addressCountry&&!matches(r.country,f.addressCountry,'country')))return '';
  if((k==='student'||k==='enrollmentAndField')&&(p.student===true||p.student==='Yes')&&FWAcademic.conflictsWithCurrent(p)){
    f.reason='Confirm current enrollment and study dates';return '';
  }
  let v=r[k];
  if(k==='degreeLevel'&&!v)v=p.degreeLevel;
  if(k==='enrollmentAndField'){
    const active=FWStudent.enrollment(p);
    v=(p.student===true||p.student==='Yes')&&active?.active&&active.school&&active.major?
      ['Yes',active.school,active.major].join(', '):'';
  }
  if(k==='degree'&&f.kind==='combo'&&p.degreeLevel&&(!f.record||f.row===0))v=p.degreeLevel;
  if(k==='student')v=p.student===true||p.student==='Yes'?'Yes':p.student===false||p.student==='No'?'No':'';
  if(k==='endDate'&&/graduat/.test(label)&&!v)v=p.expectedGraduation;
  if(k==='fullName')v=p.fullName||[p.firstName,p.lastName].filter(Boolean).join(' ');
  if(k==='preferredFullName'){
    const preferred=clean(p.preferredName);
    v=preferred&&p.lastName?(norm(preferred).endsWith(' '+norm(p.lastName))?preferred:preferred+' '+p.lastName):'';
  }
  if(k==='middleInitial')v=p.middleName?.[0];
  if(k==='cityAndState')v=!f.record&&clean(p.city)&&clean(p.state)?[clean(p.city),clean(p.state)].join(', '):'';
  if(k==='residence'||k==='cityAndCountry'){
    const location=(k==='residence'?[p.city,p.state,p.country]:[p.city,p.country]).map(clean);
    v=!f.record&&location.every(Boolean)?location.join(', '):'';
    if(v){f.basis=k==='residence'?'Current city, region and country':'Current city and country';f.source='derived'}
  }
  if(k==='location'&&!v&&!f.record)v=[p.city,p.state].filter(Boolean).join(', ');
  if(!f.record&&['company','jobTitle'].includes(k)&&!v)v=p.experience?.find(x=>x.current)?.[k];
  if(k==='phone'&&v){
    const digits=String(v).replace(/\D/g,'');
    const national=p.phoneCode&&String(v).startsWith(p.phoneCode)?digits.slice(String(p.phoneCode).replace(/\D/g,'').length):digits;
    if(f.phoneFormat){
      const code=clean(p.phoneCode),local=f.phoneFormat==='national';
      if(!/^\+[1-9][\d .()-]+$/.test(clean(v))||digits.length>15||digits.length<7||
         (local||code)&&(!/^\+[1-9]\d{0,2}$/.test(code)||!clean(v).startsWith(code)||digits.length-code.length+1<6)||
         !local&&f.e.closest('.iti'))return '';
      const number=local?digits.slice(code.length-1):digits;
      if(f.kind!=='number')return local?number:'+'+number;
      if(!/^[1-9]\d{5,14}$/.test(number))return '';
      const check=f.e.cloneNode(false);
      check.value=number;
      return check.value===number&&check.validity.valid?number:'';
    }
    if(f.kind==='number'){
      // Phone inputs implemented as numbers reject a leading plus and formatting.
      // Keep the full calling code unless the page explicitly owns that prefix.
      if(!/^\+?[\d .()-]+$/.test(String(v).trim()))return '';
      const raw=f.e.closest('.iti')||/national|without country/.test(label)?national:digits;
      if(!/^[1-9]\d{6,14}$/.test(raw))return '';
      const check=f.e.cloneNode(false);
      check.value=raw;
      return check.value===raw&&check.validity.valid?raw:'';
    }
    if(f.e.maxLength===national.length || f.e.closest('.iti') || /national|without country/.test(label))v=national;
    else if(f.e.maxLength>0&&f.e.maxLength<String(v).length&&digits.length<=f.e.maxLength)v=digits;
  }
  if(/Date$/.test(k)&&v){
    const [y,m]=String(v).split('-');
    if(label.includes('year')&&!label.includes('month'))v=y;
    else if(label.includes('month')&&!label.includes('year')){v=m;f.matchKey='month'}
    else if(f.kind==='month')v=y+'-'+m;
    else if(/mm.yyyy/i.test(f.e.placeholder)||/month (and )?year/.test(label))v=m+'/'+y;
    else if(f.kind==='date'&&String(v).length!==10)return '';
  }
  if(k==='state'&&v&&f.stateFormat)return matches(r.country,'US','country')?FWPolicy.usState(v,f.stateFormat):'';
  if(k==='state'&&v&&f.e.maxLength===2)v=(aliases(v,k)[0]||'').toUpperCase();
  return v===0?'0':v===true?'true':v===false?'false':String(v??'').trim();
}
function snapshot(p,memory=[],localSuggestions=false){
  student=p;
  const fields=tree();assignRows(fields,p);
  const here=scope();
  for(const f of fields){
    f.before=read(f);
    if(f.kind==='combo'&&f.key==='country'&&f.e.id==='country'&&/greenhouse\.io$/.test(location.hostname))f.phoneMenu=true;
    f.options=list(f); f.signature=signature(f,f.options);
    f.source='profile'; f.value=fact(f,p);
    // Do not type a derived string into a widget that requires a native selection.
    if(['cityAndState','cityAndCountry','residence'].includes(f.key)&&FWGeo.handles({key:'location',e:f.e}))f.value='';
    if((f.kind==='combo'||f.kind==='select'||FWGeo.handles(f))&&['location','city','cityAndState'].includes(f.key)){
      // The home address is never a fallback for a school or workplace.
      const owner=f.record||p;
      const parts=f.key==='location'?clean(f.value).split(/\s*,\s*/):[];
      const region={city:owner.city,state:owner.state,country:owner.country};
      if(f.record&&!region.city&&parts.length>=2&&parts.length<=3){
        [region.city,region.state,region.country]=parts;
      }
      if(f.value&&region.city&&region.state&&(norm(f.value)===norm(region.city)||FWGeo.exact(f.value,region)))
        f.geo=region;
      else if(f.kind!=='select'||f.key!=='city'){
        f.value='';f.reason='Check the city and region for this location';
      }
    }
    const memoryId=here&&['unknown','suggest'].includes(f.policy)?JSON.stringify([here,f.semantic,f.group,f.kind,f.options.map(x=>[x.label,x.value])]):'';
    f.memoryId=memoryId;f.scope=here;
    if(f.policy==='suggest'){
      f.value=choose(f.options,'No','family')?.label||'No'; f.source='suggestion'; f.reason='Unconfirmed default. Check this employer before choosing.';
      if(!['radio','select','radiogroup','toggle'].includes(f.kind)||!choose(f.options,'No','family')||!choose(f.options,'Yes','family')){f.policy='manual';f.value='';f.reason='No unambiguous Yes and No options'}
    }
    if(f.policy==='suggest'||f.policy==='unknown'){
      const plan=here?FWLearn.plan(f,p,memory):{opts:[]};
      f.learnable=plan.opts;f.link=plan.link;f.votes=plan.votes;
      if(localSuggestions && f.policy==='unknown' && f.learnable.length)f.features=FWIntelligence.features(f);
      if(plan.suggestion&&f.semantic){
        f.value=plan.suggestion;f.source='saved';f.reason='Saved for this question and site. Confirm before filling.';
        if(plan.verified&&f.policy==='unknown'){
          f.policy='fact';f.learned=true;f.source='learned';f.reason='Two or more confirmations on this site';
        }
      }
    }
    if(!['suggest','fact','unknown'].includes(f.policy))f.value='';
    if(f.phoneMenu){
      f.value=p.phoneCountry||p.country||'';f.dial=p.phoneCode;
    }
    if(f.policy==='fact'&&f.before===''&&(f.kind==='select'||f.kind==='radio'||f.kind==='radiogroup'||f.kind==='toggle')){
      f.match=optionFor(f.options,f);
      if(f.kind==='select'&&f.match&&FWPolicy.addressKeys.has(f.key)&&f.options.some(o=>o!==f.match&&o.value===f.match.value))f.match=null;
      if(!f.match&&f.value)f.reason='No unique matching choice';
    }
  }
  // The strict rules knew the question but had no value or no matching choice. The profile may still settle it.
  if(p?.answers?.confirmed)for(const f of fields)if(f.policy==='fact'&&!f.ask&&f.before===''&&(!f.record||!f.value||f.options.length&&fields.filter(x=>x.key===f.key).length===1)&&
      (!f.value||['select','radio','radiogroup','toggle'].includes(f.kind)&&!f.match)){
    const note=known(f.e,f.kind,f.peers,f.label,f.group,f.section,f.e.closest('fieldset,[role=group],[role=radiogroup]'));
    if(!note||note.policy!=='fact'||!FWFacts.owns(note.ask))continue;
    second.set(f.e,{semantic:f.semantic,note});
    Object.assign(f,{academic:undefined,derivation:undefined,matchKey:undefined,geo:undefined,record:undefined,reason:''},note,{value:note.answer,source:'answers'});
    f.signature=signature(f,f.options);
    if(f.options.length)f.match=optionFor(f.options,f);
  }
  if(p?.answers?.confirmed){settleFollowUps(fields);gather(fields)}
  // Repeated identical prompts in one document cannot establish ownership
  // of a remembered answer. Keep these controls for page-level review.
  const seen=new Set(),duplicates=new Set();
  for(const f of fields)if(f.memoryId){
    if(seen.has(f.memoryId))duplicates.add(f.memoryId);
    seen.add(f.memoryId);
  }
  for(const f of fields)if(duplicates.has(f.memoryId)){
    Object.assign(f,{policy:'manual',value:'',learned:false,learnable:[],features:null,
      reason:'Repeated question. Check which record each answer belongs to.'});
  }
  return fields;
}
function emit(e){
  e.dispatchEvent(new Event('input',{bubbles:true,composed:true}));
  e.dispatchEvent(new Event('change',{bubbles:true,composed:true}));
}
function setNative(e,k,v){
  const proto=tag(e)==='select'?HTMLSelectElement.prototype:tag(e)==='textarea'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto,k).set.call(e,v);
}
function trigger(el,type){
  el.dispatchEvent(new MouseEvent(type,{bubbles:true,cancelable:true,view:window,button:0,buttons:type==='mousedown'?1:0}));
}
function connected(f){
  // The chosen radio may be a different element from the leading field.
  // Recheck the native group before clicking or reverting any member.
  if(f.kind==='radio'&&(!f.peers?.length||f.peers.some(p=>!p.isConnected||p.type!=='radio'||p.name!==f.e.name||
     p.form!==f.e.form||p.getRootNode()!==f.e.getRootNode()||
     p.disabled||p.matches(':disabled')||attr(p,'aria-disabled')==='true')))return false;
  return f.e.isConnected && !changed.has(f.e) && !f.e.disabled && !f.e.matches(':disabled') && attr(f.e,'aria-disabled')!=='true' && !f.peers?.some(p=>changed.has(p)) && (visible(f.e)||f.kind==='radio'||(f.kind==='file'&&fileVisible(f.e)));
}
function safeChoice(e){
  return !e.closest('a,button:not([type="button"]),[role="link"],[type="submit"],[type="reset"]');
}
// One rendered frame, so queued framework updates land. Hidden tabs use the timer.
const frame=()=>new Promise(done=>{
  const timer=setTimeout(done,34);
  globalThis.requestAnimationFrame?.(()=>{clearTimeout(timer);setTimeout(done,0)});
});
// Resolve once the node stops changing for `ms`, or at `until`.
function quiet(node,ms,until){
  return new Promise(done=>{
    let timer;
    const observer=new MutationObserver(wait);
    function wait(){clearTimeout(timer);timer=setTimeout(finish,Math.max(0,Math.min(ms,until-performance.now())))}
    function finish(){observer.disconnect();done()}
    if(node)observer.observe(node,{subtree:true,childList:true,characterData:true,attributes:true});
    wait();
  });
}
// Wait on the active widget, including portalled options. The timeout covers a
// late-mounted owner, property-only changes and cancelled or dropped responses.
function menuWatch(token,e,box){
  let busy=null,emptySince=0;
  function reset(){busy=null;emptySince=0}
  // `complete`: the whole list showed before the search, so typing only filtered it.
  function empty(complete){
    const b=box();
    if(b&&attr(b,'aria-busy')==='true')busy=b;
    // A blank list, or a transient message during debounce, is not final.
    const finished=b&&busy===b&&attr(b,'aria-busy')==='false'&&!!b.querySelector('[role=status]');
    const filtered=complete&&!busy&&!b?.hasAttribute('aria-busy');
    if(!(finished||filtered)||!visible(b)||b.querySelector('[role=option],[role=progressbar],progress')||
        !/^no (?:options|matches|results)(?: found| available)?$/.test(norm(text(b)))){
      emptySince=0;return false;
    }
    emptySince ||= performance.now();
    return performance.now()-emptySince>=(finished?500:300);
  }
  function next(ms){
    if(ms<=0||token.cancelled||location.href!==token.url)return Promise.resolve();
    const target=box();
    return new Promise(resolve=>{
      const observer=new MutationObserver(records=>{
        if(target||!e.isConnected||records.some(r=>r.target===e)||box())wake();
      });
      const timer=setTimeout(wake,Math.ceil(ms));
      function wake(){
        clearTimeout(timer);
        observer.disconnect();
        e.removeEventListener('blur',wake);
        token.wake=null;
        resolve();
      }
      token.wake=wake;
      e.addEventListener('blur',wake,{once:true});
      observer.observe(e,{attributes:true,attributeFilter:['disabled','readonly','aria-controls','aria-owns','aria-expanded','aria-busy']});
      if(target)observer.observe(target,{subtree:true,childList:true,characterData:true,attributes:true,
        attributeFilter:['hidden','class','style','aria-busy','aria-disabled','aria-hidden','disabled','role','data-value']});
      else {
        // A portal can mount elsewhere in this root. Observe insertions only
        // until the explicitly referenced box appears.
        const scope=attr(e,'aria-controls')||attr(e,'aria-owns')?e.getRootNode():e.parentElement;
        if(scope)observer.observe(scope,{subtree:true,childList:true});
      }
    });
  }
  return {next,empty,reset};
}
function sameFormat(live,f){
  return live.phoneFormat===f.phoneFormat&&live.stateFormat===f.stateFormat&&live.addressCountry===f.addressCountry;
}
function sameQuestion(f){
  const live=describe(f.e,f.peers,true);
  return live.key===f.key&&sameFormat(live,f)&&live.semantic===f.semantic&&live.kind===f.kind&&
    live.policy===f.policy&&live.section===f.section&&live.group===f.group&&live.academicContext===f.academicContext;
}
function sameGraduation(f){
  return f.academic?.key!=='endDate'||(
    f.academic.hint!=null&&FWAcademic.dateHint(f)===f.academic.hint&&sameQuestion(f)&&
    FWAcademic.validDateInput(f,f.value));
}
function comboBox(e,preexisting){
  const root=e.getRootNode();
  const ids=[...new Set((attr(e,'aria-controls')+' '+attr(e,'aria-owns')).split(/\s+/).filter(Boolean))];
  if(ids.length)return ids.length===1?root.getElementById(ids[0]):null;
  const boxes=all(root,'[role=listbox]').filter(visible);
  return boxes.length===1&&!preexisting.has(boxes[0])?boxes[0]:null;
}
function openOptions(box,f){
  if(!box||attr(box,'aria-busy')==='true')return [];
  const options=[];
  for(const e of all(box,'[role=option]')){
    // Long country lists are common. Read every label, but only force style
    // and geometry checks for possible matches. Empty code labels and
    // compound locations still go through the full choice policy.
    const label=text(e);
    if(f.key==='country'&&norm(label)&&!matches(label,f.value,'country'))continue;
    if(visible(e)&&safeChoice(e)&&!e.closest('[aria-disabled=true],[disabled]')&&!e.querySelector('a,button,input'))
      options.push({label,value:attr(e,'data-value'),e});
  }
  return options;
}
function optionFor(opts,f){
  if(f.ask)return FWBank.pick(opts,f.ask,f.value,student);
  // Never break a geographic tie by falling back to one literal spelling.
  const qualified=f.key==='location'||f.key==='cityAndState'||f.key==='city'&&
    (f.kind==='combo'||opts.some(o=>o.label.includes(',')));
  if(!qualified){
    const hit=FWAcademic.choose(opts,f.value,f.matchKey||f.key,f);
    if(hit||f.kind!=='combo'||!student?.answers?.confirmed||f.policy!=='fact')return hit;
    if(f.key==='state'){
      const named=opts.filter(o=>matches(clean(o.label).replace(/,\s*(?:United States(?: of America)?|USA?)$/i,''),f.value,'state'));
      if(named.length===1)return named[0];
    }
    // The choices are only known now, so the saved facts get a second look at them.
    const got=opts.length>1&&/^(?:gpa|endDate|state|degree|degreeLevel|student|location)$/.test(f.key)&&FWFacts.resolve(f.label,student,{kind:'combo',options:opts,place:jobPlace(),job:document.title});
    return got?FWFacts.pick(opts,got.concept,got.value):null;
  }
  const hits=opts.filter(o=>FWGeo.exact(o.label,f.geo));
  if(!hits.length&&f.key==='location'&&f.kind==='combo'&&student?.answers?.confirmed){
    const got=FWFacts.resolve(f.label,student,{kind:'combo',options:opts});
    if(got)return FWFacts.pick(opts,got.concept,got.value);
  }
  return hits.length===1?hits[0]:null;
}
async function combo(f,token){
  const e=f.e,root=e.getRootNode();
  if(e.matches('button:not([type="button"]),a')||e.closest('[role=link]'))return false;
  const existing=new Set(all(root,'[role=listbox]').filter(visible));
  const box=()=>comboBox(e,existing);
  const watch=menuWatch(token,e,box);
  let typed=false,picked=false,ambiguous=false,listed=false;
  const focused=()=>root.activeElement===e||!e.matches('input,button,[tabindex]')&&
    (!root.activeElement||root.activeElement===e.ownerDocument.body);
  const current=()=>connected(f)&&!token.cancelled&&location.href===token.url&&
    focused()&&read(f)===(typed?f.value:'')&&sameGraduation(f);
  const choice=()=>{
    if(attr(e,'aria-expanded')==='false')return null;
    const opts=openOptions(box(),f),hit=optionFor(opts,f);
    // Filtering a tie can hide one of two equivalent labels. Stop before typing.
    if(!hit&&(f.geo||f.key==='state'||f.key==='country')&&opts.some(o=>
      matches(o.label||o.value,f.value,f.key)||f.geo&&FWGeo.exact(o.label,f.geo)))ambiguous=true;
    if(f.dial&&hit&&hit.label.includes('+')&&!hit.label.replace(/\s/g,'').includes(f.dial))return null;
    return hit;
  };
  try{
    e.focus({preventScroll:true});
    // Give focus handlers a frame to open an input's menu; buttons get longer.
    if(attr(e,'aria-expanded')!=='true')await (e.matches('input')?frame():watch.next(52));
    if(!current())return false;
    if(attr(e,'aria-expanded')!=='true'){
      trigger(e,'mousedown');
      if(!current())return false;
      trigger(e,'mouseup');
      if(!e.matches('input')&&attr(e,'aria-expanded')!=='true')trigger(e,'click');
      if(attr(e,'aria-expanded')!=='true')await watch.next(60);
      if(current()&&attr(e,'aria-expanded')==='false'&&attr(e,'role')==='combobox')
        e.dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,cancelable:true,key:'ArrowDown',code:'ArrowDown'}));
    }
    let changedAt=performance.now();
    const searchAt=changedAt+90,end=searchAt+(e.matches('.ashby-application-form-input-autocomplete')?3000:f.key==='school'?1440:750);
    while(current()&&performance.now()<end){
      const hit=choice();
      if(ambiguous)break;
      if(hit){
        const old=hit.e,owner=box();
        // A list that was already there needs only to stop changing. Search
        // results can arrive in parts, so they keep the longer wait.
        if(typed)await pause(Math.max(50,Math.ceil(changedAt+105-performance.now())));
        else{await frame();await quiet(owner,32,changedAt+105)}
        if(!current()||!sameQuestion(f))return false;
        const stable=()=>{
          const next=choice();
          return owner===box()&&next?.e===old&&next.label===hit.label&&next.value===hit.value;
        };
        if(!stable())continue;
        f.flag=Array.from(old.querySelector('.iti__flag')?.classList||[]).find(c=>/^iti__[a-z]{2}$/.test(c));
        f.chosen=hit.label;
        // Search text can equal the requested value even if selection failed.
        // Only a change during the click or an independent selection display
        // can confirm that case. Preserve ambiguous text for manual review.
        f.filterOnly=typed;
        const committed=()=>{f.filterOnly=false};
        if(typed)for(const name of ['input','change'])e.addEventListener(name,committed);
        try{
          trigger(old,'mousedown');
          if(current()&&stable()){
            trigger(old,'mouseup');
            if(current()&&stable())trigger(old,'click');
          }
          picked=true;
          // Go on as soon as the answer reads back.
          for(const by=performance.now()+70;!testValue(f)&&!token.cancelled&&performance.now()<by;)await frame();
        }finally{
          if(typed)for(const name of ['input','change'])e.removeEventListener(name,committed);
        }
        break;
      }
      const canSearch=attr(box(),'aria-busy')!=='true'||performance.now()>=searchAt+250;
      if(!typed&&canSearch&&performance.now()>=searchAt&&e.matches('input')&&!e.readOnly){
        if(!sameQuestion(f))return false;
        // Never search a menu of incompatible date options or type a
        // month into a short filter. A visible year can still be selected.
        if(f.academic?.key==='endDate'&&(
          openOptions(box(),f).length||e.maxLength>=0&&e.maxLength<f.value.length))break;
        listed=!!box()?.querySelector('[role=option]')&&!box().hasAttribute('aria-busy');
        watch.reset();changedAt=performance.now();
        typed=true;setNative(e,'value',f.value);
        e.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,inputType:'insertText',data:f.value}));
        continue;
      }
      if(typed&&watch.empty(listed))break;
      const now=performance.now();
      await watch.next(Math.min(now<searchAt?searchAt-now:150,end-now));
    }
  } finally {
    // A reorder between mousedown and click can leave the menu open and the
    // search query in the input. Only remove our own still-uncommitted query.
    if(picked&&typed&&f.filterOnly&&attr(e,'aria-expanded')==='true'&&!selectedText(e))picked=false;
    if(typed&&!picked&&connected(f)&&e.value===f.value&&location.href===token.url&&sameQuestion(f)){
      setNative(e,'value','');e.dispatchEvent(new Event('input',{bubbles:true}));
    }
    if(!picked&&e.isConnected&&!changed.has(e)&&attr(e,'aria-expanded')==='true'){
      e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
      if(attr(e,'aria-expanded')==='true')await watch.next(50);
    }
    if(e===root.activeElement&&!changed.has(e))e.blur();
  }
  return picked;
}
function allowed(f){
  if(f.policy!=='fact'||!f.value||f.before!==''||!connected(f))return false;
  if(FWWorkday.handles(f))return true;
  if(f.kind==='checkbox')return (f.key==='current'||!!f.ask)&&f.value==='true';
  if(f.kind==='select'||f.kind==='radio'||f.kind==='radiogroup'||f.kind==='toggle')return !!f.match&&!f.e.multiple;
  if(!['text','email','tel','url','number','date','month','textarea','combo'].includes(f.kind))return false;
  // The semantic key stays unchanged so the preview signature is still verifiable.
  if((f.learned||f.explicitLink)&&f.learnable?.includes(f.link)){
    return ['text','url','email','tel'].includes(f.kind)&&(f.e.maxLength<0||f.e.maxLength>=f.value.length);
  }
  if(f.kind==='email'&&f.key!=='email'&&f.key!=='schoolEmail'||f.kind==='tel'&&f.key!=='phone'&&f.key!=='phoneCode')return false;
  if(f.kind==='url'&&!['website','linkedin','github','portfolio'].includes(f.key))return false;
  if(f.kind==='number'&&!/^[-+]?(?:\d*\.)?\d+$/.test(f.value))return false;
  if(f.kind==='combo'&&f.e.isContentEditable)return false;
  if(f.kind==='combo'&&f.e.maxLength===4&&f.academic?.key==='endDate'&&f.academic.part==='date'&&!f.academic.both)return true;
  return f.e.maxLength==null||f.e.maxLength<0||f.e.maxLength>=f.value.length;
}
function uniqueSelection(f,options){
  let selected;
  for(const {e} of options){
    const on=f.kind==='select'?e.selected:f.kind==='radio'?e.checked:
      attr(e,f.kind==='toggle'?'aria-pressed':'aria-checked')==='true';
    if(on){
      if(selected)return null;
      selected=e;
    }
  }
  return selected;
}
function validPeers(f,options){
  return options.every(({e})=>e.isConnected&&!e.matches(':disabled,[aria-disabled=true]')&&
    attr(e,'aria-invalid')!=='true'&&e.validity?.valid!==false);
}
function testValue(f){
  if(FWWorkday.handles(f))return FWWorkday.verified(f);
  if(FWEdu.handles(f))return FWEdu.verified(f);
  if(FWGeo.handles(f))return FWGeo.verified(f);
  const after=read(f);
  if(f.kind==='combo'){
    if(!f.chosen||attr(f.e,'aria-expanded')==='true'||f.filterOnly&&after===f.value&&!selectedText(f.e))return false;
    if(f.flag&&after===f.dial){
      const got=f.e.closest('.select__control')?.querySelector('.select__single-value .iti__flag');
      return !!got?.classList.contains(f.flag);
    }
    if(['location','city'].includes(f.key))
      return !!f.geo&&FWGeo.exact(after,f.geo)&&norm(after)===norm(f.chosen);
    return matches(after,f.value,f.key)||norm(after)===norm(f.chosen);
  }
  if(f.kind==='file')return after===f.value;
  if(f.match){
    // Radios routinely share a default value of "on". Check the selected
    // control itself, including after a framework has reconciled the group.
    const options=list(f);
    return uniqueSelection(f,options)===f.match.e&&options.some(o=>o.e===f.match.e&&
      o.label===f.match.label&&o.value===f.match.value)&&(!f.decision||validPeers(f,options));
  }
  if(f.key==='phone'){
    const digits=x=>String(x).replace(/\D/g,'');
    const a=digits(after),b=digits(f.value);
    if(f.phoneFormat)return !!a&&a===b;
    return !!a&&(a===b||a===digits(f.originalPhone)||digits(f.code)+a===digits(f.originalPhone)&&!!f.code);
  }
  return after===f.value;
}
// The site shows the chosen file by name once it has it, often after removing the input.
function attached(f){
  const name=clean(f.value);
  if(!name||f.e.isConnected&&f.e.files?.[0]?.name!==name)return false;
  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  for(let n;n=walk.nextNode();)if(clean(n.data).includes(name)&&visible(n.parentElement))return true;
  return false;
}
// Wake when the page changes instead of waiting out the whole interval.
function changedOr(node,ms){
  return new Promise(done=>{
    let soon;
    const observer=new MutationObserver(()=>{soon||=setTimeout(finish,30)});
    const timer=setTimeout(finish,ms);
    function finish(){clearTimeout(timer);clearTimeout(soon);observer.disconnect();done()}
    observer.observe(node,{subtree:true,childList:true,characterData:true,attributes:true});
  });
}
// Give the site time to take the file. Uploads finish after the chooser changes, usually within a few seconds.
async function uploaded(f,token){
  const row=f.e.closest('[role=group],.ashby-application-form-field-entry,li.application-question,.file-upload,.field,fieldset')||f.e.parentElement;
  const began=performance.now(),spent=()=>performance.now()-began;
  const working=()=>!f.e.isConnected||!!row?.isConnected&&!!row.querySelector('[role=progressbar],progress,[aria-busy=true]');
  while(!token.cancelled&&location.href===token.url&&!attached(f)&&spent()<(working()?12000:1500))await changedOr(document.body,150);
  if(attached(f))return {status:'filled',reason:'Attached. The page shows this file.'};
  if(!f.e.isConnected||working())return {status:'review',reason:`Still uploading. Check the ${f.key==='resume'?'résumé':'file'} on the page.`};
  if(f.e.files?.[0]?.name!==f.value)return {status:'review',reason:'The site did not keep this file. Attach it on the page.'};
  if(attr(f.e,'aria-invalid')==='true'||/\b(?:failed|too large|not supported|unsupported|try again|error)\b/i.test(row?.innerText||''))
    return {status:'review',reason:'The site reported a problem with this file.'};
  return {status:'filled',reason:'Attached to the form. The site shows no file name.'};
}
function validate(f){
  if(f.kind==='file'&&attached(f))return '';
  if(!f.e.isConnected)return 'Control replaced. Scan again';
  if(changed.has(f.e)&&f.kind!=='file')return 'Manually edited. Check the page';
  if(f.kind==='radio'&&!connected(f))return 'Question changed. Check your answer on the page';
  if(!sameGraduation(f))return 'Graduation format changed. Check the date on the page';
  if(f.decision&&(!quickChoice(f)||!sameQuestion(f)||signature(f)!==f.signature))
    return 'Question changed. Check your answer on the page';
  if(f.draftContext&&(!sameQuestion(f)||draftContext(f,true)!==f.draftContext))
    return 'Prompt changed. Check your answer on the page';
  if(!testValue(f))return f.filterOnly?'Selection unconfirmed. Check the site menu':'Value did not persist';
  if(attr(f.e,'aria-invalid')==='true'||f.e.validity?.valid===false)return 'Form validation failed';
  if(f.key==='location'&&f.e.form?.querySelector('input[name=selectedLocation]')?.value==='')return 'Text visible. Choose a location in the site menu';
  if(f.kind==='file')return 'File selected. Confirm upload on the page';
  return '';
}
function pdfBytes(file){
  const limit=5*1024*1024;
  if(typeof file?.data!=='string'||file.data.length>4*Math.ceil(limit/3)||
      typeof file.name!=='string'||!file.name.toLowerCase().endsWith('.pdf'))return null;
  let bytes;
  if(Uint8Array.fromBase64)bytes=Uint8Array.fromBase64(file.data,{lastChunkHandling:'strict'});
  else {
    // Chrome 116 supports atob. Avoid an intermediate array of boxed numbers.
    const raw=atob(file.data);
    bytes=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
  }
  return bytes.length<=limit&&new TextDecoder().decode(bytes.subarray(0,5))==='%PDF-'?bytes:null;
}
async function write(f,token){
  const {kind,e,match,value}=f;
  if(!connected(f)||token.cancelled||read(f)!==f.before||location.href!==token.url||signature(f)!==f.signature||!sameGraduation(f))return false;
  if(FWWorkday.handles(f))return await FWWorkday.write(f,token,()=>connected(f));
  if(FWEdu.handles(f))return await FWEdu.pick(f,token,()=>connected(f));
  if(FWGeo.handles(f))return await FWGeo.pick(f,token,()=>connected(f));
  if(kind==='combo')return await combo(f,token);
  // Bind native Undo to the question before focus or input handlers run.
  f.undoUrl=token.url;f.undoView=viewKey(f);f.undoId=e.id;
  if(kind==='select'&&f.oldIndex>=0)f.undoOption=e.options[f.oldIndex];
  if(kind==='radio'||kind==='radiogroup'||kind==='toggle'||kind==='checkbox'){
    const target=match?.e||e;
    if(!safeChoice(target)||target.disabled||!target.isConnected)return false;
    token.own=target;
    try{target.click()}finally{token.own=null}
  }else if(kind==='file'){
    if(!pdfCompatible(e)||!fileVisible(e)||existingUpload(e))return false;
    const current=describe(e);
    if(current.policy!=='file'||current.key!==f.key||!['resume','coverLetter'].includes(current.key)||
       signature(current)!==f.signature)return false;
    const file=token.file,bin=pdfBytes(file);
    if(!bin)return false;
    const dt=new DataTransfer();
    dt.items.add(new File([bin],file.name,{type:'application/pdf'}));
    setNative(e,'files',dt.files);emit(e);
  }else{
    e.focus({preventScroll:true});
    // Focus handlers can change the owner, format or purpose of a blank control.
    if(!connected(f)||read(f)!==f.before||token.cancelled||document.hidden||
       e.getRootNode().activeElement!==e||e.maxLength>=0&&e.maxLength<value.length||
       !sameGraduation(f)||!sameNativeQuestion(f,true))return false;
    if(f.draftContext&&draftContext(f)!==f.draftContext)return false;
    if((f.learned||f.explicitLink)&&!FWLearn.contextOK(f))return false;
    if(f.academic?.key==='gpa'&&!FWAcademic.validNativeValue(f,value))return false;
    if(f.reviewFeatures&&JSON.stringify(FWIntelligence.features(f))!==JSON.stringify(f.reviewFeatures))return false;
    if(kind==='select'){
      if(signature(f)!==f.signature||e.options[match.e.index]!==match.e)return false;
      if(f.decision&&!quickChoice(f))return false;
      setNative(e,'selectedIndex',match.e.index);
    }
    else setNative(e,'value',value);
    emit(e);
    if(e.isConnected)e.blur();
  }
  return true;
}
function quickChoice(f){
  if(!FWPolicy.reviewChoice(f)||!connected(f)||f.e.multiple||
     f.e.closest('a,nav,header,footer,[role=search]')||f.e.form?.querySelector('input[type=password]')||
     attr(f.e,'aria-describedby')||attr(f.e,'aria-description')||attr(f.e,'aria-invalid')==='true')return false;
  if(f.kind==='select'&&Array.from(f.e.options).some(o=>o.value&&o.matches(':disabled')))return false;
  if(f.kind==='toggle'&&f.e.parentElement.querySelectorAll('button[data-option]').length!==2)return false;
  if(f.kind==='radio'&&(!f.e.name||f.e.getRootNode().querySelectorAll('input[type=radio][name="'+CSS.escape(f.e.name)+'"]').length!==2))return false;
  return f.options.every(x=>x.e.isConnected&&!x.e.matches(':disabled,[aria-disabled=true]')&&
    attr(x.e,'aria-invalid')!=='true'&&safeChoice(x.e));
}
function info(f,status,reason){
  const item={id:f.id,label:f.prompt||f.label,key:f.key,status,kind:f.kind,required:f.required,
    value:f.value||'',source:f.source,policy:f.policy,reason:reason||'',scope:scope()};
  if(f.policy==='unknown'||f.policy==='suggest'||f.learned){
    Object.assign(item,{learnable:f.learnable,link:f.link,votes:f.votes,section:f.section,learned:f.learned,explicitLink:f.explicitLink,features:f.features});
    item.options=f.options.map(x=>x.label).slice(0,150);item.memoryId=f.memoryId;
  }
  if(f.record)item.record=f.row;
  if(f.ask)Object.assign(item,{concept:f.ask,check:!!f.check,said:f.said||f.match?.label||f.chosen||f.value});
  if(status==='review'&&!f.before&&quickChoice(f))item.quickChoice=true;
  // After a single answer the panel rescans the page. A matching DOM ID
  // alone does not prove a prior answer survived dependent field updates.
  if(status==='filled'){
    item.proof=++writeNumber;
    verifiedWrites.set(f.e,{id:item.proof,signature:f.signature,after:read(f),option:f.match?.e,
      decision:f.decision,draft:f.draftContext,view:viewKey(f),url:location.href});
  }else if(status==='preserved'){
    const prior=verifiedWrites.get(f.e);
    if(prior){
      const selected=!prior.option||prior.option.isConnected&&uniqueSelection(f,f.options)===prior.option&&
        (!prior.decision||quickChoice(f)&&validPeers(f,f.options));
      if(selected&&connected(f)&&prior.signature===f.signature&&prior.after===f.before&&
        prior.url===location.href&&prior.view===viewKey(f)&&(!prior.draft||draftContext(f,true)===prior.draft)&&
        attr(f.e,'aria-invalid')!=='true'&&f.e.validity?.valid!==false)item.proof=prior.id;
      else verifiedWrites.delete(f.e);
    }
  }else verifiedWrites.delete(f.e);
  return item;
}
function disposition(f){
  if(f.before!==''||changed.has(f.e)||f.peers?.some(p=>changed.has(p)))return info({...f,value:''},'preserved','Existing answer or manual edit');
  if(f.policy==='covered')return info(f,'covered',f.reason);
  if(f.policy==='essay')return info(f,'essay','Draft separately. Writing is optional');
  if(f.policy==='suggest')return info(f,'suggested',f.reason);
  if(f.policy==='file')return info(f,'file','Choose a PDF to attach');
  if(f.policy==='manual')return info(f,'review',f.reason);
  if(allowed(f))return info(f,'ready',f.learned?'Learned from '+f.votes+' confirmations · '+f.link:(f.basis||'Local profile'));
  return info(f,'review',f.reason||(!f.key?'No reliable match':f.value?'Check this input and its options':'Missing profile value'));
}
function remember(f,batch){
  const entry={f,after:read(f),index:f.kind==='select'?f.e.selectedIndex:null};
  // A synchronous handler can restore the site's saved answer before write returns.
  if(entry.after!==f.before&&!FWWorkday.handles(f)&&!FWGeo.handles(f)&&
     !['combo','file','radiogroup','toggle'].includes(f.kind)&&testValue(f))batch.push(entry);
}
function sameNativeQuestion(f,checking=false){
  const e=f.e;
  if(location.href!==f.undoUrl||e.id!==f.undoId||e.readOnly||attr(e,'aria-readonly')==='true'||
     f.kind==='select'&&e.multiple)return false;
  const live=describe(e,f.peers,checking);
  return viewKey(live)===f.undoView&&live.key===f.key&&live.policy===(f.learned?'unknown':f.policy)&&
    sameFormat(live,f)&&live.academicContext===f.academicContext;
}
function sameUndoTarget(f){
  if(!sameNativeQuestion(f))return false;
  if(f.draftContext&&draftContext(f,true)!==f.draftContext)return false;
  // The signature omits blank and disabled options. A stale index can select a different answer.
  if(f.kind==='select'&&f.oldIndex>=0&&(f.e.options[f.oldIndex]!==f.undoOption||
     f.undoOption?.value!==f.before))return false;
  return !f.match||f.match.e.isConnected&&uniqueSelection(f,list(f))===f.match.e;
}
function undo(){
  let reverted=0;const fields=[];
  for(const {f,after,index} of (tx.pop()||[]).reverse()){
    if(!connected(f)||!sameUndoTarget(f)||read(f)!==after||signature(f)!==f.signature||f.kind==='select'&&f.e.selectedIndex!==index||
       f.kind==='radio'&&!f.match.e.checked){fields.push(info({...f,value:''},'preserved','Changed since fill'));continue}
    if(f.kind==='radio'){setNative(f.match.e,'checked',false);emit(f.match.e)}
    else if(f.kind==='checkbox'){setNative(f.e,'checked',false);emit(f.e)}
    else {
      if(f.kind==='select')setNative(f.e,'selectedIndex',f.oldIndex);
      else setNative(f.e,'value',f.before);
      emit(f.e);
    }
    const done=read(f)===f.before;if(done)reverted++;
    fields.push(info({...f,value:''},done?'undone':'review',done?'Reverted':'Check the page'));
  }
  return {fields,reverted,undos:tx.length};
}
// Portal menus can isolate the accessibility tree. Resolve plain facts before opening
// these pickers. Country and state are earlier because they invalidate dependents.
const rank=f=>(f.kind==='combo'||FWGeo.handles(f))&&['location','city'].includes(f.key)?20:({country:1,phoneCode:1,state:2,school:2,company:2,current:3,degree:4,major:5}[f.key]||10);
// A worker ticket identifies one reversible action across participating documents.
function undoReceipt(result,o){
  const head=tx.at(-1);
  if(head?.ticket){
    result.undoTicket=head.ticket;
    result.undoStale=head.url!==location.href||head.tabURL!==o.targetURL;
  }
  return result;
}
async function run(p,o={}){
  if(!o.mode||o.mode==='scan')return undoReceipt(await drive(p,o),o);
  if(!['fill','apply','attach','decide','focus','undo'].includes(o.mode))return drive(p,o);
  const previous=document.activeElement;
  if(o.mode==='fill'&&performance.now()-lastEditingAt<450&&previous?.closest?.(editable))
    return {fields:[],cancelled:true,interrupted:true};
  let blocked=false,interrupted=false;
  function pauseForPerson(event){
    if(!event.isTrusted||event.type==='keydown'&&!userKey(event))return;
    if(event.type==='visibilitychange'&&!document.hidden)return;
    const first=!interrupted;
    interrupted=true;
    if(active){active.cancelled=true;active.wake?.()}
    // A trusted pointer event chooses a new target. A continuing keystroke
    // belongs with the editor that had focus before our programmatic visit.
    if(first&&event.type==='keydown'&&previous?.isConnected&&previous.matches(editable)&&
       document.activeElement!==previous&&visible(previous))previous.focus({preventScroll:true});
  }
  const prevent=event=>{
    event.preventDefault();
    event.stopImmediatePropagation();
    blocked=true;
    if(active){active.cancelled=true;active.wake?.()}
  };
  // A page may request a form submission in response to a programmatic input.
  // Only intercept submit events during this operation, never after manual handoff.
  window.addEventListener('submit',prevent,true);
  const pauses=['pointerdown','keydown','compositionstart','paste','visibilitychange'];
  for(const name of pauses)window.addEventListener(name,pauseForPerson,true);
  try{
    const result=await drive(p,o);
    if(blocked){result.blockedSubmission=true;result.cancelled=true}
    if(interrupted){result.interrupted=true;result.cancelled=true}
    return o.mode==='focus'?result:undoReceipt(result,o);
  }finally{
    window.removeEventListener('submit',prevent,true);
    for(const name of pauses)window.removeEventListener(name,pauseForPerson,true);
  }
}
// Count the settling interval from the last write. A final inventory is
// required even if the site updated values by property assignment alone.
async function settle(token,until){
  if(token.cancelled||!until)return;
  let changedAt=0;
  const observer=new MutationObserver(()=>{changedAt=performance.now()});
  observer.observe(document.documentElement,{subtree:true,childList:true,attributes:true,
    attributeFilter:['aria-invalid','disabled','required','aria-hidden','value','hidden','readonly']});
  try{
    // A busy renderer can consume the wall-clock budget before a queued
    // validation runs. Always give pending page tasks a turn.
    await pause(Math.max(0,Math.ceil(until-performance.now())));
    const remaining=changedAt+35-performance.now();
    if(remaining>0&&!token.cancelled)await pause(Math.ceil(remaining));
  }finally{observer.disconnect()}
}
// These checks are only for navigation. They cannot confer permission to write.
function guideState(f){
  const {e,kind}=f;
  const valid=node=>node.validity?.valid!==false&&attr(node,'aria-invalid')!=='true';
  if(attr(e,'role')==='radiogroup'&&!f.peers){
    const choices=all(e,'[role=radio]').filter(x=>x.closest('[role=radiogroup]')===e&&visible(x)
      &&!x.matches(':disabled,[aria-disabled=true]'));
    const selected=choices.filter(x=>attr(x,'aria-checked')==='true');
    return {answered:valid(e)&&selected.length===1&&valid(selected[0]),
      target:choices.find(x=>x.tabIndex===0)||choices[0]||e};
  }
  const value=clean(read(f));
  let answered=!!value&&(f.peers||[e]).every(valid);
  if(answered&&f.peers)answered=!!uniqueSelection(f,list(f));
  if(answered&&kind==='combo'&&e.matches('input,textarea')&&!FWWorkday.handles(f)){
    // An uncommitted search filter can be nonempty and natively valid.
    // A previous write is evidence only until the user edits it.
    const proof=verifiedWrites.get(e);
    answered=attr(e,'aria-expanded')!=='true'&&!!(selectedText(e)||
      !changed.has(e)&&proof&&proof.after===read(f)&&proof.signature===signature(f));
  }
  if(answered&&e.form?.querySelector('input[name=selectedLocation]')?.value===''&&
     (f.key==='location'||FWGeo.handles(f)))answered=false;
  return {answered,target:kind==='file'?fileOwner(e)?.trigger||e:e};
}
// Inspect once per contiguous document run. A student can have cleared a
// previously preserved answer between the last scan and this interaction.
async function focusPreview(o,token){
  const ids=o.ids??[o.id],fields=[];
  const changedMessage='The question changed. Scan the page again.';
  if(!Array.isArray(ids)||!ids.length||ids[0]!==o.id||ids.length>signatures.size||
     new Set(ids).size!==ids.length||ids.length>1&&!o.skipAnswered)throw Error(changedMessage);
  if(document.hidden)return {fields:[],cancelled:true};
  const live=new Map(tree().map(f=>[f.id,f]));
  for(const key of ids){
    if(token.cancelled)return {fields:[],cancelled:true};
    const f=live.get(key),prior=signatures.get(key);
    if(!f||!f.e.isConnected||prior?.url!==location.href||token.url!==location.href||
       prior.view!==viewKey(f))throw Error(changedMessage);
    const {answered,target}=guideState(f);
    if(o.skipAnswered&&answered){
      fields.push({id:key,status:'answered'});
      continue;
    }
    target.scrollIntoView({behavior:'instant',block:'center'});
    if(token.cancelled||document.hidden)return {fields:[],cancelled:true};
    target.focus({preventScroll:true});
    // Keep the operation guard through the next task so that a page callback
    // can redirect or replace the target before a success is reported.
    await pause(0);
    if(token.cancelled||document.hidden)return {fields:[],cancelled:true};
    if(!target.isConnected||!f.e.isConnected||token.url!==location.href||
       viewKey(describe(f.e,f.peers))!==prior.view)throw Error(changedMessage);
    if(target.getRootNode().activeElement!==target)throw Error('Focus moved. Check the active field.');
    fields.push({id:key,status:'focused'});
    break;
  }
  return {fields};
}
async function drive(p,o={}){
  const mode=o.mode||'scan';
  if(o.place)hiddenPlace={url:location.href,place:clean(o.place).slice(0,200)};
  if(p&&mode!=='cancel'&&mode!=='undo')student=p;
  if(mode==='cancel'){
    // A delayed Stop for a completed operation must not stop a later fill.
    if(active&&(!o.operation||o.operation===active.operation)){active.cancelled=true;active.wake?.()}
    return {fields:[],cancelled:true};
  }
  if(active)throw Error('The current form is already being processed.');
  if(mode==='undo'){
    const head=tx.at(-1);
    if((o.undoTicket||head?.ticket)&&(!head||head.ticket!==o.undoTicket||
       head.url!==location.href||head.tabURL!==o.targetURL))throw Error('Last change no longer available. Scan again.');
    return undo();
  }
  const token=active={url:location.href,operation:o.operation,cancelled:false,file:o.file,started:performance.now(),
    menu:(e,box)=>menuWatch(token,e,box),sameQuestion};
  const timing={discoveryMs:0,writeMs:0,geoMs:0,readbackMs:0,passes:0};
  const batch=[],out=new Map(),attempted=new Set(),written=new Map();
  try{
    if(mode==='focus')return await focusPreview(o,token);
    const bound=signatures.get(o.id);
    const first=snapshot(p,o.memory,o.localSuggestions);timing.discoveryMs=Math.round(performance.now()-token.started);
    const excluded=new Set();
    const approved=mode==='fill'&&o.preview?new Set(o.preview):null;
    function checkPreview(fields){
      if(!approved)return;
      for(const f of fields){
        // A question marked not needed is never written, so it can't go stale.
        if(attempted.has(f.id)||f.policy==='covered')continue;
        const prior=signatures.get(f.id);
        // An answer can reveal another question. The student's usual answers already cover it.
        if(f.ask&&!prior&&!approved.has(f.id))continue;
        if(!approved.has(f.id)||prior?.url!==token.url||prior.signature!==f.signature||prior.before!==f.before){
          excluded.add(f.id);
          f.policy='manual';f.reason='New or changed question. Scan again.';
        }
      }
    }
    checkPreview(first);
    if(['apply','attach','decide'].includes(mode)){
      if(document.hidden||token.cancelled)return {fields:[],cancelled:true};
      const f=first.find(f=>f.id===o.id);
      if(!f||!bound||bound.url!==token.url||bound.view!==viewKey(f))throw Error('The question changed. Scan the page again.');
      if(bound.signature!==f.signature||bound.before!==f.before)throw Error('The question changed. Scan the page again.');
      if(f.before||!connected(f))throw Error('This question already has an answer or was edited.');
      if(mode==='attach'){
        if(f.policy!=='file'||!o.file?.name)throw Error('Select a résumé first.');
        f.value=o.file.name;
      }else if(mode==='decide'){
        if(!bound.quick||!quickChoice(f)||!['Yes','No'].includes(o.value)||!sameQuestion(f))
          throw Error('Check the choices on the page and scan again.');
        f.match=choose(f.options,o.value,'');
        if(!f.match)throw Error('Check the options on the page.');
        f.value=f.match.label;f.source='confirmed';f.decision=true;
      }else{
        if(!['suggest','unknown'].includes(f.policy))throw Error('Please answer this item on the page.');
        if(o.draftToken!==bound.draftToken||bound.draftToken&&draftContext(f)!==bound.draftContext)
          throw Error('The question context changed. Scan again.');
        f.draftContext=bound.draftContext;
        if(o.reviewFeatures){
          if(!f.features||JSON.stringify(f.features)!==JSON.stringify(o.reviewFeatures))throw Error('The question context changed. Scan again.');
          f.reviewFeatures=o.reviewFeatures;
        }
        f.value=clean(o.value);if(!f.value||f.value.length>500)throw Error('Check your answer.');
        f.match=choose(f.options,f.value,f.key);
        if(o.link&&f.learnable?.includes(o.link)&&p[o.link]===f.value){
          f.link=o.link;f.explicitLink=true;
        }
        if(!allowed({...f,policy:'fact'})||f.kind==='combo')throw Error('No unique match. Please use the page.');
        f.source='confirmed';
      }
      f.oldIndex=f.e.selectedIndex;
      const attemptedWrite=await write(f,token);
      if(attemptedWrite)remember(f,batch);
      await pause(270);
      if(token.cancelled||document.hidden||location.href!==token.url){
        verifiedWrites.delete(f.e);
        return {fields:[],cancelled:true,undos:tx.length+Number(batch.length>0)};
      }
      if(mode==='attach'&&attemptedWrite){
        const end=await uploaded(f,token);
        if(!token.cancelled&&location.href===token.url)return {fields:[info(f,end.status,end.reason)],undos:tx.length+Number(batch.length>0)};
        return {fields:[],cancelled:true,undos:tx.length+Number(batch.length>0)};
      }
      const problem=attemptedWrite?validate(f):'Write blocked';
      return {fields:[info(f,problem?'review':'filled',problem||'Confirmed by you')],undos:tx.length+Number(batch.length>0)};
    }
    const blocked=all(document,'iframe').filter(e=>visible(e)&&e.src&&/ashbyhq|greenhouse|lever\.co|workday|icims|smartrecruiters|jobs|apply|career/.test(e.src)).flatMap(e=>{try{return new URL(e.src).origin!==location.origin?[new URL(e.src).origin]:[]}catch{return []}});
    let fields=first,passes=0,settleBy=0;
    async function refresh(final){
      const check=performance.now();
      if(final){await settle(token,settleBy);settleBy=0}
      fields=snapshot(p,o.memory,o.localSuggestions);
      checkPreview(fields);
      timing.readbackMs+=Math.round(performance.now()-check);
    }
    const stop=()=>token.cancelled||location.href!==token.url||performance.now()-token.started>24000;
    while(mode==='fill'&&passes++<4&&!stop()){
      const queue=fields.filter(f=>allowed(f)&&!attempted.has(f.id)&&!excluded.has(f.id)).sort((a,b)=>rank(a)-rank(b));
      if(!queue.length)break;
      let changes=0;timing.passes++;
      for(const f of queue){
        if(stop())break;
        if(!connected(f)||read(f)!=='')continue;
        const fresh=describe(f.e,f.peers);
        if(fresh.key!==f.key||fresh.semantic!==f.semantic||fresh.section!==f.section||
           fresh.academicContext!==f.academicContext)continue;
        if(f.derivation&&(fresh.group!==f.group||fresh.kind!==f.kind||FWStudent.answer(fresh,p)?.value!==f.value))continue;
        if(f.learned){
          if(fresh.policy!=='unknown'||fresh.group!==f.group||fresh.kind!==f.kind||fresh.label!==f.label)continue;
          const current=FWLearn.plan({...fresh,scope:scope(),memoryId:f.memoryId},p,o.memory||[]);
          if(!current.verified||current.link!==f.link||current.suggestion!==f.value)continue;
        }else if(fresh.policy!==f.policy)continue;
        if(f.e===document.activeElement&&changed.has(f.e))continue;
        if(f.kind==='select'&&signature(f)!==f.signature)continue;
        attempted.add(f.id);
        f.oldIndex=f.e.selectedIndex; f.originalPhone=p.phone; f.code=p.phoneCode;
        const progress=()=>{
          if(!globalThis.fieldworkProgress)return;
          try{
            const total=attempted.size+queue.filter(q=>!attempted.has(q.id)).length;
            globalThis.fieldworkProgress?.({done:attempted.size,total,label:f.label});
          }catch{}
        };
        const duplicate=[...written.values()].find(w=>!w.e.isConnected&&w.signature===f.signature&&w.row===f.row);
        if(duplicate){out.set(f.id,info(f,'review','Replaced control. Check the new value'));progress();continue}
        try{
          const startWrite=performance.now();
          const done=await write(f,token);
          timing[rank(f)===20?'geoMs':'writeMs']+=Math.round(performance.now()-startWrite);
          if(!done){out.set(f.id,info(f,'review',f.kind==='combo'?'Menu needs a unique selection on the page':'Page changed during fill'));progress();continue}
          remember(f,batch);written.set(f.id,f);changes++;
          const interactive=['combo','select','radio','radiogroup','toggle','checkbox'].includes(f.kind)||FWGeo.handles(f);
          settleBy=Math.max(settleBy,performance.now()+(interactive?185:125));
          // Country, current-role and native choices can invalidate downstream
          // fields. Plain company, school and degree inputs can share the final wait.
          if((['country','current'].includes(f.key)||f.kind==='select')&&f!==queue.at(-1))await pause(44);
          else if(changes%4===0||interactive)await pause(0);
        }catch(e){out.set(f.id,info(f,'review','Control unavailable'))}
        progress();
      }
      // Redirect pending work to newly mounted controls without adding
      // another full delay. The readback deadline still covers the whole batch.
      await refresh(!changes||!queue.some(f=>!f.e.isConnected));
      if(!changes)break;
    }
    if(settleBy)await refresh(true);
    // Report disappeared and modal-obscured fields too. Never infer completion from absence.
    const stillHere=new Set(fields.map(f=>f.id));
    for(const f of first)if(!stillHere.has(f.id)&&!out.has(f.id)&&!written.has(f.id))
      out.set(f.id,info({...f,value:''},'review','No longer visible. Close any open menu and rescan.'));
    const previous=new Map(signatures);
    signatures.clear();
    for(const f of fields){
      if(!out.has(f.id))out.set(f.id,disposition(f));
      const item=out.get(f.id),binding={signature:f.signature,before:f.before,url:token.url,view:viewKey(f),quick:!!item.quickChoice};
      bindDraft(f,item,previous.get(f.id),binding);
      signatures.set(f.id,binding);
    }
    for(const f of written.values()){
      const problem=validate(f);
      out.set(f.id,info(f,problem?'review':'filled',problem||f.basis||'Read back after fill'));
    }
    return {timing,fields:[...out.values()],undos:tx.length+Number(batch.length>0),blocked:[...new Set(blocked)],cancelled:stop()};
  } finally {
    if(batch.length){
      Object.assign(batch,{ticket:o.undoTicket,url:token.url,tabURL:o.targetURL});
      tx.push(batch);if(tx.length>12)tx.shift();
    }
    active=null;
  }
}
globalThis.fieldwork={run};
})();
