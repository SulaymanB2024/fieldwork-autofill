'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {profile,sessions} = require('./cases.cjs');
const root = path.resolve(__dirname,'../..');
const now = Date.parse('2026-12-15T12:00:00Z');
const digest = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const archive = path.join(root,'versions/0.2.4.zip');
const frozen = {};

// Keep eligibility and the exact-site comparator fixed, including after policy updates.
const baseline = vm.createContext({});
for (const [file,hash] of [
  ['policy.js','c1b4c7519214d45c5fc95d8b48ff3f1d8e3cf43c9e5b6ebcfe22b5d1f66b4ca4'],
  ['learning.js','9de36368a4e9b1e4c494a250ab8e04325c5152a58e6877ff2b2681fb50c289e2']
]) {
  const bytes = execFileSync('unzip',['-p',archive,'extension/'+file]);
  if (digest(bytes) !== hash) throw Error('The frozen comparator changed');
  frozen[file] = hash;
  vm.runInContext(bytes.toString(),baseline,{filename:'0.2.4/'+file});
}
const {FWPolicy:policy, FWLearn:learn} = baseline;
const source = fs.readFileSync(path.join(root,'extension/intelligence.js'),'utf8');
require(path.join(root,'extension/intelligence.js'));
const model = globalThis.FWIntelligence;

// Benchmark-only ablations replace exact source constants in a fresh Node context.
// There is no runtime knob in the browser build.
function variant({weights,gate,noIdf} = {}) {
  let src = source;
  function substitute(re, value) {
    if ((src.match(re) || []).length !== 1) throw Error('Review ablation against current code');
    src = src.replace(re,value);
  }
  if (weights) substitute(/^const weights = \[[^\]]+\];/gm,'const weights = '+JSON.stringify(weights)+';');
  if (gate) substitute(/^const gate = \{[^}]+\};/gm,'const gate = '+JSON.stringify(gate)+';');
  if (noIdf) substitute(/^  for \(const \[i,df\] of idf\) idf.set\(i,.*;$/gm,'  idf.clear();');
  const context = vm.createContext({});
  vm.runInContext(src,context,{filename:'ablation/intelligence.js'});
  return context.FWIntelligence;
}

function field(label,tenant,overrides = {},memory = []) {
  const {
    kind = 'text',group = '',section = '',id = 'answer',name = 'question',
    hint = '',autocomplete = '',title = '',description = '',placeholder = '',
    forceUnknown = false,documentId = 'doc-'+tenant
  } = overrides;
  const scope = 'https://'+tenant+'.example.invalid';
  const semantic = policy.norm(label);
  const data = {label,kind,section,group,hint,autocomplete};
  const classification = forceUnknown ? {key:'',policy:'unknown'} : policy.classify(data);
  const f = {
    ...data, ...classification, documentId,scope,semantic,
    memoryId:JSON.stringify([scope,semantic,group,kind,[]]),
    before:'', status:'review', source:'profile', options:[], value:'',
    e:{id,name,value:'',getAttribute(k) {
      return ({autocomplete,title,placeholder,'aria-describedby':description && 'details'})[k] || null;
    },getRootNode() {return {getElementById(){return {textContent:description}}};}}
  };
  const plan = learn.plan(f,profile,memory,now);
  f.learnable = forceUnknown ? Object.keys(profile) : plan.opts;
  f.features = model.features(f);
  if (plan.suggestion) {
    f.value = plan.suggestion;
    f.link = plan.link;
    f.source = 'saved';
  }
  return f;
}
function card(f) {
  // This is all the model can see when the panel renders, without DOM references.
  const {kind,policy,key,label,section,status,source,value,options,documentId,memoryId,learnable,features,link,scope} = f;
  return {kind,policy,key,label,section,status,source,value,options,documentId,memoryId,learnable,features,link,scope};
}
const kindFor = key => ['website','portfolio','github','linkedin'].includes(key) ? 'url' :
  ['email','schoolEmail'].includes(key) ? 'email' : key === 'phone' ? 'tel' : 'text';
function vote(field,key,prior,at = now,optIn = true,p = profile) {
  const f = card(field);
  const entry = learn.vote(f,p[key],key,false,prior,at);
  return optIn ? model.teach(entry,f,p,prior,at) : entry;
}
function train(n = 3) {
  const memory = [], attempts = [];
  for (let i=0; i < n; i++) {
    for (const [key,labels] of Object.entries(sessions)) {
      const f = field(labels[i],'training-'+i,{kind:kindFor(key)});
      const eligible = f.learnable.includes(key);
      const entry = eligible ? vote(f,key,null,now-(3-i)*86400000) : null;
      if (entry) memory.push(entry);
      attempts.push({session:i+1,label:f.label,key,kind:f.kind,
        policy:f.policy,eligible,taught:!!entry?.ml});
    }
  }
  return {memory,attempts};
}

function positives(cases) {
  return Object.entries(cases).flatMap(([key,labels]) => labels.map((label,i) =>
    ({key,label,family:'answerable',tenant:'test-'+i})));
}

function prepare(items,memory) {
  return items.map(item => {
    const f = field(item.label,item.tenant || 'controls',item.context,memory);
    return {...item,f:card(f),eligible:item.key ? f.learnable.includes(item.key) : !!f.learnable.length};
  });
}
function evaluate(items,classifier) {
  const results = items.map(({key,label,tenant,family,f,context,eligible}) => {
    const prediction = classifier(f);
    const proposed = prediction?.key || '';
    return {tenant:tenant || 'controls',family,label,key:key || null,context,
      policy:f.policy,eligible,screened:!!f.features,proposal:prediction || null,
      outcome:proposed ? (key === proposed ? 'correct' : 'wrong') : key ? 'abstained' : 'withheld'};
  });
  return {summary:summarize(results),results};
}
function summarize(results) {
  const count = predicate => results.filter(predicate).length;
  const positives = count(x => x.key);
  const correct = count(x => x.outcome === 'correct');
  const wrong = count(x => x.outcome === 'wrong');
  const eligible = count(x => x.eligible && x.key);
  const pct = (x,d) => d ? +(100*x/d).toFixed(2) : null;
  return {
    total:results.length,positives,upstreamEligible:eligible,correct,
    wrongOnPositives:count(x => x.key && x.outcome === 'wrong'),
    withheldOnPositives:count(x => x.outcome === 'abstained'),
    controls:results.length - positives,falseOnControls:count(x => !x.key && x.outcome === 'wrong'),
    correctPer100Eligible:pct(correct,eligible),correctPer100All:pct(correct,positives),
    precisionPct:pct(correct,correct+wrong)
  };
}

module.exports = {
  digest,root,frozen,source,model,policy,learn,now,variant,field,card,kindFor,
  vote,train,positives,prepare,evaluate,summarize
};
