'use strict';
const assert=require('node:assert/strict');
require('../extension/policy.js');
const {classify}=FWPolicy;
const cases=[
  ['Are you presently a registered student?', 'radio','student'],
  ['Work experience', 'number','yearsExperience',{hint:'Years of experience'}],
  ['CGPA','number','gpa'],
  ['Are you currently enrolled in a college or university? If yes, please provide the name of the institution and your field of study.', 'textarea','enrollmentAndField'],
  ['Start date year','number','startDate',{section:'Education'}],
  ['End date month','combo','endDate',{section:'Education'}],
  ['Please indicate the state in which you currently reside.','combo','state'],
  ['University, Department, PhD Program, Advisor Lab, and Expected Graduation Date', 'text',null],
  ['Current year of study and expected graduation date?', 'text',null],
  ['Links to your GitHub, portfolio, etc.', 'text',null],
  ['Personal site, GitHub, X, or other links','url',null],
  ['Portfolio, GitHub, project video or technical write-up (optional)','text',null],
  ['GPA on a 10-point scale', 'number',null],
  ['Work experience','number',null],
  ['Are you authorized to work in the United States?', 'radio',null],
  ['Do you require visa sponsorship?', 'select',null]
];
for(const [label,kind,key,extra={}] of cases){
  const q=classify({label,kind,...extra});
  if(key)assert.deepEqual([q.policy,q.key],['fact',key],label);
  else assert.notEqual(q.policy,'fact',label);
}
console.log('PASS '+cases.length+' academic, location and partial-answer checks');
for(const label of [
  'Please list the city and state/province that you are located in today.',
  'Please confirm your City and State',
  'Please list your current city and state of residence',
  'Town, province'
])assert.equal(classify({label,kind:'text'}).key,'cityAndState',label);
for(const label of [
  'Social URL or website','City and state of your previous employer','City, state and country',
  'Preferred city and state','City, state and ZIP code','City and state of the university',
  'City and state where you will work','City and state of your supervisor'
])assert.notEqual(classify({label,kind:'text'}).policy,'fact',label);
console.log('PASS combined geography and mixed URL review');
for(const [label,expected] of [
  ['What course did you/are you currently studying at university?', 'major'],
  ['What school are you currently attending / did you graduate from?', 'school'],
  ['Prénom préféré','preferredName'],
])assert.equal(classify({label,kind:'text'}).key,expected);
for(const label of [
  'How long have you been at your current address?',
  'What is your full permanent address (including city, state, and zip code)?',
  'Tell me about a side project you worked on recently. Please provide Github URL',
  'Please rank the following roles in order of preference: Mobile Engineer',
  'Mobile engineer or desktop engineer?',
  'Phone interview preferences'
])assert.notEqual(classify({label,kind:'textarea'}).policy,'fact',label);
assert.notEqual(classify({label:'Degree',kind:'text',section:'Doctoral program'}).policy,'fact');
console.log('PASS mixed, doctoral and narrative questions');
for(const kind of ['text','url']){
  assert.equal(classify({label:'Portfolio website',kind}).key,'portfolio');
  for(const label of ['Availability and location','Personal Website or Other Relevant Links','Portfolio website or GitHub']){
    assert.notEqual(classify({label,kind}).policy,'fact',label);
  }
}
console.log('PASS single portfolio field and mixed intent');
