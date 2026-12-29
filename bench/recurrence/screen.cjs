// Label-only upper-bound screen. No answers from the historical applicant.
const fs = require('fs'), root = require('path').resolve(__dirname,'../..')+'/', src = process.env.RECURRENCE_EXTENSION+'/';
if(!process.env.RECURRENCE_EXTENSION)throw Error('Run bench/recurrence/replay.py');
for(const file of ['policy','academic','student','learning','intelligence']) require(src+file+'.js');
const {profile,sessions,assessment,controls,unseenKeys,contexts}=require(root+'bench/intelligence/cases.cjs');
const P=globalThis.FWPolicy, M=globalThis.FWIntelligence, L=globalThis.FWLearn;
const now=Date.parse('2026-12-20T12:34:00Z');
const forms=JSON.parse(fs.readFileSync(root+'results/coverage/forms.json','utf8'));
const historical=JSON.parse(fs.readFileSync(root+'results/fresh/study.json','utf8'));
const rows=new Map(historical.rows.map(g=>[g.page_id,g]));
const links=['website','portfolio','linkedin','github'];
const types=key=>links.includes(key)?'url':key==='phone'?'tel':['email','schoolEmail'].includes(key)?'email':'text';
function field(id,label,kind='text',overrides={},force=false){
 const scope='https://'+id+'.example.invalid';
 kind=kind==='select-one'?'select':kind;
 const raw=label.replace(/[*✱]/g,'').replace(/\s+/g,' ').trim();
 const prompt={hint:'',section:'',group:'',kind,label:raw,...overrides};
 const baseline=P.classify(prompt);
 const classification=force?{policy:'unknown',key:''}:baseline.differentOwner?baseline:FWStudent.inspect(prompt)||FWAcademic.classify(prompt,baseline)||baseline;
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
 const item=L.vote(f,profile[key],key,false,null,now);
 const learned=M.teach(item,f,profile,null,now);
 return learned.ml?learned:null;
}
const records=[];
for(const [i,form] of forms.entries()){
 const row=rows.get(form.page_id);
 for(const x of row.knownByField){
   let kind=x.combo?'combo':x.uid.split('|')[0];
   const label=x.uid.slice(x.uid.indexOf('|')+1).replace(/#\d+$/,'');
   records.push({id:i,label,kind,expected:x.key,required:x.required,missed:x.status!=='correct',where:'known'});
 }
 for(const x of form.residual)records.push({id:i,label:x.label,kind:x.kind,expected:null,topic:x.topic,required:true,where:x.source,flags:x.flags});
}
function summarize(data,values){
 const subset=s=>data.filter(s);
 const countBy=k=>Object.fromEntries([...new Set(data.map(x=>x[k]))].map(y=>[y,subset(x=>x[k]===y).length]));
 return {all:data.length,expected:subset(r=>r.expected).length,
  knownSlots:subset(r=>r.expected&&Object.hasOwn(profile,r.expected)).length,
  recognizedSlots:subset(r=>r.expected&&Object.hasOwn(profile,r.expected)&&r.f.policy==='fact'&&r.f.key===r.expected).length,
  policy:countBy('policy'),eligible:subset(r=>r.f.learnable.length).length,
  eligibleKnown:subset(r=>r.expected&&r.f.learnable.includes(r.expected)).length,
  screened:subset(r=>r.f.features).length,teachable:subset(r=>r.teach).length,
  right:subset(r=>r.pred&&r.pred.key===r.expected).length,
  wrong:subset(r=>r.pred&&r.pred.key!==r.expected).length,
  ...values};
}
function history(force){
 const data=records.map(r=>{
   const f=field(r.id,r.label,r.kind,{},force);
   const teach=r.expected?entry(f,r.expected):null;
   return {...r,f,policy:f.policy,teach,pred:null};
 });
 const evidence=data.filter(r=>r.teach);
 for(let i=0;i<forms.length;i++){
   const target=data.filter(r=>r.id===i&&r.f.features);
   if(!target.length)continue;
   const mem=evidence.filter(r=>r.id!==i).map(r=>r.teach);
   const model=M.fit(mem,profile,now);
   for(const r of target)r.pred=model.predict(r.f);
 }
 const split=predicate=>summarize(data.filter(predicate));
 return {known:split(r=>r.expected),requiredKnown:split(r=>r.expected&&r.required),
    missed:split(r=>r.expected&&r.missed),review:split(r=>r.where==='review'),
    allResidual:split(r=>!r.expected),
    screenedKnown:[...new Set(data.filter(r=>r.expected&&r.f.features).map(r=>r.label))],
    screenedResidual:data.filter(r=>!r.expected&&r.f.features).map(r=>[r.topic,r.label,r.kind]),
    openKnown:data.filter(r=>r.expected&&r.f.learnable.includes(r.expected)).map(r=>[r.expected,r.label,r.kind]),
    openResidual:data.filter(r=>!r.expected&&r.f.learnable.length).map(r=>[r.topic,r.label,r.kind]),
    wrong:data.filter(r=>r.pred&&r.pred.key!==r.expected).map(r=>[r.expected,r.label,r.kind,r.pred.key])};
}
const ordinary=history(false);
fs.writeFileSync("screen.json",JSON.stringify(ordinary,null,2));
console.log(JSON.stringify(ordinary,null,2));
