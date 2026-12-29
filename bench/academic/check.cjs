'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const root = path.resolve(__dirname,'../..');
require(path.join(root,'extension/policy.js'));
require(path.join(root,'extension/academic.js'));
const profile = {
  expectedGraduation:'2028-05', student:true, degreeLevel:"Bachelor's",
  education:[{school:'Example University',degree:'Bachelor of Science',major:'Computer Science',
    gpa:'3.80/4.0',endDate:'2028-05'}]
};
const record = patch => ({...profile,education:[{...profile.education[0],...patch}]});
const past = {...profile,student:false};
const options = labels => labels.map((label,i) => typeof label==='string' ? {label,value:'item-'+i} : label);
const results = [];

function check(label,kind,expected,args = {}) {
  const {choices,profile:p = profile,now=new Date(2026,11,29),...extra} = args;
  const input = {label,kind,...extra};
  const base = FWPolicy.classify(input);
  const assigned = FWAcademic.classify(input,base);
  const f = {...input,...(assigned||base)};
  const resolved = FWAcademic.resolve(f,p,now);
  if (resolved) f.academic = resolved;
  const views = choices ? [options(choices),options(choices).reverse()] : [null];
  for (const [i,list] of views.entries()) {
    const offered = resolved?.value || '';
    const selected = list ? FWAcademic.choose(list,offered,f.key,f) : null;
    if (selected) assert(list.includes(selected),'must return the original visible option object');
    const actual = f.policy!=='fact' ? null : !assigned ? 'delegated '+f.key :
      list ? selected?.label || null : offered || null;
    const result = {label,kind,asOf:[now.getFullYear(),now.getMonth()+1],choices,reverse:!!i,baseKey:base.key,key:f.key,expected,actual,reason:resolved?.reason || f.reason || ''};
    results.push(result);
    if (actual!==expected) console.error(JSON.stringify(result));
  }
}

