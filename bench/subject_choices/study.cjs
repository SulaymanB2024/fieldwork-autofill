'use strict';
const assert=require('node:assert/strict');
const {create,candidates}=require('./choice.cjs');
const {profile,options,schools,field,selected,witness}=require('./fixtures.cjs');
require('../../extension/intelligence.js');
const day=86400000;
const arms={
  native:{slots:0},static1:{slots:1},teach1:{slots:1,votes:1},
  twoScopes:{slots:1,votes:2},static3:{slots:3},teach3:{slots:3,votes:1},
  allEligible:{slots:1500}
};
const targets=['International Economics','Applied Mathematics','Economics','Mathematics'];
function run(schedule,{slots,votes=0,extraReview=0,activation=0,slip=false,nativeGestures=2,guard=true}) {
  const model=create({votes:votes||1,guard});
  model.reset(profile.rev,votes>0);
  const trace=[];
  let enabled=false;
  for(const [index,task] of schedule.entries()){
    const {goal,field:f}=task;
    const now=day*(task.day??index+1);
    const student={actions:0,manual:0,teaching:0,confirm:0,forget:0,oldEligible:0,
      learnedHits:0,stale:0,slips:0,exposed:0,distractors:0,preceding:0};
    // Goals are withheld from all rankings. Simulated students know their own choice.
    const truth=f.options.find(o=>o.label===goal);
    assert(truth);
    if(f.match){
      assert.equal(f.match,goal);
      trace.push({...student,path:'ordinary'});continue;
    }
    student.oldEligible=Number(FWLearn.eligible(f)||!!FWIntelligence.features(f));
    const view=slots?model.prepare(f,profile,now,slots):null;
    const presented=view?.shown||[];
    const learned=presented.find(o=>o.learned);
    student.exposed=presented.length;
    student.distractors=presented.filter(o=>o.label!==goal).length;
    const position=presented.findIndex(o=>o.label===goal);
    student.preceding=position<0?presented.length:position;
    const stale=learned&&learned.label!==goal;
    if(stale)student.stale++;
    const chosen=stale&&slip?learned:presented.find(o=>o.label===goal);
    if(chosen){
      student.confirm+=1+extraReview;
      const answer=model.confirm(view,f,profile,now,chosen.label,true);
      assert.equal(answer?.label,chosen.label);
      if(answer.label!==goal||answer.value!==truth.value){
        // A wrong explicit click is a safety failure even if the student repairs it.
        student.slips++;
        student.manual+=nativeGestures;
      }else if(chosen.learned)student.learnedHits++;
    }else{
      student.manual+=nativeGestures;
    }
    if(stale){
      student.forget++;
      model.revoke(f.key);
    }
    // Charge the first request and the separate approval. No evidence from a
    // predicted choice. No new offer after an accidental click or Undo.
    if(votes&&student.manual&&!student.slips&&(view?.canTeach||stale)&&candidates(f,profile).some(o=>o.label===goal)){
      if(!enabled){student.teaching+=activation;enabled=true}
      student.teaching+=2;
      const initial=stale?model.prepare(f,profile,now,slots):view;
      const done=selected(f,goal);
      const text=model.inspect(initial,done,profile,now+1,witness(done));
      assert.equal(text?.label,goal);
      const remembered=model.remember(text,done,profile,now+2,true);
      if(votes===1)assert(remembered);
    }
    student.actions=student.manual+student.teaching+student.confirm+student.forget;
    trace.push({...student,path:student.manual?'native':'shortcut'});
  }
  const totals=Object.fromEntries(Object.keys(trace[0]).filter(k=>k!=='path')
    .map(k=>[k,trace.reduce((n,t)=>n+t[k],0)]));
  return {...totals,trace};
}
function repeat(goal,n=8){
  return Array.from({length:n},(_,i)=>({field:field(i+1),goal}));
}
function scenarios(){
  const mixed=repeat(targets[3],12);
  for(const n of [1,4,8]){
    mixed[n]={field:field(n+1,{exact:true}),goal:profile.education[0].major};
  }
  mixed[10]={field:{...field(11),section:'Reference'},goal:'Physics'};
  const changed=repeat(targets[3]);
  for(const i of [4,5,6,7])changed[i].goal=targets[1];
  const sparse=repeat(targets[3],8);
  for(const n of [1,2,3,4,5,7]){
    sparse[n]={field:field(n+1,{exact:true}),goal:profile.education[0].major};
  }
  const missing=repeat(targets[3]);
  for(const n of [1,3,5,7]){
    missing[n]={field:field(n+1,{menu:options.filter(o=>o!==targets[3])}),goal:targets[1]};
  }
  const abbreviated=repeat(schools[0]).map(({goal},i)=>({field:field(i+1,{key:'school'}),goal}));
  const expires=repeat(targets[3]).map((task,i)=>({...task,day:i*35+1}));
  return {first:repeat(targets[0]),second:repeat(targets[1]),third:repeat(targets[2]),
    fourth:repeat(targets[3]),abbreviated,mixed,sparse,changed,missing,expires};
}
function study(){
  return Object.fromEntries(Object.entries(scenarios()).map(([name,tasks])=>[name,
    Object.fromEntries(Object.entries(arms).map(([arm,config])=>[arm,run(tasks,config)]))]));
}
if(require.main===module){
  const rows=study();
  const report=Object.fromEntries(Object.entries(rows).map(([name,entries])=>
    [name,Object.fromEntries(Object.entries(entries).map(([arm,row])=>[arm,row.actions]))]));
  const names=['first','second','third','fourth'];
  report.balanced=Object.fromEntries(Object.keys(arms).map(k=>[k,names.reduce((s,n)=>s+report[n][k],0)/names.length]));
  console.log('Synthetic gestures. Balanced is the mean across four distinct preferences with the same menus.');
  console.table(report);
  console.log('Balanced replay. Distractors are displayed choices distinct from this student’s target.');
  console.table(Object.keys(arms).map(arm=>Object.fromEntries([['arm',arm],
    ...['actions','teaching','learnedHits','distractors','preceding','stale','slips','oldEligible']
      .map(k=>[k,names.reduce((s,n)=>s+rows[n][arm][k],0)/names.length])])));
  const {fourth,changed,missing}=scenarios();
  console.log('Sensitivity for the fourth preference. An erroneous click is counted before correction.');
  console.table([
    ['standard',fourth,{}],['extra review click',fourth,{extraReview:1}],
    ['three setup actions',fourth,{activation:3}],['one-action native',fourth,{nativeGestures:1}],
    ['alternating menus, naive',missing,{guard:false}],['alternating menus, guarded',missing,{}],
    ['reversed preference',changed,{}],['reversal and wrong click',changed,{slip:true}]
  ].map(([caseName,tasks,config])=>{
    const x=run(tasks,{...arms.teach1,...config});
    return {caseName,native:run(tasks,{...arms.native,...config}).actions,static1:run(tasks,{...arms.static1,...config}).actions,
      teach1:x.actions,allEligible:run(tasks,{...arms.allEligible,...config}).actions,slips:x.slips,forget:x.forget};
  }));
}
module.exports={arms,targets,run,repeat,scenarios,study};
