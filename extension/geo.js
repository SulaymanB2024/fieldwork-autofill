// Geography uses only the active form's native search UI. No service keys, private
// APIs, cached result IDs or direct requests. Each new page owns its own options.
(()=>{
'use strict';
if(globalThis.FWGeo)return;
const {clean,norm,matches}=globalThis.FWPolicy;
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const visible=e=>!!(e?.isConnected&&e.getClientRects().length&&!e.closest('[hidden],[inert],[aria-hidden=true]')&&getComputedStyle(e).visibility==='visible');
function platform(e) {
  if(!e?.matches('input:not([disabled],[readonly])'))return '';
  if(e.matches('#location-input.location-input')&&e.closest('.application-field')?.querySelector('.dropdown-results'))return 'lever';
  if(e.matches('.ashby-application-form-input-autocomplete'))return 'ashby';
  if(e.matches('input[role=combobox]#candidate-location, .select__input[role=combobox]')&&e.closest('.select__control'))return 'greenhouse';
  return '';
}
const handles=f=>['location','city'].includes(f.key)&&!!platform(f.e);
function exact(label,geo){
  if(!geo?.city||!geo.state)return false;
  const parts=clean(label).split(/\s*,\s*/);
  if(parts.length<2||parts.length>4||norm(parts[0])!==norm(geo.city))return false;
  if(!matches(parts[1],geo.state,'state'))return false;
  if(parts.length===2)return true;
  if(!geo.country||!matches(parts.at(-1),geo.country,'country'))return false;
  return parts.length===3||matches(parts[2],geo.state,'state');
}
function menu(e,site){
  if(site==='lever')return e.closest('.application-field')?.querySelector('.dropdown-results');
  const id=e.getAttribute('aria-controls');
  return id&&e.getRootNode().getElementById(id);
}
function unique(f,site){
  const box=menu(f.e,site);
  if(!visible(box)||box.getAttribute('aria-busy')==='true')return null;
  const candidates=site==='lever'?[...box.children]:[...box.querySelectorAll('[role=option]')];
  const eligible=candidates.filter(o=>visible(o)&&!o.closest('a,[role=link],input,button:not([type=button]),[disabled],[aria-disabled=true]')&&
    !o.querySelector('a,button,input')&&exact(o.innerText,f.geo));
  return eligible.length===1?eligible[0]:null;
}
function verified(f){
  const e=f.e,site=platform(e);
  if(!site||!f.chosen||!e.isConnected||e.getAttribute('aria-expanded')==='true'||e.getAttribute('aria-invalid')==='true')return false;
  const label=site==='greenhouse'?e.closest('.select__control')?.querySelector('.select__single-value')?.innerText:e.value;
  return (site!=='greenhouse'||!e.value)&&exact(label,f.geo)&&norm(label)===norm(f.chosen);
}
function type(e,value){
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,value);
  e.dispatchEvent(new InputEvent('input',{data:value||null,inputType:value?'insertText':'deleteContentBackward',bubbles:true,composed:true}));
}
function mouse(e,type){
  e.dispatchEvent(new MouseEvent(type,{bubbles:true,cancelable:true,view:window,button:0,buttons:type==='mousedown'?1:0}));
}
async function pick(f,token,connected){
  const e=f.e,site=platform(e),q=clean(f.geo?.city);
  if(!site||!q||!clean(f.geo.state)||e.value||!connected()||token.cancelled)return false;
  const current=()=>connected()&&location.href===token.url&&!token.cancelled&&platform(e)===site;
  const active=()=>current()&&e.getRootNode().activeElement===e;
  const watch=token.menu?.(e,()=>menu(e,site));
  const wait=watch?.next||(ms=>pause(Math.min(ms,45)));
  let picked=false,typed=false;
  try{
    e.focus({preventScroll:true});
    if(site!=='lever'&&e.getAttribute('aria-expanded')!=='true'){
      await wait(35);
      if(!active()||e.value)return false;
      if(e.getAttribute('aria-expanded')!=='true'){
        mouse(e,'mousedown');
        if(!active()||e.value)return false;
        mouse(e,'mouseup');
      }
    }
    // React Select can clear a query during focus, even after announcing
    // expansion. Preserve the transition guard before sending any city text.
    if(site==='greenhouse'){
      await pause(150);
      const readyBy=performance.now()+245;
      while(active()&&e.getAttribute('aria-expanded')!=='true'&&performance.now()<readyBy)
        await wait(Math.min(80,readyBy-performance.now()));
    }
    if(!active()||e.value||token.sameQuestion?.(f)===false)return false;
    typed=true;type(e,q);
    // Lever observes the key pair. End starts search without activating a submit control.
    if(site==='lever')for(const name of ['keydown','keyup']){
      if(!active()||e.value!==q)return false;
      e.dispatchEvent(new KeyboardEvent(name,{key:'End',code:'End',keyCode:35,which:35,bubbles:true,cancelable:true}));
    }
    const queried=performance.now(),deadline=queried+6550;
    while(active()&&e.value===q&&performance.now()<deadline){
      const box=menu(e,site),candidate=unique(f,site);
      if(candidate){
        const chosen=clean(candidate.innerText);
        await pause(Math.max(60,Math.ceil(queried+105-performance.now())));
        if(!active()||e.value!==q||token.sameQuestion?.(f)===false)return false;
        const stable=()=>menu(e,site)===box&&unique(f,site)===candidate&&clean(candidate.innerText)===chosen;
        if(!stable())continue;
        f.chosen=chosen;
        mouse(candidate,'mousedown');
        if(active()&&stable()){
          mouse(candidate,'mouseup');
          if(active()&&stable())mouse(candidate,'click');
        }
        picked=true;
        if(!verified(f))await pause(65);
        break;
      }
      if(watch?.empty())break;
      await wait(Math.min(150,deadline-performance.now()));
    }
  } finally {
    // Delete only our own unresolved query. Never overwrite intervening edits.
    if(typed&&!picked&&connected()&&e.value===q&&location.href===token.url)type(e,'');
    if(connected()&&e.getRootNode().activeElement===e){
      if(!picked&&e.getAttribute('aria-expanded')==='true')
        e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
      e.blur();
    }
  }
  return picked;
}
globalThis.FWGeo={handles,verified,pick,exact};
})();
