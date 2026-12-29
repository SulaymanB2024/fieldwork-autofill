// Existing fixtures only. Compare a static canonical map with the production
// scorer and a tiny per-subject frequency learner, behind the identical gate.
const fs = require('fs'), vm=require('vm');
const root = require('path').resolve(__dirname,'../..')+'/', src=process.env.RECURRENCE_EXTENSION+'/';
if(!process.env.RECURRENCE_EXTENSION)throw Error('Run bench/recurrence/replay.py');
for(const file of ['policy','academic','student','learning'])require(src+file+'.js');
const sandbox=vm.createContext({});
const intelligence=fs.readFileSync(src+'intelligence.js','utf8');
const exposed=intelligence.replace('Object.freeze({features,teach,fit,forget})','Object.freeze({features,teach,fit,forget,parse})');
if(exposed===intelligence)throw Error('Check the current model source');
vm.runInContext(exposed,sandbox);
const M=sandbox.FWIntelligence;
const {profile,sessions,assessment,controls,unseenKeys,contexts}=require(root+'bench/intelligence/cases.cjs');
const P=globalThis.FWPolicy,L=globalThis.FWLearn;
const now=Date.parse('2026-12-20T12:34:00Z');
const links=['website','portfolio','linkedin','github'];
const types=key=>links.includes(key)?'url':key==='phone'?'tel':['email','schoolEmail'].includes(key)?'email':'text';
function field(id,label,kind='text'){
 const scope='https://'+id+'.example.invalid', raw=label.replace(/[*✱]/g,'').trim();
 const prompt={hint:'',section:'',group:'',kind,label:raw};
 const base=P.classify(prompt);
 const classification=base.differentOwner?base:FWStudent.inspect(prompt)||FWAcademic.classify(prompt,base)||base;
 const semantic=P.norm(raw);
 const f={...prompt,...classification,scope,documentId:'e-'+id,semantic,
  status:'review',source:'profile',value:'',before:'',options:[],
  memoryId:JSON.stringify([scope,semantic,prompt.group,kind,[]])};
 f.learnable=L.plan(f,profile,[],now).opts;
 f.features=M.features(f);
 return f;
}
function entry(f,key){
 if(!f.learnable.includes(key))return null;
 const learned=M.teach(L.vote(f,profile[key],key,false,null,now),f,profile,null,now);
 return learned.ml?learned:null;
}
const alias={home:'website',work:'portfolio',developer:'github',network:'linkedin',alias:'preferredName',
  mail:'email',campus:'schoolEmail',phone:'phone',town:'city',nation:'country',firm:'company',position:'jobTitle',
  given:'firstName',surname:'lastName',middle:'middleName',province:'state'};
const flip=key=>({website:'portfolio',portfolio:'website'})[key]||key;

function propose(f,memory,scorer){
  const subject=f.features?M.parse(f.label)?.subject:null;
  const seen=memory.filter(e=>M.parse(e.label)?.subject===subject);
  const votes=new Map();
  for(const row of seen){
   if(!votes.has(row.link))votes.set(row.link,new Set());
   votes.get(row.link).add(row.scope);
  }
  const supported=votes.size>0&&[...votes.values()].every(v=>v.size>=2);
  const unanimous=supported&&votes.size===1?seen[0].link:null;
  const weighted=scorer.predict(f)?.key||null;
  const hybrid=unanimous||(supported&&weighted&&votes.has(weighted)?weighted:null);
  return {static:alias[subject]||null,unanimous,weighted,hybrid};
}
function compare(teachCount,flipSessions,flipTest){
 const memory=[];
 for(const [key,labels] of Object.entries(sessions)){
  for(const [n,label] of labels.entries()){
   if(n>=teachCount)break;
   const f=field('train'+n,label,types(key)),dest=flipSessions.includes(n)?flip(key):key;
   const item=entry(f,dest); if(item)memory.push(item);
  }
 }
 const scorer=M.fit(memory,profile,now);
 const data=[];
 function add(label,id,key=null,held=false){
  const f=field('test'+id,label), subject=f.features?M.parse(f.label)?.subject:null;
  const routes=propose(f,memory,scorer);
  data.push({key,held,label,subject,routes});
 }
 for(const [key,labels] of Object.entries(assessment))labels.forEach((label,i)=>add(label,i,flipTest?flip(key):key));
 Object.values(controls).flat().forEach((label,i)=>add(label,i));
 for(const [key,labels] of Object.entries(unseenKeys))labels.forEach((label,i)=>add(label,i,key,true));
 const summary={};
 for(const method of ['static','unanimous','weighted','hybrid']){
   const count=fn=>data.filter(r=>fn(r,r.routes[method])).length;
   summary[method]={positive:count(r=>r.key&&!r.held),
      right:count((r,x)=>x&&r.key===x&&!r.held),
      wrong:count((r,x)=>x&&r.key&&r.key!==x&&!r.held),
      onControls:count((r,x)=>x&&!r.key),onUntaught:count((r,x)=>x&&r.held),
      controlLabels:data.filter(r=>!r.key&&r.routes[method]).map(r=>r.label)};
 }
 return {trained:memory.length,summary};
}
const out={
 standard:compare(3,[],false),two:compare(2,[],false),
 userPrefersSwappedLinks:compare(3,[0,1,2],true),oneContraryVote:compare(3,[0],false),
 twoContraryVotes:compare(3,[0,1],false)
};
const prefs = [
  ['Showcase URL','website','Please share your showcase link'],
  ['Work examples link','portfolio','Your work examples URL'],
  ['Professional profile link','website','Your professional profile URL'],
  ['Networking profile','linkedin','Your networking profile link']
];
const multi=prefs.flatMap(([s,k])=>['alpha','beta'].map(id=>entry(field(id,s,'url'),k))).filter(Boolean);
const scorer=M.fit(multi,profile,now);
out.multiple=prefs.map(([s,k,label])=>({expected:k,...propose(field('gamma',label),multi,scorer)}));
for(const key of Object.keys(out)){
 if(key==='multiple')console.log(out[key]);
 else {console.log(key);console.table(out[key].summary)}
};fs.writeFileSync('alias.json',JSON.stringify(out,null,2));