// Direct answers test format, scope, protected contexts and current enrollment.
for (const [label,kind,expected,args] of [
  ['When is your anticipated degree completion date?','text','2028-05'],
  ['When are you expected to complete your studies?', 'text','2028-05'],
  ['When will you complete your studies?', 'text','2028-05'],
  ['Graduation month/year (or expected)', 'text','2028-05'],
  ['Please provide your university email address.', 'email','delegated schoolEmail'],
  ['What is your current university email address?', 'text','delegated schoolEmail'],
  ['Please provide your university email address.', 'text',null,{group:'Reference'}],
  ['When are you expected to complete your studies abroad?', 'text',null],
  ['Expected graduation timeline', 'text',null],
  ['Graduation date range', 'text',null],
  ['Expected degree completion year','number','2028'],
  ['When do you expect to graduate?','month','2028-05'],
  ['When are you graduating? Please list the full month and year (e.g. December 2027).','text','May 2028'],
  ['When do you expect to complete your current degree program? Please provide your expected graduation month and year (MM/YYYY).','textarea','05/2028'],
  ['Graduation month and year (MM/YYYY)','text','05/2028'],
  ['Expected graduation date','text','05-2028',{placeholder:'MM-YYYY'}],
  ['Expected graduation date','text','202805',{placeholder:'YYYYMM'}],
  ['Expected graduation date','text','052028',{placeholder:'MMYYYY'}],
  ['Expected graduation date','text','2028',{placeholder:'YYYY'}],
  ['Expected graduation date (YYYY)','text','2028',{profile:{expectedGraduation:'2028'}}],
  ['Expected graduation date','text',null,{placeholder:'MMDDYYYY'}],
  ['Expected graduation date','text',null,{placeholder:'YYYY/MM/DD'}],
  ['Expected graduation month and year','text',null,{placeholder:'YYYY'}],
  ['Graduation month','text',null,{placeholder:'YYYYMM'}],
  ['Graduation year','text',null,{placeholder:'YYYYMM'}],
  ['Graduation year','text',null,{placeholder:'MMDDYY'}],
  ['Expected graduation date','text',null,{e:{className:'datePicker'}}],
  ['Expected graduation date','combo',null,{e:{type:'date'}}],
  ['Expected graduation date','text',null,{e:{placeholder:'YYYY',title:'MM/YYYY'}}],
  ['Expected graduation date','text',null,{e:{title:'Include the day'}}],
  ['Expected graduation date','text','2028-05',{e:{className:'candidate_personal'}}],
  ['Expected graduation date','text','2028-05',{profile:{expectedGraduation:'2028-05'}}],
  ['Expected graduation date','text','2028-01',{profile:{expectedGraduation:'2028-01'}}],
  ['Expected graduation date','text','2028-03',{profile:{expectedGraduation:'2028-03'}}],
  ['Expected graduation date','text','2028-12',{profile:{expectedGraduation:'2028-12'}}],
  ['Graduation year','number','2028',{profile:{expectedGraduation:'2028'}}],
  ['Please select your graduation month','text','05'],
  ['Graduation date','text',null,{profile:{expectedGraduation:'2028'}}],
  ['Graduation date','text',null,{profile:{expectedGraduation:'2028-14'}}],
  ['Graduation date','text',null,{profile:record({endDate:'2027-12'})}],
  ['Graduation date','text',null,{placeholder:'MM/DD/YYYY'}],
  ['Graduation date (MM/YYYY)','text',null,{placeholder:'YYYY/MM'}],
  ['Graduation year','text',null,{placeholder:'MM/YYYY'}],
  ['Graduation month','text',null,{placeholder:'YYYY'}],
  ['Graduation date','date',null],
  ['Expected graduation date','number',null],
  ['What year did you graduate?','text',null],
  ['What year did you graduate?','text',null,{profile:past}],
  ['What year did you graduate?','text',null,{profile:past,now:new Date(2028,4,15)}],
  ['What year did you graduate?','text','2028',{profile:past,now:new Date(2028,5,1)}],
  ['What university do you currently attend?','text',null,{now:new Date(2028,5,1)}],
  ['Are you a current student?','text',null,{now:new Date(2028,5,1)}],
  ['Are you a current student?','text',null,{profile:record({startDate:'2027-01'})}],
  ['Degree level','text',null,{profile:record({degree:'Certificate in Data Science'})}],
  ['What year are you expected to graduate?','textarea','2028'],
  ['What is your current overall GPA?','text','3.80'],
  ['CGPA','number','3.80'],
  ['GPA (Undergraduate)','text','3.80'],
  ['GPA (Undergraduate)','text',null,{profile:record({degree:'Master of Science'})}],
  ['GPA on a 4.0 scale','number','3.80'],
  ['GPA on a 10-point scale','number',null],
  ['GPA on a 10-point scale','number','8.7',{profile:record({gpa:'8.7/10'})}],
  ['GPA','number',null,{e:{max:'10'}}],
  ['GPA','text',null,{placeholder:'Enter GPA out of 10'}],
  ['GPA','text',null,{placeholder:'Enter major GPA'}],
  ['GPA out of 4.0','text',null,{profile:record({gpa:'3.8'})}],
  ['GPA out of 4.0','text','3.8',{profile:record({gpa:'3.8',gpaScale:'4.0'})}],
  ['GPA','text',null,{profile:record({gpa:'4.1/4.0'})}],
  ['GPA','text',null,{profile:record({gpa:'3.8/4.0',gpaScale:'5'})}],
  ['GPA','text',null,{profile:record({gpa:'3,8'})}],
  ['GPA','text','0',{profile:record({gpa:0})}],
  ['What is your current GPA?','textarea',null,{profile:past}],
  ['What is your GPA?','textarea','3.80',{profile:past}],
  ['Which university/college do you attend?','text','Example University'],
  ['What school do you currently attend?','text','Example University'],
  ['What university are you currently studying at or have most recently graduated from?','text','Example University'],
  ['Please re-confirm the university you currently attend','text','Example University'],
  ['What university are you currently attending?','text',null,{profile:past}],
  ['University/School','text','Example University'],
  ['Major / Field of Study','text','Computer Science'],
  ['Major or field of study','text','Computer Science'],
  ['Field of study or major','text','Computer Science'],
  ['Major or minor','text',null],
  ['What course did you/are you currently studying at university?','text','Computer Science'],
  ['What is your current level of study?','text',"Bachelor's"],
  ['What degree are you pursuing?','text',"Bachelor's"],
  ['What degree are you pursuing?','text',null,{profile:past}],
  ['Degree','text','Bachelor of Science'],
  ['Degree level','text',null,{profile:record({degree:'Master of Arts'})}],
  ['Major','text',null,{row:-1}],
  ['School','text',null,{collection:'experience'}],
  ['School','text',null,{profile:{education:[{school:'A'},{school:'B'}]},record:{school:'A'}}],
  ['School','text','B',{profile:{education:[{school:'A'},{school:'B'}]},record:{school:'B'},row:1,e:{id:'school--1'}}],
  ['School','text',null,{profile:record({school:'Other'})}],
  ['Are you currently enrolled in a college or university?','text','Yes'],
  ['Are you presently a registered student?','text','No',{profile:past}],
  ['Current student','text',null,{profile:{student:'unknown'}}],
  ['Enrollment status','checkbox',null],
  ['Degree','text',null,{section:'Doctoral program'}],
  ['Graduation month','text',null,{section:'Emergency contact'}],
  ['Degree','text',null,{group:'Partner details'}],
  ['Current student','text',null,{hint:'workAuthorization'}],
  ['School','text',null,{autocomplete:'one-time-code'}]
]) check(label,kind,expected,args);

