'use strict';
const assert=require('node:assert/strict');
require('../extension/policy.js');
require('../extension/student.js');
const now=new Date('2027-02-21T00:00:00Z');
const p={student:true,degreeLevel:"Bachelor's",expectedGraduation:'2028-05',education:[
  {school:'Example University',degree:'Bachelor of Science',major:'Computer Science',startDate:'2024-09',endDate:'2028-05'}
]};
const cases=[
  ['Are you currently pursuing a degree in Computer Science, Computer Engineering, or a related field?','Yes'],
  ['Are you majoring in Computer Science?', 'Yes'],
  ['Are you majoring in computer science or engineering?', 'Yes'],
  ['Are you currently pursuing a PhD?', 'No'],
  ['Are you currently enrolled in a Ph.D. program?', 'No'],
  ['Are you currently enrolled in a PhD program in the U.S.?', 'No'],
  ['Are you currently pursuing a graduate degree?', 'No'],
  ['Are you currently pursuing an undergraduate degree?', 'Yes'],
  ['Are you currently pursuing a bachelor’s degree?', 'Yes'],
  ['Are you currently enrolled in higher education?', 'Yes'],
  ['Will you be graduating in 2028?', 'Yes'],
  ['Do you expect to graduate in 2027?', 'No'],
  ['Is your anticipated graduation year 2028?', 'Yes'],
  ['Degree Status - Please identify your highest degree received or the highest degree currently in progress.',"Bachelor's"],
];
const label=(text,kind='toggle',extra={})=>({label:text,kind,...extra});
const solve=(q,profile=p,t=now)=>FWStudent.answer(FWStudent.inspect(q)||{},profile,t)?.value||'';
let count=0;
for(const [name,answer] of cases){
  for(const kind of ['radio','toggle','text','select','combo']){
    assert.equal(solve(label(name,kind)),answer,name);count++;
  }
  for(const extra of [{group:'Parent'},{hint:'advisor contact'},{section:'Legal attestation'}]){
    assert.equal(solve(label(name,'text',extra)),'',name);count++;
  }
  for(const q of [label(name,'password'),label(name+' If yes, please explain'),label(name,'checkbox')]){
    assert.equal(solve(q),'',name);count++;
  }
}
const ambiguous=[
  'Are you currently enrolled in a degree program at a registered college or university?',
  'Are you currently pursuing a degree in Chemistry, Physics, or a related field?',
  'Are you currently pursuing a degree in Computer Science and graduating in 2027?',
  'Are you currently pursuing a degree in Computer Science with a 3.5 minimum GPA?',
  'Are you pursuing a degree in Art or a related field?',
  'Are you studying Marketing or Communications, including a summer course?',
  'Are you currently pursuing a full-time degree in the United Kingdom?',
  'Are you currently pursuing a bachelor’s degree in the US?',
  'Are you NOT currently pursuing a graduate degree?',
  'Are you pursuing a graduate degree or a PhD in 2027?',
  'Are you eligible for a student visa in 2028?',
  'Will you be graduating by 2028 and returning to school?',
  'I certify that I am a student',
  'Graduation Semester','Expected graduation term','Have you signed a non-compete agreement?',
  'Do you plan to return to school after the internship?',
  'Are you available for an internship starting in May 2028?',
  'Are you currently attending a college or university in the United States or Canada?',
];
for(const q of ambiguous){assert.equal(solve(label(q)),'',q);count++}
const year=label('Will you be graduating in 2028?');
for(const patch of [
  {education:[]},{education:[...p.education,...p.education]}, {student:false},
  {expectedGraduation:'2029-02'}, {degreeLevel:"Master's"},{student:true,education:[{startDate:'2040-05'}]},
  {education:[{startDate:'2029-06',endDate:'2028-05'}]}, {expectedGraduation:'2028-13'},
]){
  assert.equal(solve(year,{...p,...patch}),'');count++;
}
assert.equal(solve(year,{...p,student:undefined}),'Yes');
assert.equal(solve(year,p,new Date('2030-01-01')),'');
const minimal={expectedGraduation:'2028-05'};
for(const [text,expected] of [
  ['Do you expect to graduate in 2028?', 'Yes'],
  ['Is your expected graduation year 2028?', 'Yes'],
  ['Is your anticipated graduation year 2029?', 'No'],
  ['Will you be graduating in 2028?', ''],
  ['Do you plan to graduate in 2028?', ''],
  ['Do you expect to graduate by 2028?', ''],
  ['Will you complete your degree before July 2028?', ''],
  ['Are you currently enrolled?', ''],
  ['Are you a student?', ''],
  ['Do you expect to graduate in 2028 and not need sponsorship?', ''],
  ['Is your anticipated graduation year 2028 or later?', ''],
]){
  assert.equal(solve(label(text),minimal),expected,text);count++;
}
const comparison=label('Do you expect to graduate in 2028?');
assert.equal(solve(comparison,{...minimal,education:[]},new Date(2028,4,31)),'Yes');
assert.equal(solve(comparison,minimal,new Date(2028,5,1)),'');
for(const patch of [{student:false},{student:'No'},{education:[null]},{education:{}},
  {expectedGraduation:'2028-13'},{expectedGraduation:'2028-00'},{expectedGraduation:'2028'},
  {education:[{school:'Example',endDate:'2029-05'}]}]){
  assert.equal(solve(comparison,{...minimal,...patch}),'');count++;
}
assert.equal(solve(label('Are you a student?'),{student:false}),'No');
assert.equal(solve(label('Graduation semester','text'),{...p,education:[{...p.education[0],graduationTerm:'Spring 2028'}]}),'Spring 2028');
assert.equal(solve(label('Graduation semester','text'),{...p,education:[{...p.education[0],graduationTerm:'Spring 2030'}]}),'');
assert.equal(solve(label('Are you currently attending a college or university in the United States or Canada?'),
  {...p,education:[{...p.education[0],schoolCountry:'Canada'}]}),'Yes');
assert.equal(solve(label('Are you currently attending a college or university in the United States or Canada?'),
  {...p,country:'United States'}),'');
console.log('PASS',count+7,'date, course, campus and program decisions');
