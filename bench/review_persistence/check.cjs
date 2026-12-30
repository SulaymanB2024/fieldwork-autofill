'use strict';
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const path=require('node:path'),os=require('node:os'),edit=require('./variant.cjs');
const root=path.resolve(__dirname,'../..');
const t=fs.mkdtempSync(path.join(os.tmpdir(),'review-test-'));
let tests=0;
const ok=(condition,msg)=>{assert.ok(condition,msg);tests++};
try{
  edit(path.join(root,'extension'),t);
  const panel=fs.readFileSync(path.join(t,'panel.js'),'utf8');
  new vm.Script(panel);
  function part(begin,end){
    const a=panel.indexOf(begin),b=panel.indexOf(end,a+1);
    assert.ok(a>=0&&b>a,begin);
    return panel.slice(a,b);
  }
  const ctx=vm.createContext({esc:String,btn:()=>'',svg:()=>'',labels:{}});
  vm.runInContext(part('const statuses=','let reviewDrafts')+
    part('function fieldCard(','// only for the one required')+
    part('function completeRead(','async function operate(')+
    ';globalThis.ui={keepReview,pending,manualRequired,fieldCard}',ctx);
  const {keepReview,pending,manualRequired,fieldCard}=ctx.ui;
  const field=(more={})=>({documentId:'A',frameId:0,id:'field',key:'school',scope:'X',policy:'profile',kind:'combo',
    label:'School',required:true,status:'ready',value:'Example College',reason:'Local profile',...more});
  const page=(fields,extras={})=>({fields,cancelled:false,interrupted:false,blockedSubmission:false,
    errors:[],blocked:[],frames:1,...extras});
  const review=field({status:'review',reason:'Menu needs a unique selection on the page'});
  const copy=structuredClone(review);
  for(const status of ['filled','preserved','review','retry','file','essay','suggested','undone']){
    for(const required of [true,false]){
      const r=page([field({required})]);
      keepReview(page([field({status,required})]),r);
      const f=r.fields[0];
      ok(f.status==='retry'&&pending(f)&&manualRequired(f)===required&&!r.changedRequired,'unresolved '+status);
    }
  }
  for(const status of ['preserved','filled','suggested','review','file','essay']){
    const r=page([field({status})]),before=structuredClone(r.fields);
    keepReview(page([review]),r);
    assert.deepEqual(before,r.fields);
    ok(!r.changedRequired,'stable target');
  }
  const stable=page([field(),field({id:'next'})]);
  keepReview(page([field()]),stable);
  ok(stable.fields[0].status==='ready'&&stable.fields[1].status==='retry','new field kept separate from preview');
  const repeated=page([field()]);
  keepReview(stable,repeated);
  ok(repeated.fields[0].status==='ready'&&repeated.changedRequired,'pending field vanished');
  for(const delta of [{id:'new'},{documentId:'B'},{frameId:3},{label:'District'},{required:false},
                       {scope:'Y'},{policy:'unknown'},{key:'city'},{kind:'text'}]){
    const r=page([field(delta)]);
    keepReview(page([review]),r);
    ok(r.changedRequired&&r.fields[0].status==='retry','changed prompt '+Object.keys(delta));
    const q=page([field(delta)]);
    keepReview(page([field()]),q);
    ok(q.fields[0].status==='retry','cannot keep a stale preview');
  }
  for(const delta of [{cancelled:true},{blockedSubmission:true},{interrupted:true},{errors:['x']},
                       {blocked:['foreign']},{frames:0},{blocked:undefined}]){
    for(const prior of [true,false]){
      const scan=page([field()],prior?{}:delta);
      keepReview(page([field()],prior?delta:{}),scan);
      ok(scan.fields[0].status==='retry','partial results');
    }
  }
  for(const dup of [true,false]){
    const scan=page(dup?[field()]:[field(),field()]);
    keepReview(page(dup?[field(),field()]:[field()]),scan);
    ok(scan.fields.every(f=>f.status==='retry'),'ambiguous identity');
  }
  const unrelated=page([field({documentId:'B'}),field()]);
  keepReview(page([field({documentId:'B'}),review]),unrelated);
  ok(unrelated.fields[0].status==='ready'&&unrelated.fields[1].status==='retry','different documents');
  for(const policy of ['unknown','suggest','manual','profile']){
    const scan=page([field({policy,kind:'text',quickChoice:true,learned:true,proof:7,options:['a','b'],
      features:['x'],memoryId:'private',source:'saved',draftToken:9})]);
    keepReview(page([review]),scan);
    const f=scan.fields[0],html=fieldCard(f,2,{support:3,key:'school'});
    ok(!f.value&&!f.proof&&!f.quickChoice&&!f.memoryId&&!f.features&&!f.draftToken,'no capability carryover');
    ok(html.includes('Still blank')&&!/data-(?:answer|value|auto|proposal|choice)|Example College/.test(html),'inert row');
    const next=page([field({policy,kind:'text'})]);
    keepReview(scan,next);
    ok(next.fields[0].status==='retry','second verification');
  }
  assert.deepEqual(review,copy);
  ok(panel.includes("opts.preview=data.fields.filter(x=>x.status!=='retry').map("),'retry must require explicit rescan');
  console.log(tests,'status, freshness and display checks passed');
}finally{fs.rmSync(t,{recursive:true,force:true})}
