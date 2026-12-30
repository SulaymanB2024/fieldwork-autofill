'use strict';
// Starts from the real question, preview and profile modules and interposes only a synthetic focus handler.
const {load,realm}=require('./fixture.cjs');
const assert=require('node:assert/strict');
const checks=[];
const add=(name,action)=>checks.push({name,action});
const decision='Are you willing to relocate?';
function spawn(r,scenario){
  if(scenario==='decision')return new r.Select(decision,[['Select',''],['Yes','Y'],['No','N']]);
  if(scenario==='country')return new r.Select('Country',[['Select',''],['Canada','CA']]);
  if(scenario==='school'||scenario==='gpa'){
    r.profile.education=[{school:'Test campus',gpa:'3.4'}];
    return new r.Input(scenario==='school'?'School':'GPA');
  }
  if(scenario==='email'){r.profile.email='example@fixture.invalid';return new r.Input('Email','email')}
  if(scenario==='phone'){r.profile.phone='0000000000';return new r.Input('Phone number','tel')}
  return new r.Input(scenario==='city'?'City':'Studio name');
}
async function execute(r,scenario){
  const [q]=(await r.scan()).fields;
  if(scenario==='decision'){
    assert.ok(q.quickChoice);
    return r.run('decide',{id:q.id,value:'No'});
  }
  if(['review','explicit'].includes(scenario)){
    assert.ok(q.draftToken);
    return r.run('apply',{id:q.id,draftToken:q.draftToken,value:scenario==='explicit'?r.profile.city:'Test answer',
      link:scenario==='explicit'?'city':''});
  }
  if(scenario==='learned'){
    const vote=(doc,prior)=>r.ctx.FWLearn.vote({...q,documentId:doc},r.profile.city,'city',true,prior);
    const memory=[vote('synthetic-2',vote('synthetic-1'))];
    const [learned]=(await r.run('scan',{memory})).fields;
    assert.ok(learned.learned&&learned.status==='ready');
    return r.run('fill',{preview:[q.id],memory});
  }
  assert.equal(q.status,'ready');return r.run('fill',{preview:[q.id]});
}
for(const scenario of ['city','school','gpa','email','phone','learned','explicit','review','country','decision']){
  add('unchanged '+scenario,async r=>{
    const e=spawn(r,scenario);e.onFocus=()=>{e.attrs['data-active']='true'};
    const out=await execute(r,scenario),[result]=out.fields;
    assert.equal(result.status,'filled',scenario);assert.ok(result.proof);assert.ok(e.value);
    if(scenario==='learned')assert.equal(result.learned,true);
    if(scenario==='explicit')assert.equal(result.explicitLink,true);
    assert.equal(r.writes.length,1);assert.equal(out.undos,1);
    assert.equal((await r.undo()).reverted,1);assert.equal(e.value,'');
  });
}
for(const [key,mutate] of Object.entries({
  label:(r,e)=>e.label='Preferred city',
  required:(r,e)=>e.required=false,
  readonly:(r,e)=>e.readOnly=true,
  ariaReadonly:(r,e)=>e.attrs['aria-readonly']='true',
  identity:(r,e)=>e.id='other-control',
  form:(r,e)=>{e.form=r.makeForm();e.parentElement=e.parentNode=e.form},
  nextStep:r=>r.location.href+='/step-2',
  type:(r,e)=>e.type='email',
  shortened:(r,e)=>e.maxLength=1,
  focusRedirect:(r,e)=>e.blur(),
  hidden:r=>r.doc.hidden=true
}))add('focus handler changes '+key,async r=>{
  const e=spawn(r,'city');e.onFocus=()=>mutate(r,e);const result=await execute(r,'city');
  assert.equal(r.writes.length,0,'stale field was written');assert.equal(e.value,'');
  assert.ok(!result.fields[0]?.proof);assert.equal(r.events.length,0);assert.equal(result.undos,0);
});
for(const scenario of ['learned','phone','email','school'])add('repurposed '+scenario,async r=>{
  const e=spawn(r,scenario);e.onFocus=()=>e.label='Alternate editor';
  const result=await execute(r,scenario);
  assert.equal(r.writes.length,0,'stale field was written');assert.equal(e.value,'');assert.ok(!result.fields[0]?.proof);
},scenario!=='school');
for(const scenario of ['city','explicit','review','country','decision'])add('saved value restored on focus '+scenario,async r=>{
  const e=spawn(r,scenario);e.onFocus=()=>{if(e.tagName==='SELECT')e.index=1;else e.raw='Saved answer'};
  const result=await execute(r,scenario);
  assert.ok(e.value);assert.equal(r.writes.length,0);assert.equal(result.undos,0);
});

async function check(suite){
  const scripts=load(process.argv[2]);
  assert.equal(suite.length,30);
  for(const {name,action} of suite){
    try{await action(realm(scripts))}
    catch(error){throw new Error(name,{cause:error})}
  }
  console.log('PASS',suite.length,'guarding focus handlers');
}
check(checks).catch(error=>{console.error(error);process.exitCode=1});
