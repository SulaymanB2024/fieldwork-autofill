'use strict';
const assert=require('node:assert/strict');
const {screen,create,DAY,LIFE,TTL}=require('./vocabulary.cjs');
const {profile,tenant,visit,receipt,words,wrappers,streams}=require('./synthetic.cjs');
const {evaluate}=require('./evaluate.cjs');
const owner=tenant(),ctx=visit(owner),other=visit(owner,'Share your showcase link',2);
const fresh=()=>create(owner,profile);
const opt=(m,at=10,key='website',approve=true,c=ctx)=>{
  const view=m.inspect(c,at);
  const action=m.select(view,c,at+1,key,true,approve);
  assert.deepEqual(action,{key});
  assert.equal(m.settle(action,c,at+2,receipt(c,key)),true);
};
const changes=(c,delta)=>({...c,snapshot:{...structuredClone(c.snapshot),...delta}});
const ok=c=>screen(c.snapshot,c.profile,c.owner);
let positives=0,negatives=0,stale=0,badProof=0;
for(const [i,word] of words.entries())for(const wrapper of wrappers){
  assert.equal(ok(visit(owner,wrapper.replace('{}',word))).code,i);
  positives++;
}
const refused=[
  'Authorize work in the US','Can you legally work here','Consent to receive links',
  'Disability status','Race','Gender','Veteran status','Are you eligible for sponsorship',
  'My relative works at this company','Professional profile of your manager','Signature',
  'Reference showcase URL','Showcase URL and gallery','Your spouse’s showcase URL',
  'Showcase URL for a previous employer','Showcase link if available','Work authorization',
  'Confirm your professional profile','I agree to share my showcase URL','School email',
  'Code profile or personal page','LinkedIn URL','Portfolio URL','GitHub URL','Website URL',
  'Showcase URL\u200b','Showcase URL\nconsent','Shоwcase URL','Gallery password',
  'My salary','Personal page URL? Enter a work permit number','Date of birth','Nickname'
];
function reject(c){assert.equal(ok(c),null);negatives++}
for(const label of refused)reject(visit(owner,label));
for(const column of ['description','hint','group','section','placeholder','autocomplete'])
  for(const value of ['Manager','Signature','Consent','Work permit','Demographics','Family relationship','Apply for sponsorship'])
    reject(changes(ctx,{[column]:value}));
