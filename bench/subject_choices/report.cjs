'use strict';
// Side-effect-free simulation until --write explicitly creates a new report.
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const path=require('node:path');
const assert=require('node:assert/strict');
const {study,run,arms,scenarios}=require('./study.cjs');
const root=path.resolve(__dirname,'../..');
const output=path.join(root,'results/subject_choices/comparison.json');
const inputs=['policy.js','intelligence.js','learning.js'].map(n=>'extension/'+n)
  .concat(['study','fixtures','choice','report','test'].map(n=>'bench/subject_choices/'+n+'.cjs'));
const sources=Object.fromEntries(inputs.map(n=>[n,createHash('sha256').update(fs.readFileSync(path.join(root,n))).digest('hex')]));
const rows=study();
const names=['first','second','third','fourth'];
const ordered=Object.keys(arms);
const mean=(arm,k)=>names.reduce((s,n)=>s+rows[n][arm][k],0)/names.length;
const balanced=Object.fromEntries(ordered.map(arm=>[arm,Object.fromEntries(
  ['actions','teaching','learnedHits','distractors','preceding','stale','slips','oldEligible']
    .map(k=>[k,mean(arm,k)]))]));
const {fourth,changed,missing}=scenarios();
const sensitivity={};
for(const [name,schedule,changes] of [
  ['standard',fourth,{}],['extraReview',fourth,{extraReview:1}],['setup',fourth,{activation:3}],
  ['fastNative',fourth,{nativeGestures:1}],['alternatingNaive',missing,{guard:false}],
  ['alternatingGuarded',missing,{}],['reversal',changed,{}],['reversalWithMistake',changed,{slip:true}]
]){
  sensitivity[name]=Object.fromEntries(ordered.map(arm=>{
    const {actions,slips,forget,stale}=run(schedule,{...arms[arm],...changes});
    return [arm,{actions,slips,forget,stale}];
  }));
}
const breakEven=(balanced.teach1.actions-balanced.allEligible.actions)/
                (balanced.allEligible.preceding-balanced.teach1.preceding);
assert.equal(breakEven,0.2);
for(const scenario of Object.values(rows))for(const r of Object.values(scenario)){
  assert.equal(r.actions,r.manual+r.teaching+r.confirm+r.forget);
  assert.equal(r.slips,0);
}
assert.equal(sensitivity.reversalWithMistake.teach1.slips,1);
const body=JSON.stringify({
  scope:'Authored menu sequences and modeled actions only. No applications, browser or human timings.',
  sources,arms,balancedCases:names,balanced,breakEvenActionsPerEarlierOption:breakEven,sensitivity,rows
},null,2)+'\n';
if(process.argv[2]==='--write'){
  fs.mkdirSync(path.dirname(output),{recursive:true});
  fs.writeFileSync(output,body,{flag:'wx'});
}else if(process.argv[2]==='--verify'){
  assert.equal(fs.readFileSync(output,'utf8'),body);
}else throw Error('Run with --write or --verify.');
console.log('Verified',Object.keys(rows).length,'sequences across',ordered.length,'policies.');
