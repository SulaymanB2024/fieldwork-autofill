'use strict';
const assert=require('node:assert/strict');
const {ordinary,choices,session}=require('./program.cjs');
const {profile:p,time,group,schedule,withGpa}=require('./fixtures.cjs');
const {compare}=require('./study.cjs');
const date=new Date(time);
const copy=structuredClone;
function testProductionRules(){
  const g=group(1,withGpa);
  assert.equal(g.fields.length,4);
  for(const f of g.fields){
    assert.equal(ordinary(f,p,date).reason,'Choose the correct education record');
    assert.equal(ordinary(f,{...p,education:[p.education[0]]},date).display,p.education[0][f.savedKey]);
  }
  const both=choices(g,p,date);
  assert.deepEqual(both.map(x=>x.index),[0,1]);
  for(const {answers,index} of both)for(const a of answers)assert.equal(a.display,p.education[index][a.key]);
  for(const row of [0,1]){
    const block=group(2,withGpa,{index:row});
    assert.deepEqual(choices(block,p,date),[]);
    for(const f of block.fields)assert.equal(ordinary(f,p,date).display,p.education[row][f.savedKey]);
  }
}
function testCurrent(){
  const g=group(2,['school','major','gpa'],{current:true});
  assert.deepEqual(choices(g,p,date).map(x=>x.index),[0]);
  for(const f of g.fields)assert.equal(ordinary(f,p,date).reason,'Choose the correct education record');
  const reordered={...p,education:[...p.education].reverse()};
  assert.match(ordinary(g.fields[0],reordered,date).reason,/dates conflict/);
  assert.deepEqual(choices(g,reordered,date),[]);
  assert.deepEqual(choices(g,{...p,student:false},date),[]);
  assert.deepEqual(choices(g,{...p,expectedGraduation:'2028-09'},date),[]);
  const overlap=copy(p);overlap.education[1].endDate='2027-04';
  assert.deepEqual(choices(g,overlap,date),[]);
  const noDates=copy(p);delete noDates.education[0].endDate;
  assert.deepEqual(choices(g,noDates,date),[]);
  const mixed=copy(g);mixed.fields[1].label='Major';
  assert.deepEqual(choices(mixed,p,date),[]);
}
function testScope(){
  const g=group(1,withGpa);
  for(const key of ['oneEducationSection','top','complete','allNative','sameOwner','noOtherContext']){
    assert.deepEqual(choices({...g,[key]:false},p,date),[]);
  }
  for(const change of [
    {visible:false},{untouched:false},{safe:false},{single:false},{connected:false},{before:'Someone typed'},
    {section:'Reference'},{group:'Prior education'},{box:'other'},{hint:'referenceSchool'},
    {hint:'schoolHistory2'},{description:'Eligibility'},{placeholder:'Other person'},
    {label:'Highest school completed'},{label:'School and visa status'},{label:'Secondary school'},
    {required:false},{policy:'manual'},{kind:'combo'},{academicRow:true},{savedKey:'major'},
    {maxLength:4},{id:g.fields[1].id}
  ]){
    const altered=copy(g);Object.assign(altered.fields[0],change);
    assert.deepEqual(choices(altered,p,date),[],JSON.stringify(change));
  }
  const noScale=copy(g);noScale.fields.at(-1).label='GPA';
  assert.deepEqual(choices(noScale,p,date),[]);
  const wrongScale=copy(g);wrongScale.fields.at(-1).label='GPA out of 5.0';
  assert.deepEqual(choices(wrongScale,p,date),[]);
  const missing=copy(p);delete missing.education[1].gpaScale;
  assert.deepEqual(choices(g,missing,date).map(x=>x.index),[0]);
  const dupe=copy(g),menu=dupe.fields[2].options;
  menu[1].value=menu[0].value;assert.deepEqual(choices(dupe,p,date),[]);
  menu[1].value='unique';menu[1].label=menu[0].label;assert.deepEqual(choices(dupe,p,date),[]);
  const hidden=copy(g);hidden.fields[2].options[1].enabled=false;
  assert.deepEqual(choices(hidden,p,date),[]);
  const duplicates=copy(p);duplicates.education[1]={...duplicates.education[0],gpa:'3.30'};
  assert.deepEqual(choices(g,duplicates,date),[]);
  const duplicateKey=copy(g);duplicateKey.fields[3]={...g.fields[1],id:'duplicate'};
  assert.deepEqual(choices(duplicateKey,p,date),[]);
  assert.deepEqual(choices(group(1,['school']),p,date),[]);
}
function testExplicit(){
  const g=group(),a=session();
  const initial=a.preview(g,p,time);
  assert.equal(a.fill(g,p,time,true),null);
  assert.equal(a.select(initial,1,true),false);
  const view=a.preview(g,p,time);
  assert.equal(a.select(view,1,false),false);
  assert.equal(a.select(view,99,true),false);
  assert(a.select(view,0,true));assert(a.select(view,1,true));
  const final=a.fill(g,p,time+500,true);
  assert.equal(final.index,1);
  assert.equal(final.answers[0].display,p.education[1].school);
  assert.equal(a.fill(g,p,time+500,true),null);
  const second=a.preview(g,p,time);a.select(second,1,true);
  assert.equal(a.fill(g,p,time,false),null);
  const cleared=a.preview(g,p,time);a.select(cleared,0,true);
  a.clear();assert.equal(a.fill(g,p,time,true),null);
  const altered=a.preview(g,p,time);altered.items[0].answers[0].value='modified';
  assert.equal(a.select(altered,0,true),false);
}
function testStale(){
  const g=group(),a=session();
  for(const alter of [
    g=>g.document='new',g=>g.scan='new',g=>g.page='new',g=>g.box='new',
    g=>g.fields[0].before='manual',g=>g.fields[1].id='new',
    g=>g.fields[0].signature='new',g=>g.fields[1].label='Major',
    g=>g.fields[2].options.reverse(),g=>g.fields[2].options[1].value='remapped',
    g=>g.fields.pop(),g=>g.fields.push({...g.fields[1],id:'added'})
  ]){
    const view=a.preview(g,p,time);a.select(view,0,true);
    const live=copy(g);alter(live);
    assert.equal(a.fill(live,p,time+1,true),null);
  }
  for(const alter of [p=>p.revision++,p=>p.education.reverse(),p=>p.education[0].major='Physics']){
    const v=a.preview(g,p,time);a.select(v,1,true);
    const profile=copy(p);alter(profile);
    assert.equal(a.fill(g,profile,time+1,true),null);
  }
  for(const t of [time-1,time+120001]){
    const v=a.preview(g,p,time);a.select(v,1,true);
    assert.equal(a.fill(g,p,t,true),null);
  }
}
function testArithmetic(){
  const apps=schedule(),stats=compare(apps);
  assert.equal(apps.length,8);
  assert.equal(stats['two programs'].fields,26);
  assert.equal(stats['two programs'].ordinary,14);
  assert.equal(stats['current only'].avoidedWrong,3);
  assert.equal(stats['pick program'].bound,12);
  assert.equal(stats['pick program'].selections,4);
  const total=x=>Object.values(x).map(row=>row.gestures);
  assert.deepEqual(total(stats),[32,28,22,20,12,10]);
  assert.deepEqual(total(compare(apps,{manual:1})),[20,18,15,20,12,10]);
  assert.deepEqual(total(compare(apps,{extraReview:1})),[32,28,22,24,16,12]);
  assert.deepEqual(total(compare(apps.map(()=>[]))),[8,8,8,8,8,8]);
  const one=compare(apps.map(groups=>groups.some(x=>x.record===1)?[]:groups));
  assert.equal(one['pick program'].gestures,11);
  assert.equal(one['current only'].gestures,8);
}
for(const test of [testProductionRules,testCurrent,testScope,testExplicit,testStale,testArithmetic]){
  test();console.log('Passed '+test.name);
}
