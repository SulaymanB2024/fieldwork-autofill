// Greenhouse education pickers. Use the visible input and its owned listbox only.
// Submitted IDs belong to the site's widget. Never synthesize or persist them.
(()=>{
'use strict';
if(globalThis.FWEdu)return;
const {norm,clean}=globalThis.FWPolicy;
const pause=ms=>new Promise(done=>setTimeout(done,ms));
const kinds={school:['school'],degree:['degree','degreeLevel'],discipline:['major','discipline']};
function kind(f){
  const e=f.e, name=/^(school|degree|discipline)--\d+$/.exec(e?.id||'')?.[1];
  return name&&kinds[name].includes(f.key)&&e.matches('input.select__input[role=combobox]')&&e.closest('.select__control')?name:'';
}
const handles=f=>!!kind(f);
const label=o=>clean(o?.innerText);
const shown=e=>e?.isConnected&&!!e.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&!e.closest('[hidden],[inert],[aria-hidden=true]');
const selected=e=>label(e.closest('.select__control')?.querySelector('.select__single-value'));
// Only broaden a known completed or pursued credential to its level. A broad
// profile level can never imply a specific specialty such as medicine or law.
function level(input){
  const s=norm(input);
  if(/^(?:bachelors?(?: degree| of (?:arts|science|engineering|technology|business administration))?|b ?a|b ?s|b ?sc|b ?eng|b ?tech)$/.test(s))return 'bachelors degree';
  if(/^(?:masters?(?: degree| of (?:arts|science|engineering|technology))?|m ?a|m ?s|m ?sc|m ?eng|m ?tech)$/.test(s))return 'masters degree';
  if(/^(?:associates?(?: degree| of (?:arts|science))?|a ?a|a ?s)$/.test(s))return 'associates degree';
  if(/^(?:ph ?d|p h d|doctor of philosophy)$/.test(s))return 'doctor of philosophy ph d';
  if(/^(?:m ?b ?a|master of business administration)$/.test(s))return 'master of business administration m b a';
  return '';
}
function resolve(values,desired,type,loose=false){
  const q=norm(desired);
  if(!q||['other','unknown','degree unknown','discipline unknown','not applicable'].includes(q))return -1;
  const unique=t=>{
    const hits=values.flatMap((s,i)=>norm(s)===t?[i]:[]);
    return hits.length===1?hits[0]:hits.length?-2:-1;
  };
  if(type==='school'&&loose)return Math.max(-1,FWPolicy.school(values,desired,loose.city));
  const direct=unique(q),broad=type==='degree'?level(desired):'';
  if(direct===-1&&broad)return Math.max(-1,unique(broad));
  return Math.max(-1,direct);
}
function menu(e){
  const id=e.getAttribute('aria-controls');
  return id&&e.getRootNode().getElementById(id);
}
function list(e){
  const box=menu(e);
  if(!box||box.getAttribute('role')!=='listbox'||!shown(box)||box.getAttribute('aria-busy')==='true')return [];
  return [...box.querySelectorAll('[role=option]')].filter(o=>shown(o)&&
    !o.closest('button,input,a,[role=link],[disabled],[aria-disabled=true]')&&!o.querySelector('a,button,input'));
}
function mouse(e,type){
  e.dispatchEvent(new MouseEvent(type,{bubbles:true,cancelable:true,view:window,button:0,buttons:type==='mousedown'?1:0}));
}
function type(e,v){
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,v);
  e.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,inputType:v?'insertText':'deleteContentBackward',data:v||null}));
}
function verified(f){
  const e=f.e;
  return !!(handles(f)&&f.chosen&&!e.value&&e.isConnected&&e.getAttribute('aria-expanded')!=='true'&&
    e.getAttribute('aria-invalid')!=='true'&&norm(selected(e))===norm(f.chosen)&&resolve([f.chosen],f.value,kind(f),{})===0);
}
async function pick(f,token,connected){
  const e=f.e,k=kind(f),target=clean(f.value),id=e.id;
  const current=()=>connected()&&!token.cancelled&&location.href===token.url&&kind(f)===k&&e.id===id;
  if(!k||!current()||e.value||e.readOnly||selected(e)||!target||target.length>160)return false;
  const watch=token.menu?.(e,()=>menu(e));
  const wait=watch?.next||(ms=>pause(Math.min(ms,55)));
  // The menu searches for the exact text typed, so begin with the school's short name.
  const plain=target.replace(/^the\s+/i,''),asks=k!=='school'?[target]:[...new Set([plain,plain.split(/\s+[-–—]\s+|,\s*|\s+at\s+|\s*\(/)[0],
    norm(plain).split(' ').filter(w=>!/^(?:university|college|school|institute|state|of|the|at|and|in)$/.test(w)).sort((a,b)=>b.length-a.length)[0]||plain])].filter(x=>x.length>2);
  let query='',committed=false,asked=0,stale='';
  const loose=()=>k==='school'&&!!query&&JSON.stringify(list(e).map(label))!==stale&&{city:token.city};
  const active=()=>current()&&e.getRootNode().activeElement===e&&!e.readOnly&&e.value===query&&!selected(e);
  const started=performance.now(),deadline=started+6250;
  const searchAt=started+(k==='school'?240:1650);
  let unmatched=null;
  try{
    e.focus({preventScroll:true});
    if(e.getAttribute('aria-expanded')!=='true')await wait(40);
    if(!active())return false;
    if(e.getAttribute('aria-expanded')!=='true'){
      mouse(e,'mousedown');
      if(!active())return false;
      mouse(e,'mouseup');
    }
    let changedAt=performance.now();
    // Prefer an exact choice in the just-opened menu. Retain the search deadline
    // for widgets that issue a second lookup only after receiving a filter.
    while(active()&&performance.now()<deadline){
      if(e.getAttribute('aria-expanded')!=='true'){await wait(100);continue}
      const box=menu(e);
      const entries=list(e),labels=entries.map(label),candidate=entries[resolve(labels,target,k,loose())];
      if(candidate){
        const chosen=label(candidate);
        // A fast first paint can still be followed by duplicate campus rows.
        await pause(Math.max(45,Math.ceil(changedAt+100-performance.now())));
        if(!active()||token.sameQuestion?.(f)===false)return false;
        const stable=()=>{
          if(box!==menu(e)||e.getAttribute('aria-expanded')!=='true'||label(candidate)!==chosen)return false;
          const next=list(e);
          return next[resolve(next.map(label),target,k,loose())]===candidate;
        };
        if(!stable())continue;
        f.chosen=chosen;
        mouse(candidate,'mousedown');
        if(active()&&stable()){
          mouse(candidate,'mouseup');
          if(active()&&stable())mouse(candidate,'click');
        }
        committed=true;
        if(!verified(f))await pause(65);
        break;
      }
      const now=performance.now(),empty=watch?.empty();
      if(k==='degree'){
        // Do not give up on a partial first render. A degree is never guessed
        // from a more specialized or duplicate option.
        if(entries.length){
          const revision=JSON.stringify(labels);
          if(!unmatched||unmatched.box!==box||unmatched.revision!==revision)unmatched={box,revision,since:now};
          if(now-unmatched.since>=220)break;
        }else unmatched=null;
      }else if(asked<asks.length&&(!query&&(entries.length||empty||now>=searchAt)||query&&(empty||loose()&&entries.length&&now-changedAt>700))){
        if(token.sameQuestion?.(f)===false)return false;
        watch?.reset();changedAt=performance.now();
        stale=JSON.stringify(labels);query=asks[asked++];type(e,query);
        continue;
      }
      if(empty&&asked>=asks.length)break;
      const next=unmatched?unmatched.since+220:!query&&k!=='degree'?searchAt:deadline;
      await wait(Math.min(150,next-now,deadline-now));
    }
  }finally{
    if(!committed&&connected()&&e.id===id&&token.url===location.href){
      if(query&&e.value===query&&!selected(e))type(e,'');
      if(e.getAttribute('aria-expanded')==='true')e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
    }
    if(connected()&&e.getRootNode().activeElement===e)e.blur();
  }
  return committed;
}
globalThis.FWEdu={handles,pick,verified,resolve};
})();
