'use strict';
// Frozen original and disposable overlay, with no employer controls or live data.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const os=require('node:os');
const apply=require('./variant.cjs');
const base=path.resolve(process.argv[2]||path.join(__dirname,'../../extension'));

function load(extra){
  const box=vm.createContext({URL,console});
  for(const f of ['policy.js','academic.js','education.js']){
    const file=path.join(f==='policy.js'?base:extra,f);
    vm.runInContext(fs.readFileSync(file,'utf8'),box,{filename:f});
  }
  return box;
}
function table(school,choices,expected,kind='school'){
  const tests=[];
  for(const menu of [choices,choices.slice().reverse()]){
    tests.push({key:'campus',menu,desired:school,expected,kind});
  }
  return tests;
}
function tests(){
  const rows=[];
  for(const [body,place,other] of [
    ['Example','Springfield','Shelbyville'],['Western Lake','North City','South City'],
    ['California','Los Angeles','San Diego'],['Montréal','Saint Jacque','Saint Jacques']
  ]){
    const lead='University of '+body;
    const desired='The '+lead+' at '+place;
    for(const mark of [' - ',' – ',' — ']){
      const choice=lead+mark+place,decoy=lead+mark+other;
      const pool=[body+' State University',choice,decoy];
      rows.push(...table(desired,pool,choice),...table(choice,[desired,decoy],desired));
      for(const alternatives of [
        [lead,decoy],[choice,choice],[choice,desired],[choice,lead+' at '+place],
        [lead+', '+place,decoy],[lead+mark+place+' North',decoy],
        [lead+mark+place+' School of Law',decoy],[lead+' Online'+mark+place,decoy],
        ['University of '+body+' State'+mark+place,decoy],[lead+mark+place+' or '+other],
        [lead+' '+place,decoy],[lead+mark+place+' Campus',decoy],
        [lead+mark+place+' and '+other],[lead+mark+place+' (online)',decoy]
      ])rows.push(...table(desired,alternatives,null));
      rows.push(...table(lead,[choice,decoy],null),...table(desired,pool,null,'discipline'),
                ...table(desired,pool,null,'degree'),...table(desired,[desired,decoy],desired));
    }
  }
  for(const site of ['Online','Remote','Main','Hospital Campus','Other','College','School of Medicine','All','Unknown']){
    rows.push(...table('The University of Example at '+site,['University of Example - '+site],null));
  }
  const patterns=[
    ['MM/YYYY','[0-9]{2}/[0-9]{4}','05/2028'],
    ['MM/YYYY','^\\d{2}\\/\\d{4}$','05/2028'],
    ['YYYY-MM','[0-9]{4}-[0-9]{2}','2028-05'],
    ['YYYY-MM','^\\d{4}-\\d{2}$','2028-05']
  ];
  for(const [mask,pattern,expected] of patterns){
    const label='What is your expected graduation date ('+mask+')?';
    for(const [hint,prompt] of [['',label],[mask,label],[mask,'Expected graduation date']]){
      rows.push({key:'date',label:prompt,attrs:{placeholder:hint,pattern},expected});
    }
    for(const attrs of [{id:'dateInput'},{className:'calendar'}, {title:'Full date required'},
        {pattern:'[0-9]{8}'},{pattern:'[0-9]{4}'},{pattern:'[0-9]{2}-[0-9]{4}'},
        {pattern:'.*'},{placeholder:'MM/DD/YYYY'},{title:'Day also required'},{type:'date'},
        {placeholder:mask==='MM/YYYY'?'YYYY-MM':'MM/YYYY'},{list:true},{title:'Choose a date'},
        {title:'Full month and year or year only'}]){
      rows.push({key:'date',label,attrs:{pattern,...attrs},expected:null});
    }
    rows.push({key:'date',label:'Expected graduation date',attrs:{pattern},expected:null});
    rows.push({key:'date',label,attrs:{placeholder:mask},expected});
  }
  return rows;
}

function answer(ctx,t){
  if(t.key==='campus'){
    const index=ctx.FWEdu.resolve(t.menu,t.desired,t.kind);
    return t.menu[index]??null;
  }
  const x={label:t.label,kind:'text'};
  const profile={student:true,expectedGraduation:'2028-05',education:[{endDate:'2028-05'}]};
  const f={...x,...ctx.FWAcademic.classify(x,ctx.FWPolicy.classify(x))};
  if(f.key!=='endDate')return null;
  f.e={type:'text',id:'q',form:null,...t.attrs};
  return ctx.FWAcademic.resolve(f,profile,new Date(2026,11,30))?.value||null;
}

const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'edu-probe-'));
try{
  apply(base,tmp);
  const builds=[load(base),load(tmp)];
  const results={};
  for(const t of tests()){
    const labels=builds.map(ctx=>{
      const x=answer(ctx,t);
      return x===t.expected?'pass':x===null?'miss':t.expected===null?'extra':'wrong';
    });
    const counter=results[t.key]??={};
    const transition=labels.join('->');
    counter[transition]=(counter[transition]||0)+1;
    assert.equal(labels[1],'pass',JSON.stringify({t,labels,got:answer(builds[1],t)}));
  }
  console.log(JSON.stringify(results));
}finally{
  fs.rmSync(tmp,{recursive:true,force:true});
}
