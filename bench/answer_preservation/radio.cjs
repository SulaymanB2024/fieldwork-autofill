'use strict';
const {load,realm}=require('./fixture.cjs'),assert=require('node:assert/strict');
const mutations={
  name:(_,e)=>e.name='separate',
  form:(r,e)=>e.form=r.makeForm(),
  type:(_,e)=>e.type='checkbox',
  disabled:(_,e)=>e.disabled=true,
  ariaDisabled:(_,e)=>e.attrs['aria-disabled']='true'
};
const tests=[];
const add=(name,run)=>tests.push({name,run});
for(const [name,change] of Object.entries(mutations)){
  add('a reviewed No moved or locked before Undo '+name,async r=>{
    const [,no]=r.radio('Are you willing to relocate?');
    const [q]=(await r.scan()).fields;
    const result=await r.run('decide',{id:q.id,value:'No'});
    assert.equal(result.fields[0].status,'filled');
    assert.ok(no.checked);
    change(r,no);const before=r.writes.length;
    const undone=await r.undo();
    assert.ok(no.checked,'cleared the changed option');assert.equal(r.writes.length,before);
    assert.equal(undone.reverted,0);
  });
  add('a non-leading option moves or locks as the form settles '+name,async r=>{
    r.profile.student='No';
    const [,no]=r.radio('Are you a student?');
    r.doc.onTimer=()=>change(r,no);
    const result=await r.fill();assert.ok(no.checked);
    assert.ok(!result.fields.some(x=>x.proof),'wrong group received proof');
  });
}
for(const key of ['form','name'])add('a preceding input moves No into an answered group via '+key,async r=>{
  r.profile.student='No';
  const first=new r.Input('Country'),[,no]=r.radio('Are you a student?');
  const retained=new r.Input('Retain','radio',key==='name'?'separate':no.name);
  if(key==='form')retained.form=r.makeForm();
  retained.raw='already chosen';retained.on=true;retained.hidden=true;
  first.onEvent=type=>{if(type==='input')no[key]=retained[key]};
  await r.fill();
  assert.ok(retained.checked&&!no.checked,'an existing choice was displaced');
  assert.equal(r.writes.length,1);
});
for(const answer of ['Yes','No'])for(const review of [true,false])add('unchanged '+answer+' '+(review?'review':'fill'),async r=>{
  r.profile.student=answer;r.profile.education=[{}];
  const pair=r.radio(review?'Are you willing to relocate?':'Are you a student?');
  const result=review?await r.run('decide',{id:(await r.scan()).fields[0].id,value:answer}):await r.fill();
  assert.ok(result.fields[0].proof);
  assert.ok(pair[answer==='Yes'?0:1].checked);
  assert.equal((await r.undo()).reverted,1);
  assert.ok(pair.every(e=>!e.checked));
});

async function check(){
  const scripts=load(process.argv[2]);
  assert.equal(tests.length,16);
  for(const {name,run} of tests){
    try{await run(realm(scripts))}
    catch(error){throw new Error(name,{cause:error})}
  }
  console.log('PASS',tests.length,'native radio group transitions');
}
check().catch(error=>{console.error(error);process.exitCode=1});