for(const [key,values] of Object.entries({
  kind:['text','file','textarea','select','radio','checkbox'],status:['ready','filled','preserved'],
  source:['saved','learned'],policy:['manual','suggest','fact','essay'],value:['https://old.example.invalid'],
  before:['existing'],options:[['yes','no']],maxLength:[5,0],draftToken:[null,0],frame:[1],
  url:['https://other.example.invalid/apply','https://shared.example.invalid/apply?tenant=other'],
  scan:[0],signature:[''],documentId:[''],tab:[-1],extraContext:['reference']
}))for(const v of values)reject(changes(ctx,{[key]:v}));
for(const flag of Object.keys(ctx.snapshot.flags)){
  reject(changes(ctx,{flags:{...ctx.snapshot.flags,[flag]:false}}));
  const flags={...ctx.snapshot.flags}; delete flags[flag]; reject(changes(ctx,{flags}));
}
for(const prop of Object.keys(ctx.snapshot)){
  const c=changes(ctx,{});delete c.snapshot[prop];reject(c);
}
for(const url of ['http://old.example.invalid','https://user@host.example.invalid/',
 'https://host.example.invalid/?code=abc','https://host.example.invalid/#anchor','javascript:confirm(1)',
 'https://host.example.invalid/path/../path','','https://example.invalid/\n']){
  const p=Object.freeze({...profile,portfolio:url});
  reject(visit(owner,'Showcase URL',1,p));
}
reject({...ctx,profile:{...profile}});
reject({...ctx,owner:Object.freeze({...owner,confirmed:false})});
reject({...ctx,profile:Object.freeze({...profile,github:profile.portfolio})});
reject({...ctx,profile:Object.freeze({revision:1,portfolio:profile.portfolio})});
assert.throws(()=>create({...owner},profile));
assert.throws(()=>create(owner,{...profile}));
{
  const m=fresh();
  opt(m);
  assert.deepEqual(m.learned(30),[{code:0,key:'website',until:LIFE+12}]);
  assert.equal(m.inspect(other,DAY).source,'approved');
  assert.equal(m.inspect(other,DAY).top,'website');
  assert.equal(m.inspect(visit(owner,'Gallery URL'),DAY).top,'portfolio');
  assert.equal(m.inspect(visit(tenant(2)),DAY),null);
  assert.equal(m.inspect(ctx,DAY),null);
  assert.deepEqual(m.learned(DAY),[]);
  assert.equal(fresh().inspect(ctx,DAY).top,'portfolio');
}
{
  const m=fresh();
  opt(m,10,'website',false);opt(m,20,'portfolio',true);
  assert.deepEqual(m.learned(30),[]);
  const n=create(owner,profile,{neutral:true});
  assert.equal(n.inspect(ctx,0).top,null);opt(n,10,'portfolio');
  assert.equal(n.inspect(other,100).source,'approved');
}
{
  const m=fresh();opt(m);
  opt(m,DAY,'website',true,other);
  assert.equal(m.learned(DAY+3)[0].until,LIFE+12);
  const view=m.inspect(other,LIFE+11);
  assert.equal(m.select(view,other,LIFE+12,'website',true),null);
  assert.equal(m.inspect(other,LIFE+13).source,'rule');
  assert.deepEqual(m.learned(LIFE+14),[]);
}
for(const success of [true,false]){
  const m=fresh();opt(m);
  const v=m.inspect(other,DAY);
  const action=m.select(v,other,DAY+1,'github',true,true);
  assert.equal(m.settle(action,other,DAY+2,success?receipt(other,'github'):null),success);
  assert.deepEqual(m.learned(DAY+3),[{code:0,blocked:true,until:DAY+1+LIFE}]);
  const blocked=m.inspect(ctx,DAY+4);
  assert.equal(blocked.top,null);assert.equal(blocked.canTeach,false);
  opt(m,DAY+5,'website',true);
  assert.equal(m.inspect(other,DAY+10).top,null);
}
for(const cancel of ['veto','forget','destroy','clear','rewind','newScan']){
  const m=fresh();opt(m);
  const v=m.inspect(other,50);
  if(cancel==='veto')m.veto(other.snapshot.label,51);
  if(cancel==='forget')m.forget(ctx.snapshot.label,51);
  if(cancel==='destroy')m.destroy();
  if(cancel==='clear')m.clear();
  if(cancel==='rewind')m.learned(40);
  if(cancel==='newScan')m.inspect(ctx,51);
  assert.equal(m.select(v,other,52,'website',true),null);stale++;
  if(cancel==='veto')assert.equal(m.inspect(ctx,53).top,null);
  if(cancel==='forget')assert.deepEqual(m.learned(53),[]);
}
const variations=[...Object.entries({
  tab:2,frame:1,scan:2,id:'url-2',documentId:'doc-2',draftToken:202,signature:'question-2',
  url:owner.scope+'?opening=2',label:'Share your showcase link',before:'existing',
  section:'Links',description:'Manager',maxLength:255,group:'Links',placeholder:'',
  autocomplete:'',status:'filled'
}).map(([k,v])=>changes(ctx,{[k]:v})),{...ctx,owner:tenant(1)},
{...ctx,profile:Object.freeze({...profile,revision:2})},
{...ctx,profile:Object.freeze({...profile,website:'https://new.example.invalid'})}];
for(const alt of variations){
  const m=fresh(),v=m.inspect(ctx,10);
  assert.equal(m.select(v,alt,11,'website',true,true),null);
  assert.equal(m.select(v,ctx,12,'website',true,true),null);
  assert.deepEqual(m.learned(13),[]);stale++;
  const n=fresh(),z=n.inspect(ctx,10),a=n.select(z,ctx,11,'website',true,true);
  assert.equal(n.settle(a,alt,12,receipt(ctx,'website')),false);
  assert.equal(n.settle(a,ctx,13,receipt(ctx,'website')),false);
  assert.deepEqual(n.learned(14),[]);stale++;
}
const corrupted=[
  x=>x.frames=2,x=>x.complete=false,x=>x.unique=false,x=>x.valid=false,
  x=>x.unchanged=false,x=>x.settled=false,x=>x.confirmed.source='suggested',
  x=>x.confirmed.status='review',x=>x.preserved.status='review',x=>x.confirmed.proof=0,
  x=>x.preserved.proof++,x=>x.preserved.value=profile.portfolio,
  x=>x.confirmed.label='Manager',x=>x.preserved.documentId='doc-2',
  x=>x.preserved.frame=1,x=>x.preserved.draftToken++,x=>x.confirmed.url+='x',
  x=>delete x.confirmed,x=>delete x.preserved
];
for(const corrupt of corrupted){
  const m=fresh(),v=m.inspect(ctx,10),action=m.select(v,ctx,11,'website',true,true);
  const proof=receipt(ctx,'website');corrupt(proof);
  assert.equal(m.settle(action,ctx,12,proof),false);
  assert.equal(m.settle(action,ctx,13,receipt(ctx,'website')),false);
  assert.deepEqual(m.learned(14),[]);badProof++;
}
{
  const m=fresh(),v=m.inspect(ctx,1);
  assert(Object.isFrozen(v)&&Object.isFrozen(v.keys));
  assert.equal(m.select({...v},ctx,2,'website',true),null);
  assert.equal(m.select(m.inspect(ctx,3),ctx,4,'website',false),null);
  assert.equal(m.select(m.inspect(ctx,5),ctx,6,'email',true),null);
  assert.equal(m.select(m.inspect(ctx,7),ctx,8+TTL,'website',true),null);
  const a=m.select(m.inspect(ctx,TTL+10),ctx,TTL+11,'website',true,true);
  assert.equal(m.settle(a,ctx,TTL*2+12,receipt(ctx,'website')),false);
  assert.deepEqual(m.learned(TTL*2+13),[]);stale+=5;
}
const streamsByName=streams();
const stable=evaluate(streamsByName.stable);
assert.equal(stable.rule.actions,16);assert.equal(stable.adaptive.actions,10);
assert.equal(stable.weightedRank.actions,12);assert.equal(stable.open.actions,8);
assert.equal(stable.adaptive.learnedHits,7);assert.equal(stable.pinned.actions,9);
assert.equal(evaluate(streamsByName.singleUse).adaptive.learnedHits,0);
assert.equal(evaluate(streamsByName.fixedWording).auto.actions,8);
for(const name of ['drift','alternating','oneException']){
  const {adaptive}=evaluate(streamsByName[name]);
  assert.equal(adaptive.learnedMisses,1);assert(adaptive.abstained>0);
}
console.log({positives,negatives,stale,badProof,ok:true});
