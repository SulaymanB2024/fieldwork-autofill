'use strict';
// Synthetic in-memory toggle and isolated engine. No browser or external I/O.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const vm = require('node:vm');
const dir = process.argv[2] || path.resolve(__dirname,'../../extension');
const source = name => fs.readFileSync(path.join(dir,name+'.js'),'utf8');
const checks = {handles:()=>false};
const prompt = 'Will you require sponsorship in the future?';
function fixture() {
  let buttons = [];
  const text = {innerText:prompt};
  const doc = {
    body:{}, activeElement:null, hidden:false, addEventListener(){},
    querySelectorAll(s) {return s.includes('[data-option="yes"]') ? [buttons[0]] : [];}
  };
  const outer = {getAttribute:()=>'',parentElement:doc.body, querySelector:() => text, querySelectorAll:()=>[], matches:()=>false};
  const row = {getAttribute:()=>'',parentElement:outer,querySelector:()=>null,querySelectorAll:s=>s.startsWith('button')?buttons:[],matches:()=>false};
  buttons = ['Yes','No'].map((label,i) => ({
    tagName:'BUTTON', type:'button', required:true, isConnected:true,
    validity:{valid:true}, disabled:false, innerText:label, parentElement:row,
    attrs:{'data-option':label.toLowerCase(),'aria-pressed':'false'},
    getAttribute(k){return this.attrs[k] || ''}, getRootNode:()=>doc,
    closest:()=>null, matches:()=>false, getBoundingClientRect:()=>({width:100,height:40,right:400,bottom:200}),
    click() {buttons.forEach((b,j)=>b.attrs['aria-pressed']=String(i===j));}
  }));
  const ctx = vm.createContext({
    document:doc, window:{addEventListener(){},removeEventListener(){}}, scrollY:0,
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    location:{href:'https://sample.invalid/opening',hostname:'sample.invalid'},
    FWWorkday:{...checks,describe:(e,p)=>p}, FWEdu:checks, FWGeo:checks,
    FWStudent:{answer:()=>null,inspect:()=>null},
    FWAcademic:{classify:()=>null,resolve:()=>null}, FWLearn:{site:u=>u},
    performance, setTimeout:(fn,ms)=>{assert.equal(ms,270);queueMicrotask(fn)}
  });
  return {ctx,buttons,text};
}
const variants={
  same:()=>{},
  clear:b=>b.forEach(x=>x.attrs['aria-pressed']='false'),
  other:(b,t,i)=>b[1-i].click(),
  duplicate:b=>b.forEach(x=>x.attrs['aria-pressed']='true'),
  changed:(_,t)=>t.innerText='Do you require visa sponsorship now?',
  invalid:(b,t,i)=>b[1-i].attrs['aria-invalid']='true',
  invalidChoice:(b,t,i)=>b[i].validity.valid=false,
  removed:(b,t,i)=>b[i].isConnected=false,
  moved:(_,t,i,c)=>c.location.href='https://sample.invalid/next'
};
async function check(mutate,at,value){
  const {ctx,buttons,text}=fixture();
  vm.runInContext(source('policy'),ctx);
  vm.runInContext(source('engine'),ctx);
  const run=ctx.fieldwork.run;
  const [question]=(await run({},{mode:'scan'})).fields;
  assert.equal(question.quickChoice,true);
  let pressed=false;
  const i=value==='Yes'?0:1;
  const operation=19;
  ctx.setTimeout=(done,ms)=>{
    assert.equal(buttons[i].attrs['aria-pressed'],'true');
    assert.equal(ms,270);pressed=true;
    if(at==='cancel')run({},{mode:'cancel',operation});
    if(at==='other')run({},{mode:'cancel',operation:12});
    if(at==='hidden')ctx.document.hidden=true;
    if(at==='during')variants[mutate](buttons,text,i,ctx);
    queueMicrotask(done);
  };
  const result=await run({},{mode:'decide',id:question.id,value,operation});
  assert.ok(pressed);
  const written=result.fields[0];
  if(at==='cancel'||at==='hidden'||at==='during'&&mutate==='moved'){
    assert.equal(result.cancelled,true);
    assert.equal(written,undefined);return;
  }
  if(at==='during'&&mutate!=='same'){
    assert.equal(written.status,'review');assert.ok(!written.proof);return;
  }
  assert.equal(written.value,value);
  assert.equal(written.status,'filled');
  assert.ok(written.proof>0);
  if(at==='after')variants[mutate](buttons,text,i,ctx);
  const [live]=(await run({},{mode:'scan'})).fields;
  assert.equal(live?.proof===written.proof,mutate==='same');
  if(mutate!=='same'&&mutate!=='removed'){
    text.innerText=prompt;
    buttons.forEach(b=>{delete b.attrs['aria-invalid'];b.validity.valid=true;});
    buttons[i].click();
    ctx.location.href='https://sample.invalid/opening';
    const [again]=(await run({},{mode:'scan'})).fields;
    assert.notEqual(again?.proof,written.proof,'a rejected receipt must stay retired');
  }
}
(async()=>{
  let n=0;
  for(const value of ['Yes','No']){
    for(const k of Object.keys(variants))for(const at of ['during','after']){
      try{await check(k,at,value);n++}catch(e){console.error(k,at,value);throw e}
    }
    for(const at of ['cancel','hidden','other']){await check('same',at,value);n++}
  }
  console.log(n,'independent engine decision checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
