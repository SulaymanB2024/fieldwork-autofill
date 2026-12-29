'use strict';
// Decision-only prototype. Bind all guard facts to fresh, trusted engine reads.
// No page writes, storage API, profiles, network or document observers here.
require('../../extension/policy.js');
require('../../extension/learning.js');
const {FWPolicy, FWLearn}=globalThis;
const life=30*86400000;
const labels={
  school: /^(school|university|college|college or university|university or college|school name)$/,
  major: /^(major|discipline|field of study|course of study)$/
};
const section=/^(education|academic details|education history)$/;
const weak=/^(and|the|of|at|in|for|on|a|an|school|college|university|institute|technology|sciences?|arts?|studies|applied|general|other|none|undecided)$/;
const banned=/\b(campus|online|branch|degree|bachelor|master|phd|minor|other|none|unlisted|undecided|yes|no|eligibility|eligible|agree|consent|visa|sponsorship|reference|authorization|legal|attest|terms|certify|disability|gender)\b/;
function words(label,key) {
  if(typeof label!=='string'||label.length>90||!/^[a-zA-Z][a-zA-Z &.'-]*$/.test(label))return [];
  let s=label.toLowerCase().replace(/&/g,' and ').replace(/\s+/g,' ').trim();
  if(banned.test(s))return [];
  if(key==='school')s=s.replace(/\buniv\.?(?= |$)/g,'university').replace(/\binst\.?(?= |$)/g,'institute');
  if(!/^[a-z]+(?: [a-z]+)*$/.test(s))return [];
  const tokens=s.split(' ');
  return tokens.length<=10&&tokens.some(t=>t.length>2&&!weak.test(t))?tokens:[];
}
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
// The required blank control can legitimately fail native validity. Compare
// its stable question and option data across the manual change.
const initialProof=f=>JSON.stringify({...f,valid:undefined});
const profileProof=p=>JSON.stringify([p?.rev,p?.student,p?.education?.length,
  p?.education?.[0]?.school,p?.education?.[0]?.major]);
// Positive context plus the same fact classifier and safety gate as the panel.
// Snapshot flags are the adapter contract; missing evidence fails closed.
function candidates(f,p) {
  if(!f||!p||p.student!==true||p.education?.length!==1||!Number.isSafeInteger(p.rev)||p.rev<1||
    !Object.hasOwn(labels,f.key)||f.policy!=='fact'||f.kind!=='select'||f.required!==true||
    f.collection!=='education'||f.row!==0||f.match!==null||f.before!==''||
    !f.doc||!f.control||!f.signature||!same(f.record,p.education[0])||
    f.value!==p.education[0]?.[f.key]||!f.value||
    !['single','visible','complete','uniqueRow','activeRecord','normalFailed','owned','connected','top','contextsChecked'].every(k=>f[k]===true)||
    !Array.isArray(f.options)||f.options.length<2||f.options.length>1500||
    !section.test(FWPolicy.norm(f.section))||!labels[f.key].test(FWPolicy.norm(f.label))||
    ![f.semantic,f.hint,f.group].every(s=>s===''||typeof s==='string'&&
        (section.test(FWPolicy.norm(s))||labels[f.key].test(FWPolicy.norm(s))))||
    !FWLearn.contextOK(f))return [];
  const verdict=FWPolicy.classify(f);
  if(verdict.policy!=='fact'||verdict.key!==f.key)return [];
  const base=words(f.value,f.key);
  if(!base.length)return [];
  const texts=new Set(), values=new Set(), encodings=new Set(), pool=[];
  const anchors=base.filter(t=>!weak.test(t)&&t.length>2);
  let siblings=0;
  for(const o of f.options){
    if(!o||o.available!==true||typeof o.value!=='string'||!o.value.trim()||
       values.has(o.value)||typeof o.label!=='string'||o.label.length>160)return [];
    const label=FWPolicy.norm(o.label);
    if(!label||texts.has(label)||label===FWPolicy.norm(f.value)||
      /\b(yes|no|agree|consent|visa|eligible|eligibility|sponsorship|authorization|attest|decline to)\b/.test(label))return [];
    texts.add(label);values.add(o.value);
    if(f.key==='school'&&anchors.some(t=>label.split(' ').includes(t)))siblings++;
    const seq=words(o.label,f.key);
    if(!seq.length||seq.some(t=>!base.includes(t)))continue;
    const positions=seq.map(t=>base.indexOf(t));
    if(new Set(positions).size!==positions.length)continue;
    if(f.key==='school'&&!same([...seq].sort(),[...base].sort()))continue;
    if(f.key==='major'&&!(' '+base.join(' ')+' ').includes(' '+seq.join(' ')+' '))continue;
    const code=positions.join('.');
    if(encodings.has(code))return [];
    encodings.add(code);
    // Static baseline favors the longest intact phrase, then the first profile term.
    pool.push({...o,code,rank:seq.length*100-positions[0]});
  }
  if(f.key==='school'&&siblings!==1)return [];
  return pool.sort((a,b)=>b.rank-a.rank||a.code.localeCompare(b.code));
}
// This prototype supports one student profile per in-memory instance. Scope IDs
// are synthetic integers used only for the independent two-scope comparator.
function create({votes=1,guard=true}={}) {
  if(![1,2].includes(votes))throw Error('Use one or two explicit approvals');
  const saved=new Map(), tickets=new WeakMap();
  let epoch=0, revision=0, optedIn=false, clock=0;
  function reset(rev,enabled){
    saved.clear();epoch++;revision=rev;optedIn=enabled===true;
  }
  function revoke(key){saved.delete(key);epoch++}
  function purge(now){
    if(!Number.isSafeInteger(now)||now<clock){reset(0,false);return false}
    clock=now;
    for(const [key,item] of saved){
      if(item.until<=now)revoke(key);
    }
    return true;
  }
  function prepare(f,p,now,k=1){
    if(!purge(now)||p?.rev!==revision||!Number.isInteger(k)||k<1||
       (votes===2&&(!Number.isSafeInteger(f?.scopeId)||f.scopeId<1)))return null;
    const pool=candidates(f,p);
    if(!pool.length)return null;
    const item=optedIn&&saved.get(f.key);
    const known=item&&pool.some(o=>o.code===item.code)&&pool.every(o=>item.compared.includes(o.code));
    const learned=item&&item.count>=votes&&(!guard||known)&&pool.find(o=>o.code===item.code);
    // A newly available alternative may change the preferred choice. The absence
    // of a preferred label also says nothing about a change in preference.
    const canTeach=optedIn&&f.key==='major'&&pool.length>=2&&(!guard||!item||(known&&item.count<votes&&item.scope!==f.scopeId));
    const ordered=learned?[learned,...pool.filter(o=>o!==learned)]:pool;
    const shown=ordered.slice(0,k).map(o=>Object.freeze({label:o.label,learned:o===learned}));
    const view=Object.freeze({shown:Object.freeze(shown),eligible:pool.length,canTeach});
    tickets.set(view,{epoch,at:now,snapshot:initialProof(f),profile:profileProof(p),pool,shown});
    return view;
  }
  function consume(view,f,p,now){
    if(!purge(now))return null;
    const proof=tickets.get(view);
    tickets.delete(view);
    if(!proof?.shown||proof.epoch!==epoch||now-proof.at>120000||proof.profile!==profileProof(p)||
       proof.snapshot!==initialProof(f)||!candidates(f,p).length)return null;
    return proof;
  }
  function confirm(view,f,p,now,label,clicked){
    const proof=consume(view,f,p,now);
    if(clicked!==true||!proof?.shown.some(item=>item.label===label))return null;
    const selected=proof.pool.find(o=>o.label===label);
    return {label:selected.label,value:selected.value};
  }
  // First gesture requests the completed, manually selected choice. The extension
  // must independently verify it came from a trusted native interaction.
  function inspect(view,f,p,now,manual){
    if(!optedIn||view?.canTeach!==true||manual?.source!=='manual'||manual?.valid!==true||manual?.settled!==true||
       manual.readback!==manual.value||!manual.value)return null;
    const blank={...f,before:''};
    const proof=consume(view,blank,p,now);
    if(!proof||f.before!==manual.value||f.valid!==true)return null;
    const selected=proof.pool.find(o=>o.value===manual.value&&o.label===manual.label);
    if(!selected)return null;
    const answer=Object.freeze({label:selected.label,fact:f.value});
    tickets.set(answer,{epoch,snapshot:JSON.stringify(f),profile:profileProof(p),selected,compared:proof.pool.map(o=>o.code),at:now});
    return answer;
  }
  // Second gesture explicitly approves the displayed pair. A suggestion click
  // never calls this route. Both settled reads and the exact menu must agree.
  function remember(answer,f,p,now,approved){
    if(!purge(now))return false;
    const t=tickets.get(answer);
    tickets.delete(answer);
    if(!t?.selected||approved!==true||!optedIn||t.epoch!==epoch||now-t.at>60000||
      t.snapshot!==JSON.stringify(f)||t.profile!==profileProof(p)||
      t.selected.value!==f.before||f.valid!==true||!candidates({...f,before:''},p).length||
      (votes===2&&(!Number.isSafeInteger(f.scopeId)||f.scopeId<1)))return false;
    const previous=saved.get(f.key),code=t.selected.code;
    const next={code,count:1,until:now+life,compared:t.compared};
    if(votes===2){
      next.scope=f.scopeId;
      if(previous?.code===code){
        if(previous.scope===f.scopeId||previous.count>=2)return false;
        next.count=2;next.until=previous.until;delete next.scope;
      }
    }
    saved.set(f.key,next);epoch++;
    return true;
  }
  function inspectState(now){
    return purge(now)?{revision,entries:[...saved].map(([key,x])=>structuredClone({key,...x}))}:null;
  }
  return {reset,revoke,prepare,confirm,inspect,remember,inspectState};
}
module.exports={create,candidates,life};
