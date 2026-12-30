'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),os=require('node:os');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const variant=require('./variant.cjs');
const bench=path.resolve(__dirname,'..'),root=path.dirname(bench),base=path.join(root,'extension');
const fixture=path.join(bench,'location_context/checks.cjs');
const test=fs.readFileSync(fixture,'utf8');
// Reuse the original one-control page double without adding cases to the locked set.
const end=test.indexOf('const cases=[];');
assert.ok(end>0);
const environment=vm.runInNewContext(test.slice(0,end)+'\nenvironment',
  {require,__dirname:path.dirname(fixture),process:{argv:[]},queueMicrotask});
const who='Who is your current or most recent employer?';
const us='If you are in the US, which city and state do you live in?';
const home='Please choose the country where you currently live.';
const facts={company:'Northwind',city:'Boston',state:'MA',country:'United States'};
const older={company:'East Tree',startDate:'2021-02',endDate:'2022-08'};
const recent={company:'Northwind',startDate:'2023-03',endDate:'2024-10'};
const current={company:'Northwind',startDate:'2023-03',current:true};
const rows=[];
const add=(group,label,expected='',opts={})=>rows.push({group,query:{label,profile:facts,...opts},expected});
const role=(profile,want='')=>add('experience',who,want,{profile});
const cases=[[who,'Northwind'],[us,'Boston, MA'],[home,'United States']];
for(const [label,value] of cases){
  add('reported',label,value);
  add('equivalent','  '+label.toUpperCase()+' *',value,{hint:'question_26'});
  add('equivalent',label,value,{group:'Application questions'});
  for(const params of [
    {existing:'student edit'},{maxLength:2},{record:{company:'Northwind',country:'United States'}},
    {group:'Contact for your supervisor'},{group:'Work experience'},{group:'Family member'},
    {group:'Eligibility'},{group:'Current location of parent'},{group:'Previous employment'},
    {group:'Reference information'},{group:'Sponsorship'},{group:'Emergency contact'},
    {hint:'recommender_name'},{hint:'university_country'},{hint:'referenceAddress'},{hint:'employerPhone'},
    {hint:'office_location'},{hint:'visa_status'},{hint:'referral'},{hint:'country_code'},
    {heading:'Employer information'},{heading:'Reference information'},{heading:'Education'},
    {help:'If you have a referral'},{help:'This is a work location'},{help:'Outside the US only'},
    {kind:'combo',opts:[value]},{kind:'textarea'}
  ])add('scope',label,'',params);
  for(const prefix of ['If yes, ','For your spouse: ','Former employee only: ','Employer address: ',
                       'Only if you need a visa: ','Your manager: ','Preferred office: '])
    add('not added',prefix+label);
  for(const suffix of [' Enter your salary.',' Include a phone number.',' Only for referrals.',' Give reasons.'])
    add('not added',label+suffix);
}
role({experience:[older,current]},'Northwind');
role({experience:[current,older]},'Northwind');
role({experience:[older,recent]},'Northwind');
role({experience:[recent,older]},'Northwind');
role({...facts,experience:[older,current]},'Northwind');
for(const profile of [
  {},{company:[]},{company:' '},{experience:'N/A'},
  {company:'Northwind',experience:[recent,older]},{company:'East Tree',experience:[current,older]},
  {experience:[older,{...current,startDate:'2021-12'}]},{experience:[current,{...current,company:'Second'}]},
  {experience:[older,{...recent,startDate:'2099-01'}]},{experience:[{...current,company:''},older]},
  {experience:[{...current,startDate:''}]},{experience:[{...current,endDate:'2026-01'}]},
  {experience:[recent,{...recent,company:'Alternative'}]},{experience:[older,{}]}
])role(profile);
for(const country of ['USA','US','United States of America','U.S.'])
  add('US residence',us,'Boston, MA',{profile:{...facts,country}});
for(const patch of [{city:''},{state:''},{state:'Quebec'},{country:'Canada'},{country:''},{country:'Mexico'}])
  add('US residence',us,'',{profile:{...facts,...patch}});
for(const token of ['U.S.','U.S.A.','United States'])
  add('US residence',us.replace('US',token),'Boston, MA');
for(const token of ['live','reside'])for(const intro of ['select','choose'])
  add('residence',home.replace('live',token).replace('choose',intro),'Canada',{profile:{country:'Canada'}});
for(const menu of [['Canada','United States'],['United States','Canada']])
  add('menu',home,'United States',{kind:'select',opts:menu});
for(const menu of [['Canada','Mexico'],['United States','US'],['United States','United States'],['United States territory']])
  add('menu',home,'',{kind:'select',opts:menu});
add('residence',home,'',{profile:{country:''}});

function execute(){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'phrase-filter-'));
  try{
    variant(base,dir);
    for(const name of ['policy','academic','student','geo'])fs.copyFileSync(path.join(base,name+'.js'),path.join(dir,name+'.js'));
    const frozen=environment(base),candidate=environment(dir),counts={},evidence=[],failures=[];
    for(const {group,query,expected} of rows){
      const a=frozen.sample(query).actual,b=candidate.sample(query).actual;
      const wanted=expected;
      const stats=counts[group]??={n:0,improved:0,regressed:0,noChange:0,baselineUnexpected:0};
      stats.n++;
      if(a&&a!==wanted)stats.baselineUnexpected++;
      if(a===b)stats.noChange++;else if(b===wanted)stats.improved++;else stats.regressed++;
      evidence.push({group,query,expected,baseline:a,candidate:b});
      if(b!==wanted)failures.push({group,query,wanted,a,b});
    }
    if(failures.length)console.error(failures.slice(0,8));
    assert.equal(failures.length,0,'Wrong answers or unintended changes');
    const input=[__filename,path.join(__dirname,'variant.cjs'),fixture,path.join(root,'results/release_qa/0.3.3/lock.json')];
    const digest=f=>createHash('sha256').update(fs.readFileSync(f)).digest('hex');
    return {inputs:Object.fromEntries(input.map(f=>[path.relative(root,f),digest(f)])),engine:digest(path.join(dir,'engine.js')),
      counts,checks:rows.length,evidence};
  }finally{fs.rmSync(dir,{recursive:true,force:true})}
}
const output=execute();
if(process.argv[2]){
  const content=JSON.stringify(output)+'\n';
  if(process.argv[2]==='--write')fs.writeFileSync(process.argv[3],content,{flag:'wx'});
  else assert.equal(process.argv[2],'--verify');
  assert.ok(fs.readFileSync(process.argv[3],'utf8')===content,'Evidence changed');
}
console.table(output.counts);
console.log(output.checks,'synthetic prompt cases');
