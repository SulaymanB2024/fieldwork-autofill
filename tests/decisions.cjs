'use strict';
const assert=require('node:assert/strict');
require('../extension/policy');
const {classify,reviewChoice}=FWPolicy;
const yes={label:'Yes',value:'y'},no={label:'No',value:'n'};
const jobs=[
  'Will you require sponsorship to work in the United States?',
  'Are you legally authorized to work in Canada?',
  'Do you need visa sponsorship now or in the future?',
  'Are you willing to relocate to Boston?',
  'Would you be willing to relocate?'
];
let count=0;
function check(label,overrides,expected){
  const args={label,kind:'radio',required:true,options:[yes,no],...overrides};
  const q=classify(args);
  assert.equal(reviewChoice({...q,...args}),expected,JSON.stringify([args,q]));
  if(expected)assert.equal(q.policy,'manual');
  count++;
}
for(const prompt of jobs){
  for(const kind of ['radio','toggle','select']){
    check(prompt,{kind},true);
    check(prompt,{kind,options:[no,yes]},true);
  }
  for(const kind of ['text','combo','checkbox','file','radiogroup','password','textarea'])check(prompt,{kind},false);
  for(const options of [[yes],[yes,yes],[yes,no,{label:'Maybe',value:'m'}],[yes,{label:'No',value:'y'}],
        [{label:'Yes, I accept',value:'1'},no],[{label:'Yes',value:'1',disabled:true},no],[yes,{...no,value:''}]]){
    check(prompt,{options},false);
  }
  for(const group of ['Privacy agreement','Consent','Family members','Employment terms','Other questions about him'])
    check(prompt,{group},false);
  check(prompt,{section:'Disability disclosure'},false);
  check(prompt,{required:false},false);
  check(prompt,{policy:'fact'},false);
}
for(const label of [
  'I certify I am authorized to work in the EU.',
  'Do you agree to the sponsorship terms?',
  'Are you willing to relocate and share your contact information?',
  'Are you willing to relocate and acknowledge the policy?',
  'Can you confirm you need sponsorship?', 'Will you require sponsorship for family members?',
  'Will you not need sponsorship?', 'Do you have a work permit and agree to a background check?',
  'Can you work in the office as explained above?',
  'Are you willing to relocate unless you need medical accommodation?',
  'Do you need sponsorship? If yes, explain below.',
  'Are you willing to accept relocation assistance?',
  'Are you a protected veteran?', 'Do you consent to receive email?',
  'Can you relocate? '+ 'Additional context '.repeat(12)
])check(label,{},false);
console.log('PASS',count,'explicit, unselected answer shortcuts and excluded declarations');
