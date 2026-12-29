'use strict';
const assert = require('node:assert/strict');
require('../extension/policy.js');
require(process.env.FIELDWORK_EDUCATION || '../extension/education.js');
const { resolve }=FWEdu;
for(const [kind,values,requested,expected] of [
  ['school',['Boston University','University of Massachusetts Boston'],'Boston University','Boston University'],
  ['school',['University of Massachusetts Boston','Boston College'],'Boston University',null],
  ['school',['Boston University','Boston University'],'Boston University',null],
  ['school',['Boston University School of Law','Boston University School of Medicine'],'Boston University',null],
  ['degree',["Bachelor’s Degree","Master’s Degree"],'Bachelor of Science',"Bachelor’s Degree"],
  ['degree',['Bachelor of Arts','Bachelor of Science'],'Bachelor',null],
  ['degree',['Doctor of Philosophy (Ph.D.)','Doctor of Medicine (M.D.)'],'PhD','Doctor of Philosophy (Ph.D.)'],
  ['degree',["Associate's Degree","Master's Degree"],'BS',null],
  ['discipline',['Computer Engineering','Computer Science'],'Computer Science','Computer Science'],
  ['discipline',['Computer Engineering','Computer Science'],'Engineering',null],
  ['discipline',['Other','Discipline Unknown'],'Other',null],
]){
 for(const labels of [values,values.slice().reverse()]){
   const i=resolve(labels,requested,kind);
   assert.equal(i===-1?null:labels[i],expected,'Mismatch for '+requested+' in '+labels);
 }
}
console.log('PASS 22 exact and ambiguous education decisions across option permutations');
