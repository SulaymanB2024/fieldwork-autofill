const assert = require('node:assert/strict');
require('../extension/policy');
const {classify,choose}=FWPolicy;
for(const [label,key] of Object.entries({
 'First Name':'firstName','Your last name':'lastName','Family name':'lastName','Preferred full name':'preferredFullName',
 'Middle name':'middleName','Full name':'fullName','Re-enter your email address':'email',
 'Personal Email':'email','Town':'city','Province':'state','Postal code':'postalCode',
 'Zip code':'postalCode','Employer name':'company','Current company':'company',
 'Current location':'location','Current job title':'jobTitle','Graduation year':'endDate',
 'School or University':'school','LinkedIn Profile':'linkedin','Portfolio URL':'portfolio','Field of study':'major'
}))assert.equal(classify({label}).key,key,label);
for(const label of ['Email of the person who referred you','Former supervisor phone number','Where is your company based?',
 'Employer headcount','Email verification code','Additional email','Where is your employer located?',
 'Which location are you applying for?', 'What is your country of citizenship?', 'Job location',
 'University website','School email','Business email','I certify my email is correct','Personal signature',
 'Do you have authorization to work here?','Employer street address','Family contact email',
 'Number of employees at the company','Would you like to receive an email?','Willing to relocate to this city?'])
  assert.notEqual(classify({label}).policy,'fact',label);
assert.equal(classify({label:'Has a family member ever worked here?'}).policy,'suggest');
assert.notEqual(classify({label:'Can you certify you have no relatives employed here?'}).policy,'suggest');
for(const [input,key,options,expected] of [
 ['York','city',['York','York'],null],
 ['Georgia','country',['Georgia, U.S.','South Georgia'],null],
 ['United States','country',['United States +1','Canada +1'],'United States +1'],
 ['California','state',['CT','CA'],'CA'],['CA','state',['California','CA'],null],
 ['C++','skill',['C','C++'],'C++'],['Java','skill',['JavaScript','Python'],null],
 ['03','month',['Mar','June'],'Mar']]){
 for(const order of [options,options.slice().reverse()]){
   assert.equal(choose(order.map((label,i)=>({label,value:String(i)})),input,key)?.label??null,expected);
 }
}
console.log('PASS identity, employer context, sensitive fields, negatives and choice permutations');
for(const [label,key] of Object.entries({
  'Who is your current or previous employer?':'company','Name of your present employer':'company',
  'What is your current or previous job title?':'jobTitle','Your current position title':'jobTitle',
  'Please select the country where you currently reside.':'country','Country in which you presently reside':'country',
  'What city and state are you living in right now?':'cityAndState','Where are you based today (city, state)?':'cityAndState',
}))assert.equal(classify({label,kind:'text'}).key,key,label);
for(const label of ['Who was your employer before your most recent one?',"What is your recommender's current job title?",
  'Country where your university is located','Which city does your emergency contact live in?',
  'City and state of your previous residence','Which city and state would you like to work in?','State where you were born'])
  assert.notEqual(classify({label}).policy,'fact',label);
for(const context of [{section:'Emergency contact'},{group:'Reference'}])
  assert.notEqual(classify({label:'Country in which you presently reside',...context}).policy,'fact',context.section||context.group);
console.log('PASS plain full-sentence questions and their scoped negatives');
