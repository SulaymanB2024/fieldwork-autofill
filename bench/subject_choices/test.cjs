'use strict';
const assert=require('node:assert/strict');
const {create,candidates,life}=require('./choice.cjs');
const {profile:p,options,schools,field,selected,witness}=require('./fixtures.cjs');
const {arms,targets,run,repeat,scenarios,study}=require('./study.cjs');
const first=targets[0],goal=targets[3];
const fresh=(votes=1,on=true)=>{const a=create({votes});a.reset(p.rev,on);return a};
function teach(a,f,at,label=goal){
  const v=a.prepare(f,p,at),final=selected(f,label);
  const answer=a.inspect(v,final,p,at+1,witness(final));
  assert.deepEqual(answer,{label,fact:p.education[0].major});
  assert(a.remember(answer,final,p,at+2,true));
}
function testGates(){
  const f=field();
  assert.deepEqual(candidates(f,p).map(o=>o.label),targets);
  assert.equal(FWLearn.eligible(f),false);
  assert.equal(FWIntelligence.features(f),null);
  const invalid=[
    {kind:'combo'},{kind:'text'},{policy:'manual'},{key:'school'},{key:'degree'},
    {label:'Major and visa status'},{label:'Minor'},{label:'Primary major'},
    {group:'Reference'},{group:'Family'},{hint:'Eligibility'},{semantic:'Consent'},
    {section:'Your sibling’s education'},{section:'Education and sponsorship'},
    {collection:'experience'},{required:false},{before:'existing'},{match:first},{match:undefined},
    {row:1},{record:undefined},{value:'Other'},{signature:''},{doc:''},{control:''},
    {options:[]},{options:[...f.options,{...f.options[0],value:'different'}]},
    {options:[...f.options,{...f.options[0],label:'different'}]},
    {options:[...f.options,{label:'Do you consent?',value:'a',available:true}]},
    {options:[...f.options,{label:p.education[0].major,value:'a',available:true}]},
    {options:[...f.options,{label:'Mathematics!',value:'a',available:true}]},
    {options:[...f.options,{label:'English Literature',value:'a',available:false}]},
    ...['single','visible','complete','uniqueRow','activeRecord','normalFailed','owned','connected','top','contextsChecked'].map(k=>({[k]:false}))
  ];
  for(const item of invalid)assert.deepEqual(candidates({...f,...item},p),[],JSON.stringify(item));
  for(const item of [{rev:0},{student:false},{education:[]},{education:[...p.education,...p.education]}]){
    assert.deepEqual(candidates(f,{...p,...item}),[]);
  }
  assert.deepEqual(candidates(field(2,{key:'school'}),p).map(o=>o.label),[schools[0]]);
  for(const menu of [[...schools,'Cedarplume North Campus'],[...schools,'Cedarplume College'],
    ['Cedarplume University','Example Institute'],['Cedarplume Institute of Technology Online','Example School']]){
    assert.deepEqual(candidates(field(2,{key:'school',menu}),p),[]);
  }
  assert.equal(fresh().prepare(field(1,{key:'school'}),p,1).canTeach,false);
}
function testTeach(){
  const a=fresh(),f=field(),done=selected(f,goal),event=witness(done);
  for(const invalid of [{source:'prediction'},{source:'fill'},{valid:false},{settled:false},
    {readback:'reverted'},{value:'stale'},{label:goal+'!'}]){
    assert.equal(a.inspect(a.prepare(f,p,1),done,p,1,{...event,...invalid}),null);
  }
  assert.equal(a.inspect(a.prepare(f,p,1),{...done,before:''},p,1,event),null);
  assert.equal(a.inspect(a.prepare(f,p,1),{...done,valid:false},p,1,event),null);
  const noClick=a.inspect(a.prepare(f,p,1),done,p,1,event);
  assert(!a.remember(noClick,done,p,1,false));
  assert(!a.remember(noClick,done,p,1,true));
  const tamper=a.inspect(a.prepare(f,p,1),done,p,1,event);
  assert(!a.remember(tamper,{...done,valid:false},p,1,true));
  const expired=a.inspect(a.prepare(f,p,1),done,p,1,event);
  assert(!a.remember(expired,done,p,60002,true));
  assert.deepEqual(a.inspectState(60002).entries,[]);
  const off=fresh(1,false);
  assert.equal(off.inspect(off.prepare(f,p,1),done,p,1,event),null);
  const direct=a.prepare(f,p,60002);
  assert(a.confirm(direct,f,p,60002,first,true));
  assert.equal(a.inspect(direct,done,p,60002,event),null);
  assert.deepEqual(a.inspectState(60002).entries,[]);
}
function testReuse(){
  const a=fresh(),f=field(2);
  teach(a,field(),10);
  const stored=a.inspectState(12);
  assert.deepEqual(stored,{revision:8,entries:[{key:'major',code:'4',count:1,until:12+life,
    compared:['0.1','3.4','1','4']}]});
  const v=a.prepare(f,p,13);
  assert.deepEqual(v.shown,[{label:goal,learned:true}]);
  assert.equal(v.canTeach,false);
  assert.equal(a.confirm(v,f,p,13,goal,false),null);
  const view=a.prepare(f,p,13);
  const expected=f.options.find(o=>o.label===goal);
  assert.deepEqual(a.confirm(view,f,p,13,goal,true),{label:goal,value:expected.value});
  assert.equal(a.confirm(view,f,p,13,goal,true),null);
  assert.equal(a.confirm(a.prepare(f,p,13),f,p,13,first,true),null);
  assert.deepEqual(a.inspectState(13),stored);
  const missing=a.prepare(field(3,{menu:options.filter(o=>o!==goal)}),p,14);
  assert.equal(missing.shown[0].learned,false);
  assert.equal(missing.canTeach,false);
  assert.deepEqual(a.inspectState(14),stored);
  const newRival=a.prepare(field(4,{menu:[...options,'International']}),p,15);
  assert.equal(newRival.shown[0].learned,false);
  assert.equal(newRival.canTeach,false);
  const prior=a.prepare(f,p,15);
  assert.equal(a.prepare(f,{...p,rev:9},15),null);
  a.revoke('major');
  assert.equal(a.confirm(prior,f,p,16,goal,true),null);
  assert.equal(a.prepare(f,p,16).shown[0].learned,false);
  teach(a,f,20,targets[1]);
  assert.equal(a.prepare(field(3),p,23).shown[0].label,targets[1]);
  a.reset(p.rev,false);
  assert.deepEqual(a.inspectState(23).entries,[]);
  a.reset(9,true);
  assert.equal(a.prepare(f,p,23),null);
}
function testStale(){
  const a=fresh(),f=field();
  teach(a,field(2),1);
  for(const change of [{doc:'other'},{control:'other'},{signature:'other'},{scopeId:2},
    {before:'prefill'},{label:'Discipline'},{row:1},{options:[...f.options].reverse()},
    {options:f.options.map((o,i)=>i===1?{...o,value:'new'}:o)}]){
    assert.equal(a.confirm(a.prepare(f,p,5),{...f,...change},p,5,goal,true),null);
    if(!a.inspectState(5).entries.length)throw Error('Clock rolled back');
  }
  assert.equal(a.confirm(a.prepare(f,p,6),f,p,120007,goal,true),null);
  const old=a.prepare(f,p,life+2);
  assert.equal(a.confirm(old,f,p,life+3,goal,true),null);
  assert.deepEqual(a.inspectState(life+3).entries,[]);
  assert.equal(a.prepare(f,p,1),null);
}
function testVotes(){
  const a=fresh(2);
  assert.equal(a.prepare(field(1,{scope:0}),p,1),null);
  teach(a,field(1),1);
  assert.equal(a.prepare(field(2,{scope:1}),p,4).canTeach,false);
  assert.equal(a.prepare(field(2),p,4).shown[0].learned,false);
  teach(a,field(2),5);
  assert.equal(a.prepare(field(3),p,8).shown[0].learned,true);
  assert.equal(a.inspectState(8).entries[0].until,life+3);
  assert.equal(a.prepare(field(3),p,life+3).shown[0].learned,false);
}
function testCost(){
  const rows=study(),names=['first','second','third','fourth'];
  const avg=Object.keys(arms).map(k=>names.reduce((n,name)=>n+rows[name][k].actions,0)/4);
  assert.deepEqual(avg,[16,14,10.25,12.5,10,8.75,8]);
  assert.equal(rows.fourth.teach1.teaching,2);
  assert.equal(rows.fourth.teach1.learnedHits,7);
  assert.equal(rows.fourth.twoScopes.teaching,4);
  assert.equal(rows.mixed.teach1.actions,13);
  assert.equal(rows.abbreviated.teach1.learnedHits,0);
  assert.equal(rows.sparse.teach1.actions,5);
  assert.equal(rows.expires.teach1.actions,32);
  assert.equal(rows.missing.teach1.actions,15);
  assert.equal(rows.changed.teach1.stale,1);
  assert.equal(rows.changed.teach1.forget,1);
  for(const group of Object.values(rows))for(const row of Object.values(group)){
    assert.equal(row.oldEligible,0);assert.equal(row.slips,0);
  }
  const {fourth,missing,changed}=scenarios();
  assert.equal(run(missing,{...arms.teach1,guard:false}).actions,35);
  assert.equal(run(fourth,{...arms.teach1,extraReview:1}).actions,18);
  assert.equal(run(fourth,{...arms.teach1,activation:3}).actions,14);
  assert.equal(run(changed,{...arms.teach1,slip:true}).slips,1);
  for(const n of [1,2,3,4,5,6,7,8]){
    assert.equal(run(repeat(goal,n),arms.teach1).actions,n+3);
    assert.equal(run(repeat(goal,n),arms.twoScopes).actions,n+3*Math.min(n,2));
  }
}
for(const test of [testGates,testTeach,testReuse,testStale,testVotes,testCost]){
  test();console.log('Passed '+test.name);
}
