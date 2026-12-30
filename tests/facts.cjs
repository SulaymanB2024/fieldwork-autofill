// Questions a saved fact already settles: the question, the fact and the choice that says it.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const realm=vm.createContext({URL,Intl})
for(const f of ['policy','bank','facts'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../extension',f+'.js'),'utf8'),realm)
const {FWBank:B,FWFacts:F,FWPolicy:P}=realm
const edu={school:'The Ohio State University',schoolCountry:'United States',degree:'Bachelor of Science',major:'Economics',endDate:'2028-05',graduationTerm:'Spring 2028',gpa:'3.62',gpaScale:'4.0'}
const me={student:'Yes',firstName:'Jordan',lastName:'Testerly',city:'Columbus',state:'OH',country:'United States',expectedGraduation:'2028-05',
  education:[edu],experience:[{company:'Riverside Tutoring',jobTitle:'Tutor',current:true}],answers:{...B.defaults(),confirmed:'2026-12-30'}}
const opts=l=>l.map(label=>({label}))
let n=0
// What a question resolves to, and which of the choices is ticked.
const says=(q,want,list,p=me,ctx={})=>{
  const o=list&&opts(list),r=F.resolve(q,p,{kind:o?'select':'text',options:o||[],...ctx})
  const got=r&&(o?F.pick(o,r.concept,r.value)?.label:r.value)
  assert.equal(got??null,want,q+' -> '+JSON.stringify(r));n++
}
says('What is your expected graduation date?','December 2027 - June 2028',['Before December 2027','December 2027 - June 2028','July 2028 or later'])
says('What is your expected graduation year?','2028',['2026','2027','2028','2029'])
says('What is your cumulative GPA?','3.5 - 3.74',['Below 3.0','3.0 - 3.49','3.5 - 3.74','3.75 - 4.0'])
says('Do you have a GPA of 3.5 or higher?','Yes',['Yes','No'])
says('Do you have a GPA of 3.8 or higher?','No',['Yes','No'])
says('Which state do you currently reside in?','(US) Ohio',['(US) Iowa','(US) Ohio','(US) Oklahoma'])
says('Which state do you currently reside in?',null,['Iowa','Utah'],{...me,state:''})
says('What is your expected graduation date?',null,null,{...me,student:'No'})
// Nothing is filled from saved facts until the student has confirmed their answers.
says('What is your expected graduation date?',null,null,{...me,answers:undefined})
// A question about something else, or one the record cannot settle, stays with the student.
says('Do you agree to binding arbitration?',null,['Yes','No'])
says('What is your gender?',null,['Man','Woman'])
says('If your school is not listed, please enter it here',null)
// Two campuses are the student's call; one clear match is not.
const lists=[['Ohio University','Ohio State University'],['Ohio State University - Main Campus','Ohio State University - Newark Campus']]
assert.equal(P.school(lists[0],edu.school),1);assert.ok(P.school(lists[1],edu.school)<0);n+=2
// Work permission: one plain "yes" is chosen, never one that turns on nationality or a permit.
const permit=(list,want)=>{assert.equal(B.pick(opts(list),'permission','Yes')?.label??null,want,list.join(' | '));n++}
permit(['I am authorized to work for any employer','I require sponsorship to work'],'I am authorized to work for any employer')
permit(['Yes, as a citizen','Yes, as a permanent resident','No, I need sponsorship now'],null)
console.log(n+' saved-fact checks passed')
