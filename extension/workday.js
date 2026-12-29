// Workday candidate records. Read only the current step. Never advance or open an account.
(()=>{
'use strict';
if(globalThis.FWWorkday)return;
const {norm,clean,matches}=globalThis.FWPolicy;
const wd=/(^|\.)(myworkdayjobs\.com|myworkdaysite\.com|myworkday\.com)$/.test(location.hostname);
const aid=e=>e?.getAttribute('data-automation-id')||'';
const segment=e=>/^dateSection(Month|Year|Day)-input$/.exec(aid(e))?.[1];
const labels=new Map([
 ['name--legalName--firstName','First name'],['name--legalName--lastName','Last name'],
 ['name--legalName--middleName','Middle name'],['name--preferredName--firstName','Preferred first name'],
 ['address--addressLine1','Address line 1'],['address--addressLine2','Address line 2'],
 ['address--city','City'],['address--postalCode','Postal code'],['phoneNumber--phoneNumber','Phone number'],
 ['emailAddress--emailAddress','Personal email'],['company','Company'],['companyName','Company'],
 ['jobTitle','Job title'],['roleDescription','Role description'],['location','Location'],
 ['schoolName','School name'],['fieldOfStudy','Field of study'],['degree','Degree'],
 ['currentlyWorkHere','I currently work here']
]);
function row(e){
  if(!wd)return null;
  for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){
    if(/^(?:workExperience|education)[-_]\d+(?:--(?:card|section|container|panel))?$/i.test(aid(p)))return p;
  }
  return null;
}
function dateOwner(e){
  const part=segment(e);
  if(!wd||!part)return;
  const holder=e.closest('[data-automation-id^="formField-"],[data-automation-id="startDate"],[data-automation-id="endDate"],[data-automation-id="fromDate"],[data-automation-id="toDate"]');
  const record=row(e);
  if(!holder||!record||part==='Day'||holder.querySelector('[data-automation-id="dateSectionDay-input"]'))return;
  const tag=aid(holder).split('--').pop().replace(/^formField-/,'');
  const mode=/^(?:from|fromDate|startDate|startYear|firstYearAttended)$/i.test(tag)?'Start':
      /^(?:to|toDate|endDate|endYear|lastYearAttended|graduationYear)$/i.test(tag)?'End':'';
  if(!mode||holder.querySelectorAll('[data-automation-id="dateSection'+part+'-input"]').length!==1)return;
  if(part==='Month'&&(!holder.querySelector('[data-automation-id="dateSectionYear-input"]')||/mm[ /.\-]yyyy/i.test(e.placeholder)))return;
  return {holder,record,mode,part};
}
function stateButton(e){
  return wd&&e.matches('button[type="button"][aria-haspopup="listbox"]')&&
    /address--(?:countryRegion|state)\b/i.test(e.id+' '+aid(e.closest('[data-automation-id^="formField-"]')));
}
function stateValue(e){
  const val=clean(e.innerText);
  return /^(?:select(?: one)?|choose(?: one)?)$/i.test(norm(val))?'':val;
}
async function pickState(f,token,connected){
  const e=f.e;
  const safe=()=>connected()&&!token.cancelled&&location.href===token.url&&stateButton(e);
  if(f.key!=='state'||!f.value||stateValue(e)||!safe())return false;
  const visible=o=>o.isConnected&&o.getClientRects().length&&getComputedStyle(o).visibility==='visible'&&!o.closest('[hidden],[inert],[aria-hidden="true"]');
  const root=e.getRootNode();
  // Workday exposes selected chips (e.g. the phone country code) as a
  // persistent listbox. Only a newly opened, explicitly owned menu may supply State.
  const boxes=()=>Array.from(root.querySelectorAll('[role=listbox]')).filter(b=>visible(b)&&aid(b)!=='selectedItemList');
  if(e.getAttribute('aria-expanded')==='true'||boxes().length)return false;
  const popup=()=>{
    if(e.getAttribute('aria-expanded')!=='true')return null;
    const ids=[e.getAttribute('aria-controls'),e.getAttribute('aria-owns')].join(' ').split(/\s+/).filter(Boolean);
    const lists=boxes(), box=lists[0];
    return lists.length===1&&box.id&&ids.includes(box.id)&&root.getElementById(box.id)===box?box:null;
  };
  e.click();
  const start=performance.now();
  while(performance.now()-start<1400 && safe()){
    await new Promise(done=>setTimeout(done,55));
    if(!safe()||stateValue(e))return false;
    const list=popup();
    if(!list)continue;
    const match=()=>Array.from(list.querySelectorAll('[role=option]')).filter(o=>visible(o)&&
      o.closest('[role=listbox]')===list&&aid(o)!=='selectedItem'&&
      !o.closest('a,button:not([type="button"]),[aria-disabled="true"],[role=link],[disabled]')&&matches(clean(o.innerText),f.value,'state'));
    const choices=match();
    if(choices.length===1){
      await new Promise(done=>setTimeout(done,55));
      if(!safe()||stateValue(e)||popup()!==list||match().length!==1||match()[0]!==choices[0])break;
      choices[0].click();
      return true;
    }
  }
  if(safe()&&e.getAttribute('aria-expanded')==='true')
    e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
  return false;
}
function describe(e,d){
  if(!wd)return d;
  if(e.closest('[data-automation-id*="signIn" i],[data-automation-id*="createAccount" i]')||
      /(?:createAccount|signIn|forgotPassword)/i.test(location.pathname)){
    return {...d,label:'Sign in',group:'Sign in'};
  }
  if(stateButton(e))return {...d,label:'State'};
  // A Workday phone country prompt is a search box, not the committed country.
  // Preserve the site's selected country and leave any change to the applicant.
  if(e.id==='phoneNumber--countryPhoneCode')return {...d,group:'Protected declaration',label:'Country phone code'};
  if(e.id==='phoneNumber--phoneNumber'&&e.ownerDocument.getElementById('phoneNumber--countryPhoneCode'))
    return {...d,label:'Phone number (national)'};
  const record=row(e);
  if(record)d.section=/^education/i.test(aid(record))?'Education':'Work experience';
  const part=segment(e);
  if(part){
    const meta=dateOwner(e);
    if(!meta)return {...d,label:'Unrecognized calendar segment',group:''};
    d.label=meta.mode+' date '+meta.part.toLowerCase();
    d.group=meta.mode+' date';
    return d;
  }
  const holder=e.closest('[data-automation-id^="formField-"]');
  if(!holder||e.matches('input[type=radio],input[type=password],input[type=file]'))return d;
  const code=aid(holder).slice(10);
  if(/(?:reference|referral|disability|veteran|birth|consent|government|supervisor)/i.test(code)){
    d.group='Protected declaration';return d;
  }
  const question=clean(holder.querySelector('legend,label,[data-automation-id="formLabel"]')?.textContent||'');
  if(/^(?:search|type to search|select one|enter value|mm|yyyy)?$/i.test(norm(d.label))){
    const id=record?code.replace(/^(workExperience|education)[-_]\d+--/i,''):code;
    d.label=question||labels.get(id)||d.label;
  }
  if(/preferredName--firstName/i.test(code))d.label='Preferred first name';
  if(/preferredName--lastName/i.test(code))d.label='Preferred last name';
  return d;
}
function handles(f){return wd&&(!!segment(f.e)||stateButton(f.e))}
function state(e){
  const meta=dateOwner(e);
  if(!meta)return {values:[],invalid:true};
  const shown=meta.holder.querySelector('[data-automation-id="dateSection'+meta.part+'-display"]');
  const raw=[e.getAttribute('aria-valuenow'),shown?.textContent,e.value];
  const values=raw.map(clean).filter(x=>/^\d+$/.test(x));
  const invalid=raw.some(x=>clean(x)&&!/^\d+$|^(?:mm|yyyy)$/i.test(clean(x)))||
      (shown&&values.length>0&&!/^\d+$/.test(clean(shown.textContent)));
  return {values,invalid:!!invalid};
}
function read(f){
  if(stateButton(f.e))return stateValue(f.e);
  const s=state(f.e);
  return s.values[0]||(s.invalid?'unresolved date section':'');
}
function verified(f){
  if(stateButton(f.e))return matches(stateValue(f.e),f.value,'state')&&f.e.getAttribute('aria-expanded')!=='true';
  const s=state(f.e);
  return !s.invalid&&s.values.length>0&&s.values.every(x=>Number(x)===Number(f.value));
}
async function write(f,token,connected){
  if(stateButton(f.e))return pickState(f,token,connected);
  const e=f.e,m=dateOwner(e);
  if(!m||!['startDate','endDate'].includes(f.key)||f.key!==(m.mode==='Start'?'startDate':'endDate')||
     !f.record||f.row<0||f.key==='endDate'&&f.record.current||read(f)!=='')return false;
  const date=/^(\d{4})(?:-(0[1-9]|1[0-2])(?:-\d{2})?)?$/.exec(String(f.record[f.key]||''));
  if(!date||date[1]<'1900'||date[1]>'2199'||f.value!==date[m.part==='Month'?2:1])return false;
  // A partially populated pair must already agree with the applicant.
  const other=m.holder.querySelector('input[data-automation-id="dateSection'+(m.part==='Month'?'Year':'Month')+'-input"]');
  if(other){
    const known=state(other);
    const expected=date[m.part==='Month'?1:2];
    if(known.invalid||!expected||known.values.some(n=>Number(n)!==Number(expected)))return false;
  }
  const safe=()=>connected()&&!token.cancelled&&location.href===token.url&&row(e)===m.record;
  if(!safe())return false;
  e.focus({preventScroll:true});
  if(!safe()||read(f)!=='')return false;
  const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
  if(e.getAttribute('role')==='spinbutton'){
    // Treat the digits in one segment as a single event-loop task, the same
    // boundary as a native date input. Stop cannot strand a two-digit year.
    // Still check for synchronous remounts, page changes and cancellations.
    let prefix='';
    for(const digit of f.value){
      if(!safe())return false;
      prefix+=digit;
      const key={key:digit,code:'Digit'+digit,bubbles:true,cancelable:true};
      const next=e.dispatchEvent(new KeyboardEvent('keydown',key));
      if(!safe())return false;
      if(next&&e.dispatchEvent(new InputEvent('beforeinput',{data:digit,inputType:'insertText',bubbles:true,cancelable:true}))){
        if(!safe())return false;
        set.call(e,prefix);
        e.dispatchEvent(new InputEvent('input',{data:digit,inputType:'insertText',bubbles:true,composed:true}));
      }
      e.dispatchEvent(new KeyboardEvent('keyup',key));
    }
  }else{
    set.call(e,f.value);
    e.dispatchEvent(new Event('input',{bubbles:true,composed:true}));
  }
  if(!safe())return false;
  e.dispatchEvent(new Event('change',{bubbles:true,composed:true}));
  if(e===document.activeElement)e.blur();
  await new Promise(done=>setTimeout(done,45));
  return true; // attempted only. verified() checks the settled DOM and accessible values.
}
globalThis.FWWorkday={describe,row,handles,read,verified,write};
})();
