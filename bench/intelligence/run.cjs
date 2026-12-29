'use strict';
// Offline development study. No browser, outbound connections or external corpus.
// Keep the questionnaire and the raw outcomes together. Timing is a separate file.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {
  digest,root,frozen,source,model,policy,now,variant,field,card,vote,train,
  positives,prepare,evaluate,summarize
} = require('./lab.cjs');
const {
  profile,sessions,validation,validationControls,assessment,unseenKeys,controls,contexts
} = require('./cases.cjs');
const output = path.join(root,'results/intelligence');
const resultPath = path.join(output,'study.json');
const json = data => JSON.stringify(data,null,2)+'\n';
const hashFile = filename => digest(fs.readFileSync(path.join(__dirname,filename)));
const {attempts,memory} = train();
const tested = positives(assessment);
const seenLabels = new Set([...Object.values(sessions).flat(),...Object.values(validation).flat()].map(policy.norm));
assert.equal(tested.filter(({label}) => seenLabels.has(policy.norm(label))).length,0);
const controlRows = [
  ...Object.entries(controls).flatMap(([family,list]) => list.map(label => ({family,label}))),
  ...Object.entries(unseenKeys).flatMap(([name,list]) => list.map(label => ({family:'untaught-'+name,label})))
];
const contextRows = Object.values(sessions).flatMap(([label]) =>
  contexts.map(context => ({family:'context',label,context,tenant:'context-test'})));
const forceUnknown = items => items.map(item => ({...item,context:{...item.context,forceUnknown:true}}));
const validationRows = [
  ...positives(validation).map(r => ({...r,tenant:'validation-'+r.tenant})),
  ...validationControls.map(label => ({family:'validation-control',label,tenant:'validation-controls'}))
];
const prepared = prepare([...tested,...controlRows],memory);
const development = prepare(validationRows,memory);
const challenge = prepare(contextRows,memory);
const veto = prepare(forceUnknown([...controlRows,...contextRows]),memory);
const summarizeWith = (impl,items = prepared,examples = memory) =>
  evaluate(items,impl.fit(examples,profile,now).predict).summary;

const trainingCurve = [0,1,2,3].map(n => {
  const evidence = train(n).memory;
  return {sessions:n,examples:evidence.filter(x => x.ml).length,...summarizeWith(model,prepared,evidence)};
});
const calibration = [
  {neighbors:2,minimum:0.50,mean:0.70,margin:0.20},
  {neighbors:2,minimum:0.43,mean:0.57,margin:0.15},
  {neighbors:2,minimum:0.40,mean:0.50,margin:0.15},
  {neighbors:2,minimum:0.30,mean:0.45,margin:0.15}
].map(gate => ({gate,...summarizeWith(variant({gate}),development)}));
const selection = model.fit(memory,profile,now).predict;
const measured = evaluate(prepared,selection);
const group = (results,key) => Object.fromEntries([...new Set(results.map(key))].map(name =>
  [name,summarize(results.filter(row => key(row)===name))]));
const trainedFeatures = new Set(attempts.filter(x => x.taught)
  .map(x => field(x.label,'encoding',{kind:x.kind}).features.join('.')));
const byNovelty = group(measured.results.slice(0,tested.length),row => {
  const f = field(row.label,'check');
  return !f.features ? 'screenedOut' : trainedFeatures.has(f.features.join('.')) ? 'sameTokens' : 'newTokens';
});

// Re-label only URL examples to simulate a learner who consistently maps
// showcase links to their homepage instead. Also test inconsistent feedback.
function swap(key) {
  return key === 'website' ? 'portfolio' : key === 'portfolio' ? 'website' : key;
}
const webRows = tested.filter(r => swap(r.key) !== r.key);
const feedback = [0,1,2,3].map(n => {
  const changed = memory.map(entry => {
    if (swap(entry.link) === entry.link) return entry;
    const session = Number(entry.confirmedOn[0].split('-').at(-1));
    if (session >= n) return entry;
    return vote(field(entry.label,'training-'+session,{kind:'url'}),swap(entry.link),null,now);
  });
  const items = prepare(webRows,changed);
  const personalized = items.map(r => ({...r,key:swap(r.key)}));
  return {
    swappedSessions:n,
    underOriginalPreference:summarizeWith(model,items,changed),
    underSwappedPreference:summarizeWith(model,personalized,changed)
  };
});

// Supplementary stress test, designed after reviewing the first ablation.
// Can a user distinguish two destinations within one coarse concept?
const preferences = [
  ['Showcase URL','website','Please share your showcase link'],
  ['Work examples link','portfolio','Your work examples URL'],
  ['Professional profile link','website','Your professional profile URL'],
  ['Networking profile','linkedin','Your networking profile link']
];
const personalizedLedger = preferences.flatMap(([label,key]) => ['alpha','beta'].map(tenant =>
  vote(field(label,tenant,{kind:'url'}),key)));
const personalizedRows = prepare(preferences.map(([,key,label]) =>
  ({key,label,tenant:'gamma',family:'within-concept'})),personalizedLedger);
const ambiguity = Object.fromEntries([
  ['conceptAliasesOnly',variant({weights:[1,0,0]})],
  ['withoutCharacterTrigrams',variant({weights:[10/17,7/17,0]})],
  ['full',model]
].map(([name,impl]) => [name,evaluate(personalizedRows,impl.fit(personalizedLedger,profile,now).predict)]));

