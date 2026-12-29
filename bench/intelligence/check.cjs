'use strict';
const assert = require('node:assert/strict');
const {model,learn,field,card,vote,train,now} = require('./lab.cjs');
const {profile:p} = require('./cases.cjs');
const day = 86400000;
const query = (label = 'Please share your showcase link', o = {}) => card(field(label,'new-tenant',o));
const learned = (memory,at = now,profile = p) => model.fit(memory,profile,at);
const suggest = (memory,f = query(),at = now,profile = p) => learned(memory,at,profile).predict(f);
const confirm = (doc,prior,key = 'website',optIn = true,at = now) =>
  vote(field('Showcase URL','first-tenant',{kind:'url',documentId:doc}),key,prior,at,optIn);

const first = confirm('doc-1',null,'website',true,now-10*day);
const repeat = confirm('doc-1',first);
const second = confirm('doc-2',first);
const legacy = confirm('doc-2',confirm('doc-1',null,'website',false),'website',false);
assert.equal(suggest([]),null);
assert.equal(suggest([first]),null);
assert.equal(suggest([repeat]),null);
assert.equal(suggest([legacy]),null);
assert.equal(suggest([confirm('doc-3',legacy)]),null,'no retroactive consent');
assert.equal(suggest([confirm('doc-4',confirm('doc-3',legacy))]).key,'website');
assert.deepEqual(Object.keys(second.ml).sort(),['kind','until','v']);
assert.equal(JSON.stringify(second.ml).includes('website'),false);
const result = suggest([second]);
assert.equal(result.key,'website');
assert.equal(result.support,2);
assert.deepEqual(Object.keys(result).sort(),['key','score','support']);
assert.equal(suggest([second],query(undefined,{documentId:'doc-1'})),null);
assert.equal(suggest([second],query(),now+20*day),null,'first evidence expired independently');
assert.equal(suggest([second],query(),now+31*day),null);
assert.equal(suggest([second],query(),now,{...p,website:'https://changed.invalid'}),null);
assert.equal(suggest([second],query(),now,{...p,website:''}),null);
assert.equal(suggest(model.forget([second],{...p,website:'https://changed.invalid'})),null);
assert.equal(suggest(model.forget([second],{...p,city:'Seattle'})).key,'website');
assert.equal(suggest(model.forget([second])),null);
assert.equal(suggest(learn.revoke([second],new Set([second.id]))),null);
assert.equal(suggest([{...second,ml:{...second.ml,v:99}}]),null);
assert.equal(suggest([{...second,ml:{...second.ml,until:[now+day]}}]),null);
assert.equal(suggest([{...second,confirmedOn:['doc-1','doc-1']}]),null);
assert.equal(suggest([{...second,confirmedOn:['doc-1','']}]),null);

const corrected = confirm('doc-3',second,'portfolio');
assert.equal(suggest([corrected]),null,'one correction cannot transfer');
assert.equal(suggest([confirm('doc-4',corrected,'portfolio')]).key,'portfolio');
const rival = vote(field('Showcase URL','other-tenant'),'portfolio');
assert.equal(suggest([rival,second]),null,'one contradictory document must veto a close match');
assert.equal(suggest([second,rival]),null);
const singleDoc = ['Showcase link','Showcase URL','Your showcase'].map(label =>
  vote(field(label,'same-tenant',{documentId:'same-doc'}),'website'));
assert.equal(suggest(singleDoc),null,'different questions on a page are one vote');

// A proposal is a pure recommendation, even when repeated. It cannot change a
// policy, add evidence or promote FWLearn's explicit, exact autofill permission.
const f = query(), initial = JSON.stringify([second,f]);
const fitted = learned([second]);
for (let i=0; i < 10; i++) assert.deepEqual(fitted.predict(f),result);
assert.equal(JSON.stringify([second,f]),initial);
assert.equal(learn.plan(field('Showcase URL','first-tenant',{kind:'url'}),p,[second],now).verified,false);
assert.equal(learn.plan(field('Showcase URL','new-tenant',{kind:'url'}),p,[second],now).suggestion,undefined);
for (const change of [
  {value:'manual'}, {before:'manual'}, {status:'ready'}, {status:'preserved'}, {link:'website'},
  {source:'saved'}, {key:'family'}, {learnable:[]}, {learned:true}, {record:0}, {options:['Yes','No']},
  {policy:'manual'}, {policy:'suggest'}, {policy:'essay'}, {policy:'fact'}, {kind:'checkbox'},
  {kind:'tel'}, {kind:'password'}, {kind:'textarea'}, {features:[]}, {features:null},
  {documentId:''}, {section:'Guardian'}, {group:'Legal'}, {label:'Emergency contact showcase URL'}
]) assert.equal(fitted.predict({...f,...change}),null,JSON.stringify(change));

// Exercise the model gate separately from FWLearn and FWPolicy. A second safe
// name does not excuse a different subject in ARIA, a nearby heading or a hint.
for (const value of [
  'spouse','sister','relationship','disability','pronouns','signature','father','SSN','race',
  'referee','HR contact','manager','reference','guardian','resident status','salary','captcha',
  'legal','authorization','initials','diversity','referral','military','agreement','consent',
  'gender','government','privacy','ethnicity','religion','nationality','visa','friend','employee',
  'passport','sponsor','other applicant','other link','yes','no','if required','not yours',
  'LinkedIn','Git','cell #','contact number','current firm','Code profile','Birth date',
  'phone','unlisted alias','Nicolás','Riley','riley@example.invalid','https://example.invalid'
]) {
  const o = {forceUnknown:true};
  for (const label of [value+' showcase URL','Showcase URL / '+value,'Showcase URL and '+value]) {
    assert.equal(field(label,'test',o).features,null,label);
  }
  for (const key of ['section','group','hint','autocomplete','title','placeholder','description','name','id']) {
    assert.equal(field('Showcase URL','test',{...o,[key]:value}).features,null,key+' / '+value);
  }
}
const local = () => field('Showcase URL','test',{forceUnknown:true});
for (const e of [{disabled:true},{readOnly:true},{value:'edited'},{list:{}},{multiple:true},
  {labels:[{textContent:'Emergency contact showcase URL'}]},
  {parentElement:{querySelector:()=>({textContent:'Reference'})}}]) {
  const localField = local();
  Object.assign(localField.e,e);
  assert.equal(model.features(localField),null);
}
assert.equal(model.features({...local(),semantic:'legal name'}),null);
assert.equal(model.features({...local(),learnable:'website'}),null);
const personal = ['alpha','beta'].map(tenant => vote(field('Personal inbox',tenant),'email'));
assert.equal(suggest(personal,query('Personal inbox')).key,'email');
assert.equal(suggest(personal,query('Student inbox')),null,'same noun, different purpose');
const cold = train(1).memory;
for (const label of ['Cell #','Current firm','Git profile','Showcase URL']) {
  assert.equal(suggest(cold,query(label)),null,'a single training page cannot generalize');
}
console.log('PASS explicit opt-in, expiry, independent evidence, corrected keys, abstention and protected contexts');