for (const label of [
  'When is your anticipated degree conferral date?', 'Degree date', 'Degree dates',
  'Official graduation date as shown on your diploma', 'Date degree was awarded',
  'Degree start date', 'Year you entered your degree', 'Degree start and end dates',
  'Expected graduation date and major', 'Current year of study and expected graduation date?',
  'GPA and degree', 'Email & GPA', 'Major and phone', 'University employer address',
  'Do you certify that your GPA exceeds 3.0?', 'What is your major GPA?', 'Weighted GPA',
  'Unweighted GPA', 'Grade point average as a percentage', 'GPA (graduate)',
  'Grades from the last two years', 'Degree specialization', 'Field of study and advisor',
  'School address', 'School phone number', 'Degree of your manager', 'Emergency contact school',
  'Are you currently enrolled in a degree program at a registered college or university?',
  'Are you currently enrolled in a Bachelors or Masters program?',
  'Are you pursuing a degree in accounting?', 'Are you a student in good standing?',
  'Are you currently enrolled at an accredited university?',
  'Are you a current student enrolled in a 4-year college or university?',
  'Are you a full-time student?', 'Do you hold a valid student visa?',
  'Will you be a student in June 2028?', 'Graduation date for your second degree',
  'What is your highest completed degree?', 'Highest degree obtained',
  'Level of education completed once you’ve graduated?', 'University campus',
  'Desired major', 'Will you graduate by May 2028?', 'Confirm you will graduate on time',
  'Are you eligible to graduate?', 'GPA requirement met?', 'Former university',
  'Tell us about your degree', 'Legal name on your degree certificate'
]) check(label,'text',null);

