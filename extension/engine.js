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
let uid=1, active=null;
function id(e){if(!ids.has(e))ids.set(e,String(uid++));return ids.get(e)}
function watch(root){
  if(rootsSeen.has(root))return;rootsSeen.add(root);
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
function labelText(e){
  if(!e)return '';
  const parts=[];let size=0;
  function collect(n){
    if(size>480)return;
    if(n.nodeType===3){parts.push(n.data);size+=n.length;return}
    if(n.nodeType!==1||n.matches('input,textarea,select,button,script,style,svg,[role=option],[role=combobox],[aria-hidden=true],.error,[role=alert]'))return;
    for(const c of n.childNodes)collect(c);
  }
  collect(e);
  return clean(parts.join(' ')).slice(0,330);
}
function nearby(e,group=false){
  for(let p=e.parentElement,i=0;p&&i<4&&p!==document.body;p=p.parentElement,i++){
    if(!group&&p.querySelectorAll(selector).length>1)break;
    if(p.matches('form,main,body'))break;
    const label=p.querySelector(':scope > :is(legend,label,.application-label,[class*="question-title"],[class*="field-label"],[class*="fieldLabel"],[class*="QuestionLabel"],[data-automation-id="formLabel"],h3,h4,h5,p)');
    const t=labelText(label);
    if(t&&t.length<270&&!/^(yes|no|select)$/i.test(t))return t;
    if(!group){
      const raw=labelText(p);
      if(raw&&raw.length<180&&!/^(select|choose|optional|required|type here|search)[.\s…*]*$/i.test(raw))return raw;
    }
  }
  return '';
}
function section(e){
  for(let p=e.parentElement,i=0;p&&i<7&&p!==document.body;p=p.parentElement,i++){
    const t=text(p.querySelector(':scope > :is(legend,h2,h3,h4,h5,[role=heading],.section-title)'));
    if(t&&t.length<95&&/experience|employment|work history|work record|education|reference|emergency|academic|demographic|previous job|supervisor|employment history|contact details|personal information|work entry|job \d|employer \d|school \d/.test(norm(t)))return t;
    const mark=norm([p.className,p.id,attr(p,'data-automation-id')].join(' '));
    if(/\b(education|experience|employment|work history|reference|emergency)\b/.test(mark)&&p!==e.form)return mark;
    if(p===e.form)break;
  }
  return '';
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
  const existing=!!all(container,'[data-testid*=remove],[data-testid*=delete],button[aria-label*=remove i],button[aria-label*=delete i]').some(visible)||
    !!all(container,'textarea').some(x=>visible(x)&&x.value.trim());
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
function describe(e,peers){
  const input=tag(e)==='input';
  const kind=peers?(tag(e)==='button'?'toggle':'radio'):tag(e)==='select'?'select':attr(e,'role')==='combobox'||attr(e,'aria-autocomplete')==='list'?'combo':input?e.type:e.isContentEditable?'rich':tag(e);
  const box=e.closest('fieldset,[role=group],[role=radiogroup]');
  const legend=box&&(refs(box)||attr(box,'aria-label')||text(box.querySelector(':scope > legend')))||'';
  let label=clean(refs(e)||attr(e,'aria-label')||Array.from(e.labels||[]).map(labelText).join(' '));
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
  if(kind==='toggle'){
    const outer=e.parentElement?.parentElement;
    label=legend||text(outer?.querySelector('label,.ashby-application-form-question-title,legend'))||labelText(outer)||label;
  }
  if(!label)label=nearby(e);
  if(/^(type here|start typing|search|select|choose|enter|your answer|type your response|hello example com)/i.test(norm(label)))label='';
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
  let sec=section(e);
  ({label,section:sec,group}=FWWorkday.describe(e,{label,section:sec,group}));
  if(ghRow(e))sec='Education';
  const entry=e.closest('.ashby-application-form-field-entry');
  if(entry){
    const prompt=entry.querySelector('.ashby-application-form-question-title,label');
    const heading=prompt?labelText(prompt):'';
    if(/\b(phd|ph d|doctoral|doctorate|postdoctoral|dissertation)\b/.test(norm(heading)))sec='Doctoral program';
  }
  const prompt={label,hint,group,kind,section:sec,autocomplete:attr(e,'autocomplete').split(' ').at(-1)};
  const base=classify(prompt);
  let q=FWAcademic.classify(prompt,base)||base;
  if(kind==='file'&&(!pdfCompatible(e)||upload?.existing))q={key:'',policy:'manual',reason:upload?.existing?'Document already present':'Choose this document on the site'};
  if(e.form?.querySelector('input[type=password]')||e.closest('[role=search],nav,header,footer')||/^(sign in|log in|create account|subscribe|job alerts)/i.test(clean(attr(e.form,'aria-label'))))q={key:'',policy:'manual',reason:'Outside application scope'};
  const semantic=norm(label||e.name||e.id||'');
  const required=!!(upload?.required||e.required||attr(e,'aria-required')==='true'||peers?.some(p=>p.required)||/[*✱]|\brequired\b/i.test(label));
  const title=clean(label.replace(/[*✱]/g,''))||e.name||e.id||'Unlabeled field';
  return {e,peers,kind,section:sec,label:title.slice(0,250),required,id:id(e),semantic,group,...q};
}
function tree(){
  const roots=[document],items=[];
  for(const root of roots){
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
      }else items.push(describe(e));
    }
    for(const b of all(root,'button[type=button][data-option="yes"][aria-pressed]')){
      const peers=all(b.parentElement,'button[type=button][data-option][aria-pressed]').filter(o=>visible(o)&&!o.disabled);
      if(peers.length===2&&peers.some(o=>attr(o,'data-option')==='no'))items.push(describe(b,peers));
    }
    for(const peers of radios.values())items.push(describe(peers[0],peers));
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
function comboText(e){
  const box=e.closest('[class*="__control"],[class*="value-container"],[class*="control--"]')||e.parentElement;
  return text(box?.querySelector('[class*="single-value"],[class*="singleValue"],[data-selected-value]'))||clean(attr(e,'aria-valuetext'))||clean(e.value||'');
}
function read(f){
  const {e,kind}=f;
  if(FWWorkday.handles(f))return FWWorkday.read(f);
  if(kind==='toggle')return list(f).find(o=>attr(o.e,'aria-pressed')==='true')?.value||'';
  if(f.peers)return f.peers.find(o=>o.checked)?.value??'';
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
  return JSON.stringify([doc,f.semantic, f.key, f.group,f.kind, f.e.name,attr(f.e,'aria-controls'), f.section,(options||list(f)).map(o=>[o.label,o.value])]);
}
function scope(){
  const parts=location.pathname.split('/').filter(Boolean);
  if(/(^|\.)(ashbyhq\.com|lever\.co|greenhouse\.io|myworkdayjobs\.com)$/.test(location.hostname)&&parts[0]&&!['jobs','embed','application'].includes(parts[0]))
    return location.origin+'/'+parts.slice(0,/myworkdayjobs/.test(location.hostname)?2:1).join('/');
  return location.origin+location.pathname;
}
function ghRow(e){
  if(!/(^|\.)greenhouse\.io$/.test(location.hostname))return null;
  return e.id.match(/^(?:school|degree|discipline|(?:end|start)-(?:year|month))--(\d+)$/);
}
function rowType(f){
  const t=norm(f.section+' '+f.e.name+' '+f.e.id);
  if((f.key==='endDate'&&/graduat/.test(f.semantic))||/\b(education|school|academic|university)\b/.test(t)||['school','degree','major','gpa'].includes(f.key))return 'education';
  if(/\b(experience|employment|work history|work record|job \d|employer \d|work entry)\b/.test(t)&&!['yearsExperience','email','phone','firstName','lastName','fullName'].includes(f.key))return 'experience';
  return null;
}
function assignRows(fields,p){
  const buckets={education:new Map(),experience:new Map()};
  for(const f of fields){
    if(f.policy!=='fact')continue;
    const type=rowType(f);if(!type)continue;
    const workdayRow=FWWorkday.row(f.e);
    const box=workdayRow||f.e.closest('fieldset,[data-row],[data-index],[role=group],.row,[class*="entry"],[class*="record"],[data-automation-id*="workExperience"],[data-automation-id*="education-"]');
    const numbered=ghRow(f.e)||norm(f.e.name+' '+f.e.id).match(/(?:education|experience|jobs|work|employment|school) (\d+)\b/);
    if(type==='education'&&(numbered||workdayRow||box?.matches('[data-row],[data-index],[data-automation-id*="education-"]')))f.academicRow=true;
    // One school can also have a separate summary GPA or graduation prompt.
    const singular=type==='education'&&p.education?.length===1&&
      ['endDate','gpa','major','school','degree','degreeLevel'].includes(f.key)&&
      !numbered&&!box&&!/second|other|previous|prior|earlier|high school/.test(f.semantic);
    const key=singular?'summary':numbered?'n'+numbered[1]:box?id(box):f.section||'single';
    const map=buckets[type];if(!map.has(key))map.set(key,[]);
    map.get(key).push(f);
  }
  for(const [type,map] of Object.entries(buckets)){
    const records=Array.isArray(p[type])?p[type]:[];
    if(map.has('summary')&&map.size===2&&map.has('n0')){
      map.get('n0').push(...map.get('summary'));map.delete('summary');
    }
    const rows=Array.from(map.values());
    if(!records.length)continue;
    const used=new Set();
    const candidates=rows.map(row=>{
      const observed=row.filter(f=>clean(read(f))&&['company','jobTitle','school','major','degree'].includes(f.key));
      if(!observed.length)return null;
      return records.map((r,i)=>observed.every(f=>matches(f.kind==='select'?f.e.selectedOptions[0]?.label:read(f),r[f.key],f.key))?i:-1).filter(i=>i>=0);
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
    const free=records.map((_,i)=>i).filter(i=>!used.has(i));
    rows.forEach((row,i)=>{if(!row[0].record)bind(row,pending.size?-1:free.shift()??-1)});
  }
}
function fact(f,p){
  const academic=FWAcademic.resolve(f,p);
  if(academic){
    f.academic=academic;
    if(academic.reason)f.reason=academic.reason;
    return academic.value;
  }
  const r=f.record||p,k=f.key, label=norm(f.label);
  let v=r[k];
  if(k==='degreeLevel'&&!v)v=p.degreeLevel;
  if(k==='enrollmentAndField')v=p.student===true&&p.education?.[0]?.school&&p.education[0].major?['Yes',p.education[0].school,p.education[0].major].join(', '):'';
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
  if(k==='location'&&!v&&!f.record)v=[p.city,p.state].filter(Boolean).join(', ');
  if(!f.record&&['company','jobTitle'].includes(k)&&!v)v=p.experience?.find(x=>x.current)?.[k];
  if(k==='phone'&&v){
    const digits=String(v).replace(/\D/g,'');
    const national=p.phoneCode&&String(v).startsWith(p.phoneCode)?digits.slice(String(p.phoneCode).replace(/\D/g,'').length):digits;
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
  if(k==='state'&&v&&f.e.maxLength===2)v=aliases(v,k)[0].toUpperCase();
  return v===0?'0':v===true?'true':v===false?'false':String(v??'').trim();
}
function snapshot(p,memory=[],localSuggestions=false){
  const fields=tree();assignRows(fields,p);
  const here=scope();
  for(const f of fields){
    f.before=read(f);
    if(f.kind==='combo'&&f.key==='country'&&f.e.id==='country'&&/greenhouse\.io$/.test(location.hostname))f.phoneMenu=true;
    f.options=list(f); f.signature=signature(f,f.options);
    f.source='profile'; f.value=fact(f,p);
    if((f.kind==='combo'||FWGeo.handles(f))&&['location','city'].includes(f.key))f.geo={city:p.city,state:p.state,country:p.country};
    const memoryId=['unknown','suggest'].includes(f.policy)?JSON.stringify([here,f.semantic,f.group,f.kind,f.options.map(x=>[x.label,x.value])]):'';
    f.memoryId=memoryId;
    if(f.policy==='suggest'){
      f.value=choose(f.options,'No','family')?.label||'No'; f.source='suggestion'; f.reason='Unconfirmed default. Check this employer before choosing.';
      if(!['radio','select','radiogroup','toggle'].includes(f.kind)||!choose(f.options,'No','family')||!choose(f.options,'Yes','family')){f.policy='manual';f.value='';f.reason='No unambiguous Yes and No options'}
    }
    if(f.policy==='suggest'||f.policy==='unknown'){
      const plan=FWLearn.plan(f,p,memory);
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
    if(f.policy==='fact'&&(f.kind==='select'||f.kind==='radio'||f.kind==='radiogroup'||f.kind==='toggle')){
      f.match=FWAcademic.choose(f.options,f.value,f.matchKey||f.key,f);
      if(!f.match&&f.value)f.reason='No unique matching choice';
    }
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
  return f.e.isConnected && !changed.has(f.e) && !f.e.disabled && !f.e.matches(':disabled') && attr(f.e,'aria-disabled')!=='true' && !f.peers?.some(p=>changed.has(p)) && (visible(f.e)||f.kind==='radio'||(f.kind==='file'&&fileVisible(f.e)));
}
function safeChoice(e){
  return !e.closest('a,button:not([type="button"]),[role="link"],[type="submit"],[type="reset"]');
}
function openOptions(f){
  const root=f.e.getRootNode();
  const owned=(attr(f.e,'aria-controls')+' '+attr(f.e,'aria-owns')).split(/\s+/).filter(Boolean).map(i=>root.getElementById(i)).filter(Boolean);
  const boxes=owned.length?owned:all(root,'[role=listbox]').filter(visible);
  if(boxes.length!==1)return [];
  return all(boxes[0],'[role=option]').filter(e=>visible(e)&&attr(e,'aria-disabled')!=='true'&&safeChoice(e)).map(e=>({label:text(e),value:attr(e,'data-value'),e}));
}
function locationMatch(opts,f){
  if(!f.geo?.city||!f.geo?.state)return null;
  const candidates=opts.filter(o=>{
    const parts=o.label.split(/,\s*/);
    return parts.length>=2&&parts.length<=3&&norm(parts[0])===norm(f.geo.city)&&
      matches(parts[1],f.geo.state,'state')&&(parts.length<3||matches(parts[2],f.geo.country,'country'));
  });
  return candidates.length===1?candidates[0]:null;
}
function optionFor(opts,f){return locationMatch(opts,f)||FWAcademic.choose(opts,f.value,f.matchKey||f.key,f)}
async function combo(f,token){
  const e=f.e;
  if(e.matches('button:not([type="button"]),a')||e.closest('[role=link]'))return false;
  e.focus({preventScroll:true});
  await pause(52);
  if(read(f)||!connected(f)||token.cancelled)return false;
  if(attr(e,'aria-expanded')!=='true'){
    trigger(e,'mousedown');
    trigger(e,'mouseup');
    if(!e.matches('input')&&attr(e,'aria-expanded')!=='true')trigger(e,'click');
    await pause(60);
    if(connected(f)&&!token.cancelled&&attr(e,'aria-expanded')==='false'&&attr(e,'role')==='combobox')
      e.dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,cancelable:true,key:'ArrowDown',code:'ArrowDown'}));
  }
  let typed=false, picked=false;
  try{
    for(let i=0;i<(f.key==='school'?18:10);i++){
      await pause(i<2?45:85);
      if(!connected(f)||token.cancelled||location.href!==token.url)return false;
      const opts=openOptions(f);
      let choice=optionFor(opts,f);
      if(f.dial&&choice&&choice.label.includes('+')&&!choice.label.replace(/\s/g,'').includes(f.dial))choice=null;
      if(choice){
        const old=choice.e;
        await pause(50);
        if(!connected(f)||token.cancelled||!visible(old)||optionFor(openOptions(f),f)?.e!==old)return false;
        f.flag=Array.from(old.querySelector('.iti__flag')?.classList||[]).find(c=>/^iti__[a-z]{2}$/.test(c));
        trigger(old,'mousedown');
        if(old.isConnected&&visible(old)){trigger(old,'mouseup');trigger(old,'click')}
        await pause(70); picked=true;
        f.chosen=choice.label;
        break;
      }
      if(i===1 && e.matches('input')&&!e.readOnly&&!read(f)){
        typed=true;setNative(e,'value',f.value);
        e.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,inputType:'insertText',data:f.value}));
      }
    }
  } finally {
    if(typed&&!picked&&connected(f)&&e.value===f.value){setNative(e,'value','');e.dispatchEvent(new Event('input',{bubbles:true}))}
    if(!picked&&e.isConnected&&!changed.has(e)&&attr(e,'aria-expanded')==='true'){
      e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
      await pause(50);
    }
    if(e===e.ownerDocument.activeElement)e.blur();
  }
  return picked;
}
function allowed(f){
  if(f.policy!=='fact'||!f.value||f.before!==''||!connected(f))return false;
  if(FWWorkday.handles(f))return true;
  if(f.kind==='checkbox')return f.key==='current'&&f.value==='true';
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
  return f.e.maxLength==null||f.e.maxLength<0||f.e.maxLength>=f.value.length;
}
function testValue(f){
  if(FWWorkday.handles(f))return FWWorkday.verified(f);
  if(FWEdu.handles(f))return FWEdu.verified(f);
  if(FWGeo.handles(f))return FWGeo.verified(f);
  const after=read(f);
  if(f.kind==='combo'){
    if(!f.chosen||attr(f.e,'aria-expanded')==='true')return false;
    if(f.flag&&after===f.dial){
      const got=f.e.closest('.select__control')?.querySelector('.select__single-value .iti__flag');
      return !!got?.classList.contains(f.flag);
    }
    return matches(after,f.value,f.key)||norm(after)===norm(f.chosen);
  }
  if(f.kind==='file')return after===f.value;
  if(f.match)return after===f.match.value&&list(f).filter(o=>o.value===after&&o.label===f.match.label).length===1;
  if(f.key==='phone'){
    const digits=x=>String(x).replace(/\D/g,'');
    const a=digits(after),b=digits(f.value);
    return !!a&&(a===b||a===digits(f.originalPhone)||digits(f.code)+a===digits(f.originalPhone)&&!!f.code);
  }
  return after===f.value;
}
function validate(f){
  if(!f.e.isConnected)return 'Control replaced. Scan again';
  if(changed.has(f.e)&&f.kind!=='file')return 'Manually edited. Check the page';
  if(!testValue(f))return 'Value did not persist';
  if(attr(f.e,'aria-invalid')==='true'||f.e.validity?.valid===false)return 'Form validation failed';
  if(f.key==='location'&&f.e.form?.querySelector('input[name=selectedLocation]')?.value==='')return 'Text visible. Choose a location in the site menu';
  if(f.kind==='file')return 'File selected. Confirm upload on the page';
  return '';
}
async function write(f,token){
  const {kind,e,match,value}=f;
  if(!connected(f)||token.cancelled||read(f)!==f.before||location.href!==token.url||signature(f)!==f.signature)return false;
  if(FWWorkday.handles(f))return await FWWorkday.write(f,token,()=>connected(f));
  if(FWEdu.handles(f))return await FWEdu.pick(f,token,()=>connected(f));
  if(FWGeo.handles(f))return await FWGeo.pick(f,token,()=>connected(f));
  if(kind==='combo')return await combo(f,token);
  if(kind==='radio'||kind==='radiogroup'||kind==='toggle'||kind==='checkbox'){
    const target=match?.e||e;
    if(!safeChoice(target)||target.disabled||!target.isConnected)return false;
    token.own=target;
    try{target.click()}finally{token.own=null}
  }else if(kind==='file'){
    if(!pdfCompatible(e)||!fileVisible(e)||fileOwner(e)?.existing)return false;
    const current=describe(e);
    if(current.policy!=='file'||current.key!=='resume'||signature(current)!==f.signature)return false;
    const file=token.file;
    if(!file||file.data.length>7100000||!file.name.toLowerCase().endsWith('.pdf'))return false;
    const bin=Uint8Array.from(atob(file.data),c=>c.charCodeAt(0));
    if(new TextDecoder().decode(bin.slice(0,5))!=='%PDF-')return false;
    const dt=new DataTransfer();
    dt.items.add(new File([bin],file.name,{type:'application/pdf'}));
    setNative(e,'files',dt.files);emit(e);
  }else{
    e.focus({preventScroll:true});
    if(!connected(f)||read(f)!==f.before||token.cancelled)return false;
    if(f.reviewFeatures&&JSON.stringify(FWIntelligence.features(f))!==JSON.stringify(f.reviewFeatures))return false;
    if(kind==='select')setNative(e,'selectedIndex',match.e.index);
    else setNative(e,'value',value);
    emit(e);
    if(e.isConnected)e.blur();
  }
  return true;
}
function info(f,status,reason){
  const item={id:f.id,label:f.label,key:f.key,status,kind:f.kind,required:f.required,
    value:f.value||'',source:f.source,policy:f.policy,reason:reason||'',scope:scope()};
  if(f.policy==='unknown'||f.policy==='suggest'||f.learned){
    Object.assign(item,{learnable:f.learnable,link:f.link,votes:f.votes,section:f.section,learned:f.learned,explicitLink:f.explicitLink,features:f.features});
    item.options=f.options.map(x=>x.label).slice(0,150);item.memoryId=f.memoryId;
  }
  if(f.record)item.record=f.row;
  return item;
}
function disposition(f){
  if(f.before!==''||changed.has(f.e)||f.peers?.some(p=>changed.has(p)))return info({...f,value:''},'preserved','Existing answer or manual edit');
  if(f.policy==='essay')return info(f,'essay','Draft separately. Writing is optional');
  if(f.policy==='suggest')return info(f,'suggested',f.reason);
  if(f.policy==='file')return info(f,'file','Choose a PDF to attach');
  if(f.policy==='manual')return info(f,'review',f.reason);
  if(allowed(f))return info(f,'ready',f.learned?'Learned from '+f.votes+' confirmations · '+f.link:'Local profile');
  return info(f,'review',f.reason||(!f.key?'No reliable match':f.value?'Check this input and its options':'Missing profile value'));
}
function remember(f,batch){
  const entry={f,after:read(f),index:f.kind==='select'?f.e.selectedIndex:null};
  if(entry.after!==f.before&&!FWWorkday.handles(f)&&!FWGeo.handles(f)&& !['combo','file','radiogroup','toggle'].includes(f.kind))batch.push(entry);
}
function undo(){
  let reverted=0;const fields=[];
  for(const {f,after,index} of (tx.pop()||[]).reverse()){
    if(!connected(f)||read(f)!==after||signature(f)!==f.signature||f.kind==='select'&&f.e.selectedIndex!==index){fields.push(info({...f,value:''},'preserved','Changed since fill'));continue}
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
async function run(p,o={}){
  if(!['fill','apply','attach','undo'].includes(o.mode))return drive(p,o);
  let blocked=false;
  const prevent=event=>{
    event.preventDefault();
    event.stopImmediatePropagation();
    blocked=true;
    if(active)active.cancelled=true;
  };
  // A page may request a form submission in response to a programmatic input.
  // Only intercept submit events during this operation, never after manual handoff.
  window.addEventListener('submit',prevent,true);
  try{
    const result=await drive(p,o);
    if(blocked){result.blockedSubmission=true;result.cancelled=true}
    return result;
  }finally{window.removeEventListener('submit',prevent,true)}
}
async function drive(p,o={}){
  const mode=o.mode||'scan';
  if(mode==='cancel'){if(active)active.cancelled=true;return {fields:[],cancelled:true}}
  if(active)throw Error('The current form is already being processed.');
  if(mode==='undo')return undo();
  const token=active={url:location.href,cancelled:false,file:o.file,started:performance.now()};
  const timing={discoveryMs:0,writeMs:0,geoMs:0,readbackMs:0,passes:0};
  const batch=[],out=new Map(),attempted=new Set(),written=new Map();
  try{
    const bound=signatures.get(o.id);
    const first=snapshot(p,o.memory,o.localSuggestions);timing.discoveryMs=Math.round(performance.now()-token.started);
    const excluded=new Set();
    if(mode==='fill'&&o.preview){
      const approved=new Set(o.preview);
      for(const f of first)if(!approved.has(f.id)||signatures.get(f.id)?.signature!==f.signature||signatures.get(f.id)?.before!==f.before){excluded.add(f.id);f.policy='manual';f.reason='New or changed question. Scan again.'}
    }
    if(['focus','apply','attach'].includes(mode)){
      const f=first.find(f=>f.id===o.id);
      if(!f||!bound||bound.signature!==f.signature||bound.url!==token.url||bound.before!==f.before)throw Error('The question changed. Scan the page again.');
      if(mode==='focus'){
        f.e.scrollIntoView({behavior:'smooth',block:'center'});f.e.focus({preventScroll:true});
        return {fields:[disposition(f)]};
      }
      if(f.before||!connected(f))throw Error('This question already has an answer or was edited.');
      if(mode==='attach'){
        if(f.policy!=='file'||!o.file?.name)throw Error('Select a résumé first.');
        f.value=o.file.name;
      }else{
        if(!['suggest','unknown'].includes(f.policy))throw Error('Please answer this item on the page.');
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
      const problem=attemptedWrite?validate(f):'Write blocked';
      return {fields:[info(f,problem?'review':'filled',problem||'Confirmed by you')],undos:tx.length+Number(batch.length>0)};
    }
    const blocked=all(document,'iframe').filter(e=>visible(e)&&e.src&&/ashbyhq|greenhouse|lever\.co|workday|icims|smartrecruiters|jobs|apply|career/.test(e.src)).flatMap(e=>{try{return new URL(e.src).origin!==location.origin?[new URL(e.src).origin]:[]}catch{return []}});
    let fields=first, passes=0;
    const stop=()=>token.cancelled||location.href!==token.url||performance.now()-token.started>24000;
    while(mode==='fill'&&passes++<4&&!stop()){
      const queue=fields.filter(f=>allowed(f)&&!attempted.has(f.id)&&!excluded.has(f.id)).sort((a,b)=>rank(a)-rank(b));
      if(!queue.length)break;
      let changes=0;timing.passes++;
      for(const f of queue){
        if(stop())break;
        if(!connected(f)||read(f)!=='')continue;
        const fresh=describe(f.e,f.peers);
        if(fresh.key!==f.key||fresh.semantic!==f.semantic||fresh.section!==f.section)continue;
        if(f.learned){
          if(fresh.policy!=='unknown'||fresh.group!==f.group||fresh.kind!==f.kind||fresh.label!==f.label)continue;
          const current=FWLearn.plan({...fresh,memoryId:f.memoryId},p,o.memory||[]);
          if(!current.verified||current.link!==f.link||current.suggestion!==f.value)continue;
        }else if(fresh.policy!==f.policy)continue;
        if(f.e===document.activeElement&&changed.has(f.e))continue;
        if(f.kind==='select'&&signature(f)!==f.signature)continue;
        attempted.add(f.id);
        f.oldIndex=f.e.selectedIndex; f.originalPhone=p.phone; f.code=p.phoneCode;
        const duplicate=[...written.values()].find(w=>!w.e.isConnected&&w.signature===f.signature&&w.row===f.row);
        if(duplicate){out.set(f.id,info(f,'review','Replaced control. Check the new value'));continue}
        try{
          const startWrite=performance.now();
          const done=await write(f,token);
          timing[rank(f)===20?'geoMs':'writeMs']+=Math.round(performance.now()-startWrite);
          if(!done){out.set(f.id,info(f,'review',f.kind==='combo'?'Menu needs a unique selection on the page':'Page changed during fill'));continue}
          remember(f,batch);written.set(f.id,f);changes++;
          if(rank(f)<10||f.kind==='select')await pause(44);
          else if(changes%4===0)await pause(0);
        }catch(e){out.set(f.id,info(f,'review','Control unavailable'))}
      }
      if(changes){
        const interactive=queue.some(x=>['combo','select','radio','radiogroup','toggle','checkbox'].includes(x.kind));
        await pause(interactive?72:16);
      }
      fields=snapshot(p,o.memory,o.localSuggestions);
      if(!changes)break;
    }
    if(mode==='fill'){
      const check=performance.now();
      // Slow conditional sections get another pass, static pages avoid a full extra scan.
      let touched=false;
      const observer=new MutationObserver(()=>{touched=true});
      observer.observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['aria-invalid','disabled','required','aria-hidden','value']});
      await pause(108);observer.disconnect();
      if(touched)fields=snapshot(p,o.memory,o.localSuggestions);
      timing.readbackMs=Math.round(performance.now()-check);
    }
    // Report disappeared and modal-obscured fields too. Never infer completion from absence.
    const stillHere=new Set(fields.map(f=>f.id));
    for(const f of first)if(!stillHere.has(f.id)&&!out.has(f.id)&&!written.has(f.id))
      out.set(f.id,info({...f,value:''},'review','No longer visible. Close any open menu and rescan.'));
    signatures.clear();
    for(const f of fields){
      signatures.set(f.id,{signature:f.signature,before:f.before,url:token.url});
      if(!out.has(f.id))out.set(f.id,disposition(f));
    }
    for(const f of written.values()){
      const problem=validate(f);
      out.set(f.id,info(f,problem?'review':'filled',problem||'Read back after fill'));
    }
    return {timing,fields:[...out.values()],undos:tx.length+Number(batch.length>0),blocked:[...new Set(blocked)],cancelled:stop()};
  } finally {if(batch.length){tx.push(batch);if(tx.length>12)tx.shift()}active=null}
}
globalThis.fieldwork={run};
})();
