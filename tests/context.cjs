// Deliberately pair confusable labels with real applicant fields. Abstaining
// everywhere cannot pass this test.
const assert=require('node:assert/strict');
require('../extension/policy');
const {classify}=FWPolicy;
let count=0;
function manual(input){
  assert.equal(classify(input).policy,'manual',JSON.stringify(input));
  count++;
}
for(const label of [
  'City of birth','State of birth','Town of birth','Which city are you most excited about?',
  'City you want to work in','Where is your permanent address?','In which state do you permanently reside?',
  'Which of the listed locations do you live in?','State license number','State issuing authority',
  'What is your hometown city?', 'How do you pronounce your first name?', 'Phonetic last name',
  'Google Scholar URL or personal website','Github / Other Professional Sites',
  'Landlord phone','Professor email','Mother’s last name','Father’s email address',
  'Email of your instructor','Adviser first name','Office email','Employer telephone',
  'Company contact number','Interviewer mobile','Your roommate’s email'
])manual({label});
for(const label of [
  'Location (where you will be based while working)','Address during your internship',
  'Website/Other Link', 'Personal website and other relevant links',
  'What is your city and country of citizenship?', 'State and country of birth'
])manual({label,kind:'text'});
for(const section of [
  'Work experience','Employment history','Experience','Prior employment','Past role',
  'Current employer','Work history','Professor','Parent','Next of kin'
]){
  for(const label of ['First name','Last name','Full name','Phone','Email','Mobile number']){
    manual({section,label});
    manual({group:section,label});
  }
  manual({section,kind:'email',label:''});
  manual({section,autocomplete:'tel',label:''});
}
for(const [label,key] of [
  ['Email','email'],['First name','firstName'],['Last name','lastName'],['Family name','lastName'],
  ['Your mobile number','phone'],['Personal email','email'],['City of residence','city'],
  ['State','state'],['Street address','address'],['Current location','location'],
  ['LinkedIn','linkedin'],['Personal website','website'],['GitHub','github'],
]){
  for(const section of ['Employment application','Contact details','Personal information']){
    const got=classify({label,section});
    assert.equal(got.key,key,JSON.stringify({label,section,got}));
    count++;
  }
}
console.log('PASS',count,'applicant, contact and address ownership cases');
