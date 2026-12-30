'use strict';
// Pure Node. Uses invented labels, profile values and lightweight input doubles.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..');
const read=(name)=>fs.readFileSync(path.join(root,'extension',name),'utf8');
const stub={handles:()=>false};
function load() {
  const context=vm.createContext({FWWorkday:stub,FWEdu:stub,FWGeo:stub,document:{body:{}},scrollY:0,
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    location:{hostname:'test.invalid'}});
  for(const name of ['policy.js','student.js','academic.js','engine.js']){
    let source=read(name);
    if(name==='engine.js'){
      assert.ok(source.includes('globalThis.fieldwork={run}'));
      source=source.replace('globalThis.fieldwork={run}','globalThis.fieldwork={fact,allowed,testValue,rowType}');
    }
    vm.runInContext(source,context,{filename:name});
  }
  const classify=input=>{
    const q=context.FWPolicy.classify(input);
    return q.differentOwner?q:context.FWStudent.inspect(input)||context.FWAcademic.classify(input,q)||q;
  };
  return {classify,...context.fieldwork,context};
}
const tested=load();
const profile={email:'home@example.invalid',schoolEmail:'study@example.invalid',phone:'+1 (202) 555-0127',phoneCode:'+1',phoneCountry:'United States',country:'Canada'};
function field(env,spec,p=profile){
  const {maxLength=-1,wrapper=false,kind='text',section='Contact details',group='',hint='',autocomplete='',label}=spec;
  const input={kind,section,group,hint,autocomplete,label};
  const e={id:hint,name:'',maxLength,isConnected:true,disabled:false,value:'',getAttribute:()=>'',matches:()=>false,
    closest:s=>wrapper&&s==='.iti'?{}:null,cloneNode:()=>({validity:{valid:true}}),getBoundingClientRect:()=>({width:160,height:20,right:160,bottom:20})};
  const f={...input,e,before:'',semantic:env.context.FWPolicy.norm(label),...env.classify(input)};
  if(env.rowType(f)==='education'&&p.education?.length)f.record=p.education[0];
  f.value=env.fact(f,p);
  f.writable=env.allowed(f);
  return f;
}
let positives=0;
function expectValue(label,kind,key,value,meta={},p=profile) {
  const input={label,kind,...meta};
  const f=field(tested,input,p);
  assert.equal(f.key,key,JSON.stringify([input,f.key,f.reason,key]));
  assert.equal(f.value,value,JSON.stringify([input,f.value,value]));
  assert.ok(f.writable,JSON.stringify([input,f.policy,f.reason]));
  positives++;
  return f;
}
const academics=['Please provide your university email address.','Student email','Email address (academic)','Email (university)','Student email (required)','University e-mail address (optional)','Your school email (optional)','Academic email address (required)','Confirm your academic email address','Re-enter your university email','Confirm your student e-mail address','What is your current college email address?'];
const personals=['Your email','Personal email','Personal e-mail address (optional)','Student’s email','Preferred email address','Re-enter your email address'];
for(const label of academics)expectValue(label,'email','schoolEmail',profile.schoolEmail,{section:'Education',hint:'f12'},{...profile,education:[{major:'Economics'}]});
for(const label of personals)expectValue(label,'email','email',profile.email);
expectValue('Personal e-mail address','text','email',profile.email,{section:'Education'},{...profile,education:[{major:'Economics'}]});
expectValue('Phone number','tel','phone','2025550127',{autocomplete:'tel-national'});
expectValue('Mobile','tel','phone','2025550127',{autocomplete:'tel-national'});
const phoneIntl=['Phone (including country code)','Phone number including country code','Phone number (with country code)','Please provide your full phone number with country code','Mobile number including the country calling code','Telephone number including calling code'];
const phoneLocal=['Phone number without country code','Mobile phone number without the country calling code'];
const prefix=['Calling code','Country phone code','Phone country code','International dialing code'];
for(const label of phoneIntl)expectValue(label,'tel','phone','+12025550127');
for(const label of phoneLocal)expectValue(label,'tel','phone','2025550127');
for(const label of prefix)expectValue(label,'tel','phoneCode','+1');
for(const label of ['Phone','Best phone number to reach you','Mobile number'])expectValue(label,'tel','phone',profile.phone);
expectValue('Phone number with country code','number','phone','12025550127');
expectValue('Phone number without country code','number','phone','2025550127');
const basic=[['Family name','lastName'],['Your last name','lastName'],['Given name(s)','firstName']];
for(const [label,key] of basic)assert.equal(tested.classify({label,kind:'text'}).key,key);
let blocked=0;
function manual(input){
  const got=tested.classify(input);
  assert.equal(got.policy,'manual',JSON.stringify([input,got]));
  blocked++;
}
for(const label of ['School email','School e-mail','School email (optional)','Your email or phone number','Your school email and personal email','Email verification code','Phone code','Phone number and country code','Phone number or country code','Phone number verification code','Family contact email','Your manager’s academic email','Your supervisor’s phone number without country code','Former school email address','Student email if applicable','Email of the person who referred you'])manual({label,kind:'text'});
for(const [label,kind] of [['Confirm your academic email address','email'],['Your school email (optional)','text'],['Phone number including country code','tel'],['Mobile phone number without country code','text'],['Personal email','email'],['Calling code','tel']]){
  for(const owner of ['Reference','Referrer','Mentor','Friend','Parent','Guardian','Professor','Supervisor','Emergency contact','Partner','Company','Work experience','Client','Coach','Another person','Admissions','Account','Verify account','Sign in','Log in','Recovery']){
    for(const prop of ['group','section','hint'])manual({label,kind,[prop]:owner});
  }
  for(const autocomplete of ['one-time-code','username','current-password','new-password','cc-number'])manual({label,kind,autocomplete});
}
for(const autocomplete of ['tel-country-code','tel-local','tel-area-code','tel-extension','tel-local-prefix','tel-local-suffix'])manual({label:'Phone number',kind:'tel',autocomplete});
for(const label of ['Academic email (required)','Phone number with country code','Phone number without country code','International dialing code']){
  for(const section of ['Unknown contact','Photographer','Dietitian','Dentist','Workshop details','Second record','High school'])manual({label,kind:'text',section});
}
for(const label of ['Your university email (optional)','Personal e-mail address','Phone number with country code','Phone number without country code','Calling code']){
  for(const hint of ['dentistEmail','relativePhone','vetContact','tutorPhone','teamCaptain','secondaryEmail','roommate','accountRecovery','referrer','office','subscriber'])manual({label,kind:'text',hint,section:'Education'});
}
for(const [label,key] of [['First name','firstName'],['Last name','lastName'],['Email address','email'],['Phone number','phone']]){
  assert.equal(tested.classify({label,hint:'job_application['+key+']',kind:'text'}).key,key);
}
for(const label of ['Family name','Last name'])for(const owner of ['family','Family contact','Parent','Dependent','Spouse','Reference'])manual({label,hint:owner,kind:'text',autocomplete:'family-name'});
for(const spec of [{label:'Your school email',hint:'personalEmail'},{label:'Personal email',hint:'schoolEmail'},{label:'Email',hint:'studentEmail'},{label:'Phone number including country code',autocomplete:'tel-national'},{label:'Phone number without country code',autocomplete:'tel-country-code'}])manual({...spec,kind:'text'});
let withheld=0;
function noWrite(spec,override={}){
  assert.equal(field(tested,spec,{...profile,...override}).writable,false,JSON.stringify(spec));
  withheld++;
}
for(const label of academics)noWrite({label,kind:'email'},{schoolEmail:''});
for(const label of personals)noWrite({label,kind:'email'},{email:''});
for(const label of phoneIntl.concat(phoneLocal)){
  for(const invalid of [{phone:'+1 202 555 0127 ext 8'},{phone:'2025550127'},{phone:'+1 202'},{phoneCode:'+44'}])noWrite({label,kind:'tel'},invalid);
}
for(const label of phoneIntl){
  noWrite({label,kind:'tel',maxLength:10});
  noWrite({label,kind:'tel',wrapper:true});
  const f=field(tested,{label,kind:'tel'});
  f.originalPhone=profile.phone;f.code=profile.phoneCode;
  f.e.value='202-555-0127';
  assert.equal(tested.testValue(f),false);
  f.e.value='+1 202 555 0127';
  assert.equal(tested.testValue(f),true);
}
for(const label of phoneLocal)noWrite({label,kind:'tel'},{phoneCode:''});
const guid='2d5097a9-fc6c-4ed8-bb7c-fec45cd6bd39';
expectValue('College email','email','schoolEmail',profile.schoolEmail,{hint:guid});
expectValue('Phone number including country code','tel','phone','+12025550127',{hint:'phoneIncludingCountryCode'});
manual({label:'Confirm your student email',kind:'email',hint:'coach-'+guid});
manual({label:'Phone number including country code',kind:'text',hint:guid+'-agent'});
for(const label of ['Your academic email','Student Email (optional)','Your college email address']){
  manual({label,kind:'email',section:'University faculty details'});
  manual({label,kind:'email',hint:'departmentEmail'});
}
console.log('PASS',JSON.stringify({positives,reviewOnly:blocked,noWrite:withheld}));
