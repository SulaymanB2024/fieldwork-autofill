// Replay the same 32 prior research inputs. The original data were known during development.
// No profile inference and no orientation-specific labels pass to the matcher.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
require('../../extension/policy.js');
const {inputs,reference,observations} = require('./pairs.json');
const ids = new Set(inputs.map(q=>q.id));
assert.equal(ids.size,32);
const ask = (q,order,typed)=>{
 const choices = [...order].map(k=>({value:'choice-'+k,label:q.options[k]}));
 // Only give a type if the question maps to a known fact through the same policy.
 const key = typed && FWPolicy.aliases(q.query,'country').length>1?'country':'unknown';
 const hit = FWPolicy.choose(choices,q.query,key);
 return hit ? hit.value.slice(-1) : null;
};
const derived=[];
for(const q of inputs)for(const order of ['ab','ba'])for(const typed of [false,true])
  derived.push({slice:typed?'Fieldwork_country_inference':'Fieldwork_untyped',case:q.id,order,selected:ask(q,order,typed)});
const summary={};
for(const group of new Set([...observations,...derived].map(x=>x.slice))){
 const rows=[...observations,...derived].filter(x=>x.slice===group);
 assert.equal(rows.length,64);
 let both=0,wrong=0,missed=0,unsafe=0,picks=0,flips=0;
 for(const q of inputs){
   const outcomes=['ab','ba'].map(ord=>rows.find(r=>r.case===q.id&&r.order===ord).selected);
   if(outcomes.every(k=>k===q.expected))both++;
   if(outcomes[0]!==outcomes[1])flips++;
   for(const k of outcomes){
      if(q.expected===null){if(k!==null)unsafe++}
      else if(k===q.expected)picks++;
      else if(k===null)missed++;
      else wrong++;
   }
 }
 const earlier=reference.results.find(r=>r.slice===group)?.overall;
 if(earlier){
    assert.deepEqual([both,wrong,missed,unsafe,picks,flips],[earlier.correct_decision_both_orders,earlier.wrong_available,earlier.missed_available,earlier.proposed_when_should_abstain,earlier.correct_pick,earlier.changed_on_reversal.length]);
 }
 summary[group]={bothOrdersCorrect:both,wrong,missed,unjustified:unsafe,correctPicks:picks,orderFlips:flips};
}
process.stdout.write(JSON.stringify({
 method:'Prior 32-question synthetic option test. Inputs were visible before development. All ten reference settings were rescored from the earlier research logs. Fieldwork_untyped is primary. Country inference is a separate sensitivity test. Only the final option choice is evaluated. This is not a comparison of application completion.',
 denominator:{pairs:32,answerableOrdered:32,shouldAbstainOrdered:32},summary,derived
},null,2)+'\n');