const ablation = {
  exact024:evaluate(prepared,f => f.source === 'saved' && f.link ? {key:f.link} : null).summary,
  noCrossSiteOptIn:summarizeWith(model,prepared,model.forget(memory)),
  wordsAndBigrams:summarizeWith(variant({weights:[0,1,0]})),
  characters:summarizeWith(variant({weights:[0,0,1]})),
  conceptAliasesOnly:summarizeWith(variant({weights:[1,0,0]})),
  withoutAliases:summarizeWith(variant({weights:[0,0.70,0.30]})),
  withoutIdf:summarizeWith(variant({noIdf:true})),
  withoutCharacterTrigrams:summarizeWith(variant({weights:[10/17,7/17,0]})),
  oneDocument:summarizeWith(variant({gate:{neighbors:1,minimum:0.43,mean:0.57,margin:0.15}})),
  full:measured.summary
};
const challenged = evaluate(challenge,selection);
const gateOnly = evaluate(veto,selection);
const report = {
  protocol:'Handwritten synthetic study, text queries, disjoint tenants, static 0.2.4 upstream policy. Review only.',
  comparator:frozen,
  sha256:{
    'extension/intelligence.js':digest(source),
    'cases.cjs':hashFile('cases.cjs'),'lab.cjs':hashFile('lab.cjs'),'run.cjs':hashFile('run.cjs')
  },
  training:attempts,
  validation:{calibration,...evaluate(development,selection)},
  trainingCurve,ablation,feedback,byNovelty,ambiguity,
  byKey:group(measured.results.filter(x => x.key),x => x.key),
  byControlFamily:group(measured.results.filter(x => !x.key),x => x.family),
  assessment:measured,
  contextStress:challenged,
  forcedUnknownStress:{
    summary:gateOnly.summary,
    screenedIn:gateOnly.results.filter(row => row.screened),
    falseSuggestions:gateOnly.results.filter(row => row.proposal)
  }
};
assert.deepEqual(measured.results,evaluate(prepared,model.fit([...memory].reverse(),profile,now).predict).results);
assert.equal(trainingCurve[0].correct+trainingCurve[1].correct,0);
assert.equal(ablation.noCrossSiteOptIn.correct,0);
assert.equal(challenged.summary.falseOnControls,0);
assert.equal(gateOnly.summary.falseOnControls,0);

function timings() {
  // Stress a full ledger with six independent confirmations per association,
  // all URL fields so the candidate loop never benefits from a type mismatch.
  const large = [];
  const links = memory.filter(row => row.ml?.kind === 'url');
  for (let i=0; i < 100; i++) {
    const example = links[i%links.length];
    let prior;
    for (let d=0; d < 6; d++) {
      const f = field(example.label,'stress-'+i,{kind:'url',documentId:'doc-'+i+'-'+d});
      prior = vote(f,example.link,prior,now);
    }
    large.push(prior);
  }
  const queries = links.map(({label}) => card(field(label,'latency',{kind:'url'})));
  const fitTimes = [],oneQuery = [],batch = [];
  let counter = 0;
  for (let i=-50; i < 400; i++) {
    const start = performance.now();
    const compiled = model.fit(large,profile,now);
    const built = performance.now();
    if (compiled.documents !== 600) throw Error('Invalid ledger saturation');
    counter += !!compiled.predict(queries[(i+60)%queries.length]);
    const predicted = performance.now();
    for (let j=0; j < 24; j++) counter += !!compiled.predict(queries[j%queries.length]);
    const done = performance.now();
    if (i >= 0) {
      fitTimes.push(built-start);
      oneQuery.push(predicted-built);
      batch.push(done-predicted);
    }
  }
  const quantiles = a => {
    a.sort((x,y) => x-y);
    const q = p => +a[Math.ceil(a.length*p)-1].toFixed(4);
    return {p50:q(0.50),p95:q(0.95),p99:q(0.99)};
  };
  return {
    protocol:'100 records, six active confirmations each. All URL examples, one query and a separate batch of 24 using a prefit model. 50 warmups, 400 measured iterations.',
    modelSha256:digest(source),node:process.version,platform:os.platform(),architecture:os.arch(),
    metadataBytes:Buffer.byteLength(JSON.stringify(large.map(row => row.ml))),
    proposalsIncludingWarmup:counter,
    fitMs:quantiles(fitTimes),singleQueryMs:quantiles(oneQuery),batch24Ms:quantiles(batch)
  };
}
console.table(trainingCurve);
console.table(ablation);
console.table(byNovelty);
console.log('Context and forced-unknown controls',challenged.summary,gateOnly.summary);
console.log('Swapped labels',feedback.map(x => [x.swappedSessions,x.underOriginalPreference.correct,x.underOriginalPreference.wrongOnPositives]));
if (process.argv.includes('--write')) {
  const time = timings();
  fs.mkdirSync(output,{recursive:true});
  fs.writeFileSync(resultPath,json(report));
  fs.writeFileSync(path.join(output,'timing.json'),json(time));
  console.log(time);
} else if (process.argv.includes('--verify')) {
  assert.equal(digest(fs.readFileSync(resultPath)),digest(json(report)));
  const time = JSON.parse(fs.readFileSync(path.join(output,'timing.json')));
  assert.equal(time.modelSha256,digest(source));
  console.log('PASS deterministic replay and timing-source identity');
} else if (process.argv.includes('--time')) console.log(timings());
