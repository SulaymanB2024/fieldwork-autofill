'use strict';
// Reuse only historical 0.2.1 question labels. Option lists and live control
// states are unavailable, so this cannot prove that any picker would commit.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const digest = b => createHash('sha256').update(b).digest('hex');
const root = path.resolve(__dirname,'../..');
const bytes = fs.readFileSync(path.join(root,'results/fresh/study.json'));
const data = JSON.parse(bytes);
const excluded = new Set(data.localized.map(x => x.page_id));
const cohort = data.rows.filter(x => !excluded.has(x.page_id));
assert.equal(cohort.length,127);
const prior = execFileSync('unzip',['-p',path.join(root,'versions/0.2.4.zip'),'extension/policy.js']);
assert.equal(digest(prior),'c1b4c7519214d45c5fc95d8b48ff3f1d8e3cf43c9e5b6ebcfe22b5d1f66b4ca4');
const academic = fs.readFileSync(path.join(root,'extension/academic.js'));
const runtime = vm.createContext({});
vm.runInContext(prior.toString(),runtime);
vm.runInContext(academic.toString(),runtime);
const {FWPolicy,FWAcademic} = runtime;
const keys = {
  student:['student'],school:['school'],degreeLevel:['degree','degreeLevel'],
  degree:['degree'],major:['major'],gpa:['gpa'],
  expectedGraduation:['endDate'],graduationMonth:['endDate'],graduationYear:['endDate'],
  studyStartMonth:['startDate'],studyStartYear:['startDate']
};
// Representative facts backed by the historical issue key. No GPA denominator
// is present in that report. No specific degree or enrollment specialization
// can be inferred from the broad level.
const profile = {
  student:true,degreeLevel:"Bachelor's",expectedGraduation:'2028-05',
  education:[{school:'Boston University',degree:"Bachelor's",major:'Computer Science',
    gpa:'3.8',startDate:'2024-09',endDate:'2028-05'}]
};
const items = [];
for (const form of cohort) {
  for (const item of form.knownByField) {
    if (!Object.hasOwn(keys,item.key)) continue;
    const [type,...parts] = item.uid.split('|');
    const label = parts.join('|').replace(/#\d+$/,'');
    const kind = item.combo ? 'combo' : type==='select-one' ? 'select' : type;
    const section = /^(?:start|end) date (?:year|month)$/i.test(label) ? 'Education' : '';
    const input = {label,kind,section};
    const base = FWPolicy.classify(input);
    const q = FWAcademic.classify(input,base) || base;
    const resolved = FWAcademic.resolve({...input,...q},profile);
    const compatible = result => result.policy==='fact' && keys[item.key].includes(result.key);
    items.push({
      page:form.page_id,key:item.key,label,kind,section,required:item.required,observed:item.status,
      priorKey:base.key,priorTypeMatch:compatible(base),
      resolvedKey:q.key,revisedTypeMatch:compatible(q),
      route:resolved ? (resolved.value ? 'fact' : 'review') : q.policy==='fact' ? 'defer' : 'review',
      reason:resolved?.reason || q.reason || '',
      requiresChoice:['combo','radio','toggle','select','checkbox'].includes(kind)
    });
  }
}

const count = (list,pred) => list.filter(pred).length;
function summarize(list) {
  const value = x => x.revisedTypeMatch && x.route==='fact';
  return {
    fields:list.length,required:count(list,x=>x.required),
    priorTypeMatch:count(list,x=>x.priorTypeMatch),
    revisedTypeMatch:count(list,x=>x.revisedTypeMatch),
    newlyTyped:count(list,x=>!x.priorTypeMatch && x.revisedTypeMatch),
    withheldPriorMatch:count(list,x=>x.priorTypeMatch && !x.revisedTypeMatch),
    explicitValueCandidate:count(list,value),
    needsOptionList:count(list,x=>value(x) && x.requiresChoice),
    existingRecordPath:count(list,x=>x.route==='defer' && x.revisedTypeMatch)
  };
}
const past = items.filter(x=>x.observed!=='unobserved');
const misses = past.filter(x=>x.observed!=='correct');
const blank = misses.filter(x=>x.observed==='blank');
const important = blank.filter(x=>['expectedGraduation','graduationYear','graduationMonth','gpa'].includes(x.key));
assert.equal(important.length,17);
const summary = {
  all:summarize(items),observed:summarize(past),
  previouslyCorrect:summarize(past.filter(x=>x.observed==='correct')),
  misses:summarize(misses),blanks:summarize(blank),gpaOrGraduationBlanks:summarize(important)
};

// Some historical mandatory review labels look academic but ask for eligibility,
// dates in a particular window, or an explicit program qualification. There are
// no original control types for these rows. Examine a hypothetical text control.
const manual = cohort.flatMap(form => form.requiredGaps.filter(g => g.category==='review')
  .map(g => ({page:form.page_id,label:g.label})));
const academicReview = manual.filter(r => /\b(academic|school|degree|education|college|student|university|study|enrolled|graduat\w*|gpa)\b/i.test(r.label));
const proposals = academicReview.flatMap(({page,label}) => {
  const input = {kind:'text',label};
  const q = FWAcademic.classify(input,FWPolicy.classify(input));
  const resolved = q && FWAcademic.resolve({...input,...q},profile);
  return resolved?.value ? [{page,label,key:q.key}] : [];
});
const report = {
  design:'Static historical label replay. No site requests or DOM writes. Type matches and offered values do not imply valid choices.',
  sources:{priorPolicy:digest(prior),academic:digest(academic),study:digest(bytes),script:digest(fs.readFileSync(__filename))},
  cohort:cohort.length,summary,manual:{total:manual.length,academicLabels:academicReview.length,proposals},items
};
console.table(summary);
console.log(report.manual);
console.log('Previously matched now withheld',items.filter(x => x.priorTypeMatch && !x.revisedTypeMatch).map(x=>[x.page,x.label]));
console.log('Newly typed',items.filter(x=>!x.priorTypeMatch && x.revisedTypeMatch).map(x=>[x.page,x.label]));
const target = path.join(root,'results/academic/history.json');
const text = JSON.stringify(report,null,2)+'\n';
if (process.argv.includes('--write')) fs.writeFileSync(target,text);
else if (process.argv.includes('--verify')) assert.equal(fs.readFileSync(target,'utf8'),text);
