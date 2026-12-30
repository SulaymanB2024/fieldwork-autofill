// Ask-once answers: which question is being asked, and which choice says it.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const realm=vm.createContext({URL,Intl})
for(const f of ['policy','bank'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../extension',f+'.js'),'utf8'),realm)
const B=realm.FWBank
const answers={...B.defaults(),confirmed:'2026-12-30',familyEmployers:'Acme Bank',gender:'Woman',lgbtq:'No'}
const me={country:'United States',answers,experience:[{company:'Riverside Tutoring',title:'Tutor'}]}
const opts=(...l)=>l.map(label=>({label}))
const ask=(q,p=me,ctx={})=>B.resolve(q,p,{employers:['robinhood'],place:'New York, NY',options:opts('Yes','No'),...ctx})
let n=0
const is=(q,want,p,ctx)=>{const got=ask(q,p,ctx);assert.equal(got?.value??null,want,q+' -> '+JSON.stringify(got));n++}
is('Are you legally authorized to work in the United States?','Yes')
is('Will you now or in the future require visa sponsorship?','No')
is('Have you ever worked for Robinhood as an employee, intern or contractor?','No')
is('Are you willing to work from our office three days a week?','Yes')
is('Do you identify as part of the LGBTQ+ community?','No')
// Identity is asked, never assumed.
is('Do you identify as part of the LGBTQ+ community?',null,{...me,answers:{...answers,lgbtq:undefined}})
is('Are you Hispanic or Latino?',null)
assert.ok(!Object.keys(B.defaults()).some(k=>B.asks.find(a=>a.key===k).group==='personal'));n++
// A relative at this employer must never turn into No.
assert.notEqual(ask('Do any of your relatives work at Acme Bank?',me,{employers:['acmebank']})?.value,'No');n++
is('Do any of your relatives currently work at Robinhood?','No')
// Left to the student.
is('I certify that the information in this application is true and complete',null)
is('Do you agree to binding arbitration of any dispute?',null)
is('Are you legally authorized to work in Germany?',null)
is('Which office would you prefer?',null,me,{options:opts('New York','Menlo Park')})
// Nothing changes until the student has answered once.
assert.equal(ask('Are you willing to relocate?',{...me,answers:undefined})?.value,undefined);n++
assert.equal(B.pick(opts('I have never worked at Robinhood','I previously worked at Robinhood'),'priorEmployee','No')?.label,'I have never worked at Robinhood');n++
assert.equal(B.pick(opts('Decline to self-identify','Male','Female'),'gender','Woman')?.label,'Female');n++
assert.equal(B.pick(opts('Decline to self-identify','Male','Female'),'gender',B.skip)?.label,'Decline to self-identify');n++
// A role abroad, or one whose country the page doesn't give, is not covered by permission to work at home.
const where='Are you legally authorized to work in the country where the job is located?'
is(where,null,me,{place:'Job Application for Communications Intern, France at Airbnb'})
is(where,null,me,{place:'Paris, France'});is(where,null,me,{place:'Warsaw'})
// No place on the page: assume the student's own country, and list it to check.
is(where,'Yes',me,{place:''});assert.equal(ask(where,me,{place:''}).check,true);n++;is(where,null,{...me,country:''},{place:''})
const stated='Are you authorized to work in the stated location of this role?'
is(stated,null,me,{place:'São Paulo, São Paulo, Brazil'});is(stated,'Yes',me,{place:''})
// Always Internships.com. Without it, a plain job board or Other, never another named site.
const heard='How did you hear about us?',src=(...l)=>B.pick(opts(...l),'source',ask(heard,me,{options:opts(...l)}).value)?.label
is(heard,'Internships.com',me,{options:[]})
for(const [want,...l] of [['Internships.com','LinkedIn','Internships.com','Other'],['Job Board','LinkedIn','Job Board','Other'],['Other','Career Page','LinkedIn','Glassdoor','Other'],[undefined,'LinkedIn','Indeed','Career Page'],['Job board (e.g. Indeed, Glassdoor)','LinkedIn','Job board (e.g. Indeed, Glassdoor)'],['Other (please specify)','LinkedIn job board','Other (please specify)'],['Other','University Job Board','Other Conference','Other'],['A job portal (LinkedIn, Indeed)','Referral','A job portal (LinkedIn, Indeed)']]){assert.equal(src(...l),want);n++}
// Nobody referred them, so a name box needs nothing.
for(const q of ["If you heard about us through a referral, please state the Brex employee's name.",'If you were referred by a current employee, please provide their full name.','Referred by (employee name)'])is(q,'N/A',me,{options:[]})
is('Were you referred by an employee?','No');is('Do you know anyone who works at Brex?','No')
is('If you were referred by a current employee, please provide their full name.',null,{...me,answers:{...answers,referred:'Yes'}},{options:[]})
is('Preferred name',null,me,{options:[]});is('Please list the names of two references',null,me,{options:[]})
assert.equal(B.followUp("If you're not authorized to work at the stated location, what sponsorship would you require for the role?"),'no');n++
assert.equal(B.followUp('If you currently work, or have previously worked, at Capital One, please provide your Employee ID'),'yes');n++
is(where,'Yes',me,{place:'Austin, TX'});is(where,'Yes',me,{place:'San Francisco'});is(where,'Yes',me,{place:'Remote, US'})
is('Are you authorized to work in Vietnam?',null)
is('What is your fluency in French?','None',me,{options:opts('None','Basic','Fluent')});is('What is your fluency in English?','Fluent',me,{options:opts('None','Basic','Fluent')})
is('What is your fluency in English?','Fluent',me,{options:opts('B2 (Upper Intermediate): Can interact with fluency','C2 (Proficient)')})
assert.equal(B.pick(opts('B2: some fluency','C2: Proficient'),'fluency','Fluent')?.label,'C2: Proficient');n++
console.log(n+' ask-once checks passed')
