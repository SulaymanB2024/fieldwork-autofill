'use strict';
const assert=require('node:assert/strict');
require('../../extension/policy.js');
const {classify}=FWPolicy;
let refused=0,accepted=0;
for(const key of ['Dentist','Dietitian','Therapist','Coach','Neighbour','Accountant','Tutor','Academic adviser','Co-founder','Photographer','Athletic director','Team captain','Teacher','Landlord','Parent','Mentor']){
  for(const [field,kind] of [['email','email'],['phone number','tel'],['city','text'],['first name','text'],['last name','text']]){
    const label=key+' '+field;
    assert.notEqual(classify({label,kind,autocomplete:kind}).policy,'fact',label);
    refused++;
  }
}
for(const owner of ['Spouse','Client','Applicant’s partner','Classmate','Neighbour','Roommate','Friend','Instructor','Applicant’s client','Manager','Parent','Agent']){
  for(const field of ['first name','last name','middle name','preferred name','full name']){
    for(const suffix of ["'s ",'’s ']){
      const label=owner+suffix+field;
      assert.notEqual(classify({label,kind:'text'}).policy,'fact',label);
      refused++;
    }
  }
}
for(const label of ['Dream city','Ideal location','Preferred country for work','Office state','City of your dream job','Your favorite city','City of your birth','Client email','Secondary recruiter telephone']){
  assert.notEqual(classify({label,kind:'text'}).policy,'fact',label);
  refused++;
}
for(const section of ['Work experience','Work history','Employment history','Former employer','Current job','Second most recent position','Prior position','Job before your current one','Employment before current role','Fifth most recent position','3rd most recent role','Position after college']){
  for(const label of ['Name','First name','Last name','Email','Phone']){
    assert.notEqual(classify({label,section,kind:'text'}).policy,'fact',section+' '+label);
    refused++;
  }
}
for(const [label,key] of [
  ['Email address','email'],['E-mail','email'],['Your email','email'],['Personal Email','email'],
  ['Preferred email','email'],['Provide your university email address','schoolEmail'],
  ['Best phone number to reach you','phone'],['Mobile phone','phone'],['Phone number','phone'],
  ['Contact number','phone'],['Preferred email address','email'],['Email for correspondence','email'],
  ["Student's email",'email'],['Student’s phone number','phone'],['Student email','schoolEmail'],
  ["Applicant's first name",'firstName'],['Candidate’s last name','lastName'],['Legal full name','fullName'],
  ['Given name(s)','firstName'],['Family name','lastName'],['Your legal first name','firstName'],
  ['Your current city','city'],['What city do you live in?','city'],['City of residence','city'],
  ['Country of residence','country'],['Current location','location'],['State of residence','state'],
  ['Correo electrónico','email'],['Teléfono','phone'],['Courriel','email']
]){
  const c=classify({label,kind:'text'});
  assert.equal(c.key,key,JSON.stringify([label,c]));
  accepted++;
}
console.log('PASS',refused,'other contacts and workplaces,',accepted,'personal fields');