// All choices are tried in both orders. No credit for arbitrarily selecting the first match.
const choices = [
  ['Expected graduation date',['May 2028','May 2027'],'May 2028'],
  ['Graduation date',['2027-05','05/2028'],'05/2028'],
  ['Graduation date',['May 2028','2028-05'],null],
  ['Graduation date',['Not listed','2027','2028'],'2028'],
  ['Graduation month and year',['2027','2028'],null],
  ['Graduation date',['Jan–May 2028','June - December 2028'],'Jan–May 2028'],
  ['Graduation date',['Jan 2028 – Sept 2028','October – December 2028'],'Jan 2028 – Sept 2028'],
  ['Graduation date',['May 2028 – August 2028','Sept 2027 to May 2028'],null],
  ['Graduation date',['January 2028 to April 2028','May 2028 through September 2028'],'May 2028 through September 2028'],
  ['Graduation date',['Spring 2028','Fall 2028'],null],
  ['Graduation date',['May 2028','Spring 2028'],null],
  ['Graduation month',['March','May','June'],'May'],
  ['Graduation month',['5','May'],null],
  ['Graduation year',['2026 – 2027','2028-2029'],'2028-2029'],
  ['Graduation year',['Before 2028','2028 or later'],'2028 or later'],
  ['Graduation year',['2028 or earlier','2028 or later'],null],
  ['Expected graduation timeline',['2027','2028','2029'],'2028'],
  ['What is your expected graduation timeline?',['May 2028','2028'],null],
  ['When is your anticipated graduation date - please select a Graduation Date range:',
   ['March to June 2028','July to August 2028'],'March to June 2028'],
  ['When will you complete your studies?',['2027','2028','2029'],'2028'],
  ['Graduation month/year (or expected)',['2027','2028'],null],
  ['Graduation year',['2029-2028','2028'],null],
  ['Graduation year',['May 2028','July 2028'],null],
  ['Graduation year',[{label:'2028',value:'duplicate'},{label:'2027',value:'duplicate'}],null],
  ['Graduation year',[{label:'2028',disabled:true},'2027'],null],
  ['Graduation year',['', '2028'],null],
  ['GPA',['3.7','3.80','3.9'],'3.80'],
  ['GPA',['3.7','3.8','3.80'],null],
  ['GPA',['0.0 - 3.49','3.5–4.0'],'3.5–4.0'],
  ['GPA',['0.0-3.79','3.8-4.0'],'3.8-4.0'],
  ['GPA',['3.5-3.8','3.8-4.0'],null],
  ['GPA',['3.5 - <3.8','3.8 to 4.0'],'3.8 to 4.0'],
  ['GPA on a 4 point scale',['Under 3.5','3.5+'],'3.5+'],
  ['GPA on a 4 point scale',['<3.8','≥3.8'],'≥3.8'],
  ['GPA',['Under 3.5','3.5+'],null],
  ['GPA',['0 - 3.9','4.0 - 10'],null],
  ['GPA',['A','B','C'],null],
  ['GPA',['3.80 / 4','3.90 / 4'],'3.80 / 4'],
  ['GPA',['3.80 / 10','3.90 / 10'],null],
  ['GPA',['0-3.5','3.51-4.0'],null,{profile:record({gpa:'3.8'})}],
  ['GPA',['3.7','3.80'],'3.80',{profile:record({gpa:'3.8'})}],
  ['GPA',['0–3.4','3.5–4'],null,{profile:record({gpa:'3.8/10'})}],
  ['What is your degree level?',["Bachelor’s degree","Master’s degree"],"Bachelor’s degree"],
  ['Degree type',['Bachelor of Science','Bachelor of Arts'],null],
  ['Degree',["Bachelor’s Degree","Master’s Degree"],"Bachelor’s Degree"],
  ['Degree',["Bachelor's",'Bachelor of Science'],null],
  ['Degree level',["Bachelor's","Bachelor’s degree"],null],
  ['Major',['Computer Science','Computer Engineering'],'Computer Science'],
  ['Major',['Computer Science and Math','Engineering'],null],
  ['School',['Example University','Other'],'Example University'],
  ['School',['Example University – Main Campus','Example University – North Campus'],null],
  ['School',['Example University','Example University'],null],
  ['School',['Example U','Other'],null],
  ['Are you currently enrolled in an academic institution?',['Yes','No'],'Yes'],
  ['Are you a student?',['Yes','No'],'No',{profile:past}],
  ['Enrollment status',['Currently enrolled','Not currently enrolled'],'Currently enrolled'],
  ['Are you a current student?',['Yes, currently enrolled','No, not enrolled'],'Yes, currently enrolled'],
  ['Enrollment status',['Full time','Part time','No'],null],
  ['Student status',['Yes','No','Yes'],null],
  ['Student status',['Yes','Graduated'],null],
  ['Student status',['Yes, I have a visa','No'],null]
];
for (const [label,labels,expected,extra] of choices) {
  check(label,'select',expected,{choices:labels,...extra});
  check(label,'combo',expected,{choices:labels,...extra});
}
check('Degree Type','radio',"Bachelor's degree",{choices:["Master's degree","Bachelor's degree"]});
check('What is your expected month and year of graduation?','radio','May 2028',{choices:['April 2028','May 2028']});
check('Are you currently enrolled in an academic institution?','toggle','Yes',{choices:['Yes','No']});
const ordinary = [{label:'New York',value:'ny'},{label:'New Jersey',value:'nj'}];
assert.equal(FWAcademic.choose(ordinary,'NY','state',{}),ordinary[0]);

const hash = f => createHash('sha256').update(fs.readFileSync(path.join(root,f))).digest('hex');
const passed = results.filter(x => x.actual===x.expected).length;
const paper = {
  description:'Synthetic resolver assertions, with both option orders and controlled profile variants. No DOM writes.',
  sources:Object.fromEntries(['extension/academic.js','bench/academic/check.cjs'].map(f => [f,hash(f)])),
  counts:{trials:results.length,passed,positive:results.filter(r=>r.expected).length,negative:results.filter(r=>!r.expected).length},
  results
};
console.log(paper.counts);
assert.equal(passed,results.length);
const dest = process.env.FIELDWORK_ACADEMIC_OUTPUT || path.join(root,'results/academic/checks.json');
const serialized = JSON.stringify(paper,null,2)+'\n';
if (process.argv.includes('--write')) fs.writeFileSync(dest,serialized);
else if (process.argv.includes('--verify')) assert.equal(fs.readFileSync(dest,'utf8'),serialized);
