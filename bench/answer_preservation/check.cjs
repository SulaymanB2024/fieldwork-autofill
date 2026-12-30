'use strict';
// Node-only, synthetic, no browser and no network. Run from this directory.
const assert=require('node:assert/strict');
const {load,realm}=require('./fixture.cjs');
const tests=[];
const add=(name,action)=>tests.push({name,action});
const guard=(name,fn)=>add(name,fn);
const undo=(name,fn)=>add(name,fn);
const radio=(name,fn)=>add(name,fn);
function verified(result){
  const [x]=result.fields;
  assert.equal(x?.status,'filled');
  assert.ok(x.proof>0);
}
async function applied(r,e){
  const [q]=(await r.scan()).fields;
  assert.equal(q.status,'review');
  assert.ok(q.draftToken);
  return r.run('apply',{id:q.id,draftToken:q.draftToken,value:'Sample project'});
}
async function decide(r,value='Yes'){
  const [q]=(await r.scan()).fields;
  assert.ok(q.quickChoice);
  return r.run('decide',{id:q.id,value});
}
async function kept(r,e,expected){
  const count=r.writes.length,events=r.events.length;
  const status=await r.undo();
  assert.equal(e.value,expected,'Undo changed an answer');
  assert.equal(r.writes.length,count,'Undo wrote a stale field');
  assert.equal(r.events.length,events,'Undo emitted events on stale content');
  assert.equal(status.reverted,0);
  assert.ok(status.fields.every(x=>x.status==='preserved'));
}
const options=()=>[['Select',''],['Canada','CA'],['Alternate','X']];
const student='Are you a student?';
const decision='Are you willing to relocate?';
for(const [key,mutate] of Object.entries({
  prompt:(r,e)=>e.label='Preferred city',
  required:(r,e)=>e.required=false,
  readonly:(r,e)=>e.readOnly=true,
  ariaReadonly:(r,e)=>e.attrs['aria-readonly']='true',
  identity:(r,e)=>e.id='new-control',
  form:(r,e)=>{e.form=r.makeForm();e.parentElement=e.parentNode=e.form},
  nextStep:r=>r.location.href+='/step-2',
  inputType:(r,e)=>e.type='email',
}))undo('reused input '+key,async r=>{
  const e=new r.Input('City');verified(await r.fill());mutate(r,e);await kept(r,e,r.profile.city);
});
for(const source of ['input','change','blur'])undo('saved text restored by '+source,async r=>{
  const e=new r.Input('City'),restore=()=>{if(e.raw===r.profile.city)e.raw='Restored town'};
  if(source==='blur')e.onBlur=restore;
  else e.onEvent=k=>{if(k===source)restore()};
  const result=await r.fill();assert.equal(result.fields[0].status,'review');assert.equal(e.raw,'Restored town');
  await kept(r,e,'Restored town');assert.equal(result.undos,0);
});
undo('saved answer restored in review',async r=>{
  const e=new r.Input('Studio name');
  e.onEvent=k=>{if(k==='change'&&e.raw)e.raw='Restored answer'};
  assert.equal((await applied(r,e)).fields[0].status,'review');
  await kept(r,e,'Restored answer');
});
undo('reviewed draft changes owner',async r=>{
  const e=new r.Input('Studio name');verified(await applied(r,e));
  e.parentElement=e.parentNode=r.makeForm();
  await kept(r,e,'Sample project');
});
undo('decision prompt changes after confirmation',async r=>{
  const e=new r.Select(decision,[['Select',''],['Yes','Y'],['No','N']]);verified(await decide(r,'No'));
  e.label='Can you commute?';await kept(r,e,'N');
});
undo('placeholder replaced by nonempty disabled option',async r=>{
  const e=new r.Select('Country',options());verified(await r.fill());
  e.options[0]=e.option('Site default','locked',true);
  await kept(r,e,'CA');
});
undo('equivalent option remounted after fill',async r=>{
  const e=new r.Select('Country',options());verified(await r.fill());
  e.options[1].isConnected=false;e.options[1]=e.option('Canada','CA');
  await kept(r,e,'CA');
});
undo('a mixed transaction checks each target separately',async r=>{
  const a=new r.Input('City'),b=new r.Input('Country');
  assert.equal((await r.fill()).fields.filter(f=>f.status==='filled').length,2);
  a.label='Office city';const results=await r.undo();
  assert.equal(a.value,r.profile.city);assert.equal(b.value,'');assert.equal(results.reverted,1);
});
undo('undo event repurposes a later target',async r=>{
  const a=new r.Input('Country'),b=new r.Input('City');await r.fill();
  b.onEvent=type=>{if(type==='input')a.label='Other country'};
  const results=await r.undo();
  assert.equal(a.value,r.profile.country);assert.equal(b.value,'');assert.equal(results.reverted,1);
});
for(const mode of ['hidden','disabled','ariaDisabled','emptyValue'])radio('checked '+mode+' peer',async r=>{
  r.profile.education=[{}];
  const [yes,no]=r.radio(student);no.on=true;
  if(mode==='ariaDisabled')no.attrs['aria-disabled']='true';
  else if(mode==='emptyValue'){no.hidden=true;no.raw=''}
  else no[mode]=true;
  const scan=await r.scan(),result=await r.fill(scan);
  assert.ok(no.checked&&!yes.checked,'a hidden or disabled previous answer was cleared');
  assert.equal(r.writes.length,0);assert.equal(scan.fields[0].status,'preserved');
  assert.equal(result.fields[0].status,'preserved');assert.ok(!result.fields[0].proof);
});
radio('checked peer mounted by earlier input in same batch',async r=>{
  r.profile.education=[{}];
  const a=new r.Input('Country'),[yes]=r.radio(student);let saved;
  a.onEvent=k=>{if(k==='input'){saved=new r.Input('Other','radio','group');saved.raw='other';saved.on=true;saved.box=yes.box}};
  await r.fill();
  assert.ok(saved?.checked&&!yes.checked,'a newly mounted answer was cleared');
  assert.equal(r.writes.length,1);
});
guard('unchanged text can be undone',async r=>{
  const e=new r.Input('City');verified(await r.fill());assert.equal((await r.undo()).reverted,1);assert.equal(e.raw,'');
});
guard('pre-existing text and a later trusted clear are kept',async r=>{
  const e=new r.Input('City');e.raw='Existing';const preview=await r.scan();
  assert.equal(preview.fields[0].status,'preserved');e.person('');
  assert.equal((await r.fill(preview)).fields[0].status,'preserved');assert.equal(r.writes.length,0);
});
guard('site restoration after settle has started',async r=>{
  const e=new r.Input('City');r.doc.onTimer=()=>{e.raw='Later restore'};
  assert.equal((await r.fill()).fields[0].status,'review');await kept(r,e,'Later restore');
});
guard('trusted manual edit to different text',async r=>{
  const e=new r.Input('City');verified(await r.fill());e.person('Manual');await kept(r,e,'Manual');
});
guard('trusted manual edit back to identical text',async r=>{
  const e=new r.Input('City');verified(await r.fill());e.person('Manual');e.person(r.profile.city);await kept(r,e,r.profile.city);
});
guard('page restored a value during focus',async r=>{
  const e=new r.Input('City');e.onFocus=()=>e.raw='Restored';await r.fill();assert.equal(e.value,'Restored');assert.equal(r.writes.length,0);
});
guard('unchanged draft confirmation can be undone',async r=>{
  const e=new r.Input('Studio name');verified(await applied(r,e));assert.equal((await r.undo()).reverted,1);assert.equal(e.raw,'');
});
guard('manually changed draft cannot be applied',async r=>{
  const e=new r.Input('Studio name');const [q]=(await r.scan()).fields;e.person('Manual');
  await assert.rejects(r.run('apply',{id:q.id,value:'Draft',draftToken:q.draftToken}));assert.equal(e.value,'Manual');assert.equal(r.writes.length,0);
});
guard('newly mounted equivalent editor never inherits previous approval',async r=>{
  const e=new r.Input('City'),s=await r.scan();e.isConnected=false;
  const fresh=new r.Input('City');fresh.name=e.name;fresh.id=e.id;
  await r.fill(s);assert.equal(fresh.value,'');assert.equal(r.writes.length,0);
});
guard('newly mounted identical answer does not inherit undo',async r=>{
  const e=new r.Input('City');verified(await r.fill());e.isConnected=false;
  const fresh=new r.Input('City');fresh.id=e.id;fresh.raw=r.profile.city;
  await kept(r,fresh,r.profile.city);
});
for(const idx of [0,-1])guard('unchanged select restores original index '+idx,async r=>{
  const e=new r.Select('Country',options(),idx);verified(await r.fill());assert.equal((await r.undo()).reverted,1);
  assert.equal(e.selectedIndex,idx);
});
guard('unchanged direct decision can be undone',async r=>{
  const e=new r.Select(decision,[['Select',''],['Yes','Y'],['No','N']]);verified(await decide(r,'Yes'));
  assert.equal((await r.undo()).reverted,1);assert.equal(e.value,'');
});
guard('unchanged radio answer can be undone',async r=>{
  r.profile.education=[{}];const [yes,no]=r.radio(student);verified(await r.fill());
  assert.ok(yes.checked&&!no.checked);assert.equal((await r.undo()).reverted,1);assert.ok(!yes.checked&&!no.checked);
});
guard('checked same-name radio in a different form is independent',async r=>{
  r.profile.education=[{}];const [yes]=r.radio(student),other=new r.Input('Other','radio','group');
  other.form=r.makeForm();other.hidden=true;other.on=true;
  verified(await r.fill());assert.ok(yes.checked&&other.checked);assert.equal((await r.undo()).reverted,1);assert.ok(other.checked);
});
guard('unchecked hidden peer cannot suppress eligible answer',async r=>{
  r.profile.education=[{}];const [yes,no]=r.radio(student);no.hidden=true;verified(await r.fill());assert.ok(yes.checked);
});
guard('preserve checked visible peer',async r=>{
  r.profile.education=[{}];const [yes,no]=r.radio(student);no.on=true;
  assert.equal((await r.fill()).fields[0].status,'preserved');assert.ok(no.checked&&!yes.checked);assert.equal(r.writes.length,0);
});
guard('normal LIFO across fill, review and undo',async r=>{
  const e=new r.Input('City'),other=new r.Input('Studio name');
  assert.equal((await r.fill()).undos,1);const q=(await r.scan()).fields.find(x=>x.label===other.label);
  const result=await r.run('apply',{id:q.id,draftToken:q.draftToken,value:'Later answer'});
  assert.equal(result.undos,2);assert.equal((await r.undo()).reverted,1);assert.equal(other.value,'');assert.equal(e.value,r.profile.city);
  assert.equal((await r.undo()).reverted,1);assert.equal(e.value,'');
});

async function check(suite){
  const scripts=load(process.argv[2]);
  assert.equal(suite.length,41);
  for(const {name,action} of suite){
    try{await action(realm(scripts))}
    catch(error){throw new Error(name,{cause:error})}
  }
  console.log('PASS',suite.length,'Undo and preserved answers');
}
check(tests).catch(error=>{console.error(error);process.exitCode=1});
