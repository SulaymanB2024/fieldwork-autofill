'use strict';
// Historical denominators only. No network, new employers, predictions or writes.
const fs = require('node:fs');
const path = require('node:path');
const {digest,root} = require('./lab.cjs');
const assert = require('node:assert/strict');
const bytes = fs.readFileSync(path.join(root,'results/fresh/study.json'));
const historical = JSON.parse(bytes);
const extra = new Set(historical.localized.map(x => x.page_id));
const cohort = historical.rows.filter(r => !extra.has(r.page_id));
const counts = historical.release.totals;
assert.equal(cohort.length,127);
assert.equal(cohort.reduce((n,r) => n+r.totals.known,0),1011);
const resume = cohort.filter(r => r.requiredGaps.some(g =>
  g.category === 'file' && /resume/i.test(g.label) && !/portfolio/i.test(g.label)));
const education = new Set([
  'school','student','degree','degreeLevel','major','gpa','expectedGraduation',
  'graduationMonth','graduationYear','studyStartMonth','studyStartYear'
]);
const misses = cohort.flatMap(r => r.knownByField.filter(f =>
  education.has(f.key) && f.status !== 'correct').map(f => ({page:r.page_id,field:f})));
const observed = misses.filter(x => x.field.status !== 'unobserved');
const datesAndGrades = observed.filter(({field:f}) =>
  f.status === 'blank' && ['graduationMonth','graduationYear','expectedGraduation','gpa'].includes(f.key));
const widget = f => f.combo ? 'combo' : f.uid.split('|')[0];
const median = ns => {
  const sorted = ns.sort((a,b) => a-b);
  return (sorted[Math.floor((ns.length-1)/2)]+sorted[Math.floor(ns.length/2)])/2;
};
const timing = [false,true].map(hasAcademicResponse => {
  const rows = cohort.filter(r => r.site === 'Greenhouse' && r.status === 'ran' &&
    Boolean(r.totals.educationResponses) === hasAcademicResponse);
  return {
    hasAcademicResponse,forms:rows.length,
    medianWorkerMs:median(rows.map(r => r.workerMs)),
    medianWriteMs:median(rows.map(r => r.timing.reduce((n,x) => n+x.writeMs,0)))
  };
});
const report = {
  source:'results/fresh/study.json',sha256:digest(bytes),
  cohort:'0.2.1, excluding the separately localized case. Descriptive counts only.',
  forms:cohort.length,known:counts.known,knownMisses:counts.known-counts.correct,
  uploads:{
    formsWithRequiredFile:counts.needs_file,formsWithStandaloneResumeLabel:resume.length,
    withOneRequiredFile:resume.filter(r => r.totals.required_file===1).length,
    withOnlyOneFileControl:resume.filter(r => r.totals.file===1).length,
    allMandatoryComplete:counts.wholeForm,
    requiredGapsOnlyResume:cohort.filter(r => r.totals.exceptResume && !r.totals.wholeForm).map(r => r.page_id),
    upperBoundIfEveryResumeSucceeded:counts.exceptResume
  },
  education:{
    misses:misses.length,observedMisses:observed.length,
    observedRequiredMisses:observed.filter(x=>x.field.required).length,
    affectedObservedForms:new Set(observed.map(x=>x.page)).size,
    gpaOrGraduationBlank:datesAndGrades.length,
    gpaOrGraduationRequiredBlank:datesAndGrades.filter(x=>x.field.required).length,
    blankByWidget:Object.fromEntries(['combo','radio','select-one','text'].map(type =>
      [type,datesAndGrades.filter(x => widget(x.field)===type).length])),
    validGreenhouseTiming:timing
  },
  distinctManualWork:{
    mandatoryReviewItems:counts.required_review,formsWithMandatoryReview:counts.needs_review,
    mandatoryWritingItems:counts.required_essay,formsWithMandatoryWriting:counts.needs_essay
  }
};
const target = path.join(root,'results/intelligence/opportunities.json');
const text = JSON.stringify(report,null,2)+'\n';
if (process.argv.includes('--write')) fs.writeFileSync(target,text);
else assert.equal(fs.readFileSync(target,'utf8'),text);
console.log(text);
