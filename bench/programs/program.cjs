'use strict';
// A local decision model only. Group structure and control identity are trusted
// adapter inputs in this experiment, not claims of DOM discovery or writes.
const path=require('node:path');
const programSource=process.env.FIELDWORK_PROGRAM_SOURCE||path.resolve(__dirname,'../../extension');
for(const file of ['policy','student','academic'])require(path.join(programSource,file+'.js'));
const {FWPolicy:P,FWStudent:S,FWAcademic:A}=globalThis;
const rules={
  school:/^(current )?(school|college|university|college or university|school name)$/,
  major:/^(current )?(major|field of study)$/,
  degree:/^(degree|degree name)$/,
  gpa:/^(current )?(gpa|grade point average) (out of|on a) \d+( \d+)?( scale)?$/
};
const sides=/^(education|academic details|education information)$/;
const hints={school:['school','university','college'],major:['major','field of study'],degree:['degree'],gpa:['gpa']};
function hintOK(f){
  if(f.hint==='')return true;
  return typeof f.hint==='string'&&f.hint.length<=100&&Object.hasOwn(hints,f.savedKey)&&
    hints[f.savedKey].some(word=>[word,word+' '+word,'education '+word].includes(P.norm(f.hint)));
}
const exact=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function classify(f){
  const base=P.classify(f);
  const verdict=base.differentOwner?base:S.inspect(f)||A.classify(f,base)||base;
  return {...f,...verdict};
}
function nativeOption(f,value){
  if(f.kind==='text')return {display:value,value};
  if(f.kind!=='select'||!Array.isArray(f.options)||!f.options.length||
    f.options.some(o=>o?.enabled!==true||!o.label||!o.value)||
    new Set(f.options.map(o=>P.norm(o.label))).size!==f.options.length||
    new Set(f.options.map(o=>o.value)).size!==f.options.length)return null;
  const selected=A.choose(f.options,value,f.key,f);
  return selected&&P.norm(selected.label)===P.norm(value)
    ?{display:selected.label,value:selected.value}:null;
}
function ordinary(raw,p,now){
  const f=classify(raw);
  if(!f.academic||f.policy!=='fact')return null;
  const row=f.academicRow?f.row:0;
  const record=p.education?.[row];
  const result=A.resolve({...f,row:record?row:-1,record:record||{},collection:'education'},p,now);
  if(!result?.value)return {key:f.key,reason:result?.reason||'Unresolved'};
  const option=nativeOption({...f,academic:result},result.value);
  return option?{key:f.key,...option}:{key:f.key,reason:'No exact native choice'};
}
function scopeOK(g,p){
  if(!g?.document||!g.scan||!g.box||!g.page||!sides.test(P.norm(g.section))||
    !['oneEducationSection','top','complete','allNative','sameOwner','noOtherContext'].every(k=>g[k]===true)||
    !Array.isArray(g.fields)||g.fields.length<2||g.fields.length>4||
    !Number.isSafeInteger(p?.revision)||p.revision<1||p.student!==true||
    !Array.isArray(p.education)||p.education.length<2||p.education.length>4)return false;
  return g.fields.every(f=>f?.id&&f.signature&&f.policy==='fact'&&f.required===true&&f.before===''&&f.untouched===true&&
    f.visible===true&&f.single===true&&f.connected===true&&f.safe===true&&f.academicRow===false&&
    f.box===g.box&&f.section===g.section&&f.group===g.section&&hintOK(f)&&
    !f.placeholder&&!f.pattern&&!f.description&&['text','select'].includes(f.kind))&&
    new Set(g.fields.map(f=>f.id)).size===g.fields.length;
}
function selectedDetails(fields,record,p,now){
  if(!record?.school||!record?.degree||!record?.major)return null;
  const answers=[];
  for(const f of fields){
    // The projection is used for these four academic resolvers only. Never run
    // the normal form engine, date, level, URL or enrollment logic on it.
    const projected={student:p.student,education:[record]};
    const fact=A.resolve({...f,record,row:0,collection:'education'},projected,now);
    if(!fact?.value||f.key==='gpa'&&(!fact.scale||fact.profileScale!==fact.scale)||
        Number.isInteger(f.maxLength)&&f.maxLength>=0&&fact.value.length>f.maxLength)return null;
    const target=nativeOption({...f,academic:fact},fact.value);
    if(!target)return null;
    answers.push({id:f.id,key:f.key,label:f.label,...target});
  }
  return answers;
}
function choices(g,p,now){
  if(!scopeOK(g,p))return [];
  const fields=g.fields.map(classify);
  if(fields.some(f=>f.policy!=='fact'||f.key!==f.savedKey||!Object.hasOwn(rules,f.key)||!rules[f.key].test(P.norm(f.label))||
       f.academic?.key!==f.key||f.key==='gpa'&&f.kind!=='text'||
       ordinary(f,p,now)?.reason!=='Choose the correct education record')||
     !fields.some(f=>f.key==='school')||new Set(fields.map(f=>f.key)).size!==fields.length)return [];
  // Never combine current-only ownership and unqualified historical facts.
  const current=fields.every(f=>f.academic.current);
  if(!current&&fields.some(f=>f.academic.current))return [];
  const active=S.enrollment(p,now);
  if(current&&(!active?.active||!active.school||!active.major))return [];
  const today=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0');
  const eligible=p.education.map((r,index)=>({r,index})).filter(({r})=>{
    if(!r||![r.startDate,r.endDate].every(m=>/^(19|20)\d\d-(0[1-9]|1[0-2])$/.test(m))||
       r.startDate>=r.endDate||r.startDate>today)return false;
    return !current||r.endDate>=today&&r.school===active.school&&r.major===active.major;
  });
  if(current&&eligible.length!==1)return [];
  const proposals=[];
  for(const {r,index} of eligible){
    const answers=selectedDetails(fields,r,p,now);
    if(answers)proposals.push({index,title:[r.school,r.degree,r.major,r.startDate,r.endDate],answers});
  }
  if(new Set(proposals.map(x=>P.norm(x.title.join(' ')))).size!==proposals.length)return [];
  return proposals;
}
function session(){
  // All state expires with this preview. No storage or learning.
  let latest=null,armed=null;
  function clear(){latest=armed=null}
  function preview(g,p,time){
    clear();
    if(!Number.isSafeInteger(time))return null;
    const items=choices(g,p,new Date(time));
    if(!items.length)return null;
    const view={items:structuredClone(items)};
    latest={view,items,scan:JSON.stringify(g),profile:JSON.stringify(p),time};
    return view;
  }
  function select(view,index,clicked){
    armed=null;
    if(!latest||latest.view!==view||clicked!==true||!exact(view.items,latest.items))return false;
    armed=latest.items.find(item=>item.index===index)||null;
    return !!armed;
  }
  function fill(g,p,time,clicked){
    const pending=armed,proof=latest;
    clear();
    if(!pending||!proof||clicked!==true||!Number.isSafeInteger(time)||time<proof.time||time-proof.time>120000||
       proof.scan!==JSON.stringify(g)||proof.profile!==JSON.stringify(p)||!exact(proof.view.items,proof.items)||
       !exact(choices(g,p,new Date(time)),proof.items))return null;
    return structuredClone(pending);
  }
  return {clear,preview,select,fill};
}
module.exports={ordinary,choices,session};
