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
function resolve(values,desired,type){
  const q=norm(desired);
  if(!q||['other','unknown','degree unknown','discipline unknown','not applicable'].includes(q))return -1;
  const unique=t=>{
    const hits=values.flatMap((s,i)=>norm(s)===t?[i]:[]);
    return hits.length===1?hits[0]:hits.length?-2:-1;
  };
  const direct=unique(q),broad=type==='degree'?level(desired):'';
  if(direct===-1&&broad)return Math.max(-1,unique(broad));
  return Math.max(-1,direct);
}
function list(e){
  const id=e.getAttribute('aria-controls'),box=id&&e.getRootNode().getElementById(id);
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
  return !!(handles(f)&&f.chosen&&e.isConnected&&e.getAttribute('aria-expanded')!=='true'&&
    e.getAttribute('aria-invalid')!=='true'&&norm(selected(e))===norm(f.chosen)&&resolve([f.chosen],f.value,kind(f))===0);
}
async function pick(f,token,connected){
  const e=f.e,k=kind(f),target=clean(f.value),id=e.id;
  const current=()=>connected()&&!token.cancelled&&location.href===token.url&&kind(f)===k&&e.id===id;
  if(!k||!current()||e.value||e.readOnly||selected(e)||!target||target.length>160)return false;
  let query='',committed=false;
  const started=performance.now();
  try{
    e.focus({preventScroll:true});await pause(40);
    if(!current()||e.value||selected(e))return false;
    if(e.getAttribute('aria-expanded')!=='true'){mouse(e,'mousedown');mouse(e,'mouseup')}
    // Degree and most disciplines are already in the initial page of results.
    // Search only after opening the control, otherwise React may clear the query.
    while(performance.now()-started<6200){
      await pause(55);
      if(!current()||e.getRootNode().activeElement!==e||e.value!==query||selected(e))return false;
      const open=e.getAttribute('aria-expanded')==='true';
      if(!open)continue;
      const entries=list(e),labels=entries.map(label),candidate=entries[resolve(labels,target,k)];
      if(candidate){
        const chosen=label(candidate);
        await pause(45);
        if(!current()||e.getRootNode().activeElement!==e||e.value!==query||selected(e))return false;
        const next=list(e);
        if(next[resolve(next.map(label),target,k)]!==candidate||label(candidate)!==chosen)continue;
        f.chosen=chosen;
        mouse(candidate,'mousedown');
        if(current()&&shown(candidate)&&label(candidate)===chosen){
          mouse(candidate,'mouseup');
          if(current()&&shown(candidate)&&label(candidate)===chosen)mouse(candidate,'click');
        }
        committed=true;await pause(65);
        break;
      }
      if(k==='degree'&&entries.length)break;
      if(!query&&k!=='degree'&&(entries.length||performance.now()-started>(k==='school'?240:1650))){
        query=target;type(e,query);
      }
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
