'use strict';
// Synthetic panel actions, script routing, and two or more in-memory engine realms.
// No browser, storage, site, file upload, or submitted form.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const {load,realm}=require('../answer_preservation/fixture.cjs');
const root=path.resolve(process.argv[2]||path.resolve(__dirname,'../../extension'));
const source=name=>fs.readFileSync(path.join(root,name+'.js'),'utf8');
const engine=load(root),workerCode=new vm.Script(source('worker'),{filename:'worker.js'});
const panelCode=source('panel'),learningCode=fs.readFileSync(path.join(root,'learning.js'),'utf8');
const clone=x=>structuredClone(x);
const question='Are you willing to relocate?';
const tests=[];
function add(name,run){tests.push({name,run})}
function setup(){
  const state={tabs:new Map(),docs:new Map(),calls:[],messages:[],faults:[],writes:[],active:11,rebirth:false};
  const profile={city:'Testville',country:'Canada',student:'Yes'};
  function newTab(id){
    const tab={id,windowId:1,url:'https://fixture.invalid/page'};
    state.tabs.set(id,tab);return tab;
  }
  function frame(docId,frameId,tabId=11){
    const r=realm(engine,frameId?'child':'page');r.ctx.window.top=frameId?{}:r.ctx.window;
    const d={...r,docId,frameId,tabId};
    d.address=new r.Input(frameId?'Country':'City');
    d.choice=new r.Select(question,[['Select',''],['Yes','Y'],['No','N']]);
    state.docs.set(docId,d);return d;
  }
  newTab(11);const A=frame('A',0),B=frame('B',1);
  const listener={addListener(){}};
  const tab=id=>({...state.tabs.get(id),active:id===state.active});
  const chrome={
    tabs:{get:async id=>tab(id),query:async()=>[tab(state.active)],onActivated:listener,onUpdated:listener,
      onRemoved:{addListener(fn){state.remove=fn}}},
    sidePanel:{setPanelBehavior:async()=>{}},
    storage:{onChanged:listener,local:{setAccessLevel:async()=>{},get:async()=>({profile:clone(profile),memory:[]}),
      set:async obj=>state.writes.push(obj)}},
    runtime:{onMessage:listener,async sendMessage(msg){
      state.messages.push(clone(msg));
      const {tabId,profile,options}=clone(msg);
      try {
        const value=clone(await state.worker.fieldworkRun(tabId,profile,options));
        if(state.rebirth===options.mode){state.rebirth=false;restart()}
        return value;
      }catch(e){return {error:e.message}}
    }},
    scripting:{executeScript:async req=>{
      const d=[...state.docs.values()].filter(x=>x.tabId===req.target.tabId&&
        (req.target.allFrames||req.target.documentIds?.includes(x.docId)));
      if(req.files)return d.map(x=>({documentId:x.docId,frameId:x.frameId}));
      if(d.length!==1)throw Error('No document with id');
      const [{ctx,docId,frameId,tabId}]=d;
      const [p,o]=clone(req.args),k=o.mode;
      state.calls.push({documentId:docId,tabId,k,p,o});
      const fail=state.faults.findIndex(f=>f.k===k&&f.id===docId);
      const when=fail<0?'':state.faults.splice(fail,1)[0].when;
      if(when==='before')throw Error('Synthetic frame unavailable');
      const invoke=vm.runInContext('('+req.func.toString()+')',ctx);
      const value=await invoke(...clone(req.args));
      if(when==='after')throw Error('Synthetic reply lost');
      return [{documentId:docId,frameId,result:clone(value)}];
    }}
  };
  function restart(){
    const worker=vm.createContext({chrome,performance,crypto,console});
    workerCode.runInContext(worker);state.worker=worker;
  }
  function openPanel(){
    const dummy={addEventListener(){},setAttribute(){}};
    const ctx=vm.createContext({window:{scrollTo(){}},document:{querySelector(){return dummy},querySelectorAll(){return []},addEventListener(){}},
      chrome,clearTimeout(){},setTimeout(){},navigator:{locks:{request:(_,fn)=>fn()}},profileFixture:clone(profile),console,crypto});
    vm.runInContext(learningCode,ctx);
    // Omit only automatic startup and visual painting. Use real inspect/send/operate and tab checks.
    const a=panelCode.indexOf('handle(async()=>{\n  const opening=epoch;'),b=panelCode.indexOf('function showResume()',a);
    assert.ok(a>0&&b>a);
    vm.runInContext(panelCode.slice(0,a)+panelCode.slice(b),ctx,{filename:'panel.js'});
    vm.runInContext('profile=profileFixture;render=()=>{}',ctx);state.panel=ctx;
  }
  restart();openPanel();
  const ui=script=>vm.runInContext(script,state.panel);
  const data=()=>clone(ui('data'));
  const action=async cmd=>{await ui(cmd);return data()};
  const scan=()=>action('inspect()'),fill=()=>action("operate('fill')"),undo=()=>action("operate('undo')");
  const decide=async id=>{
    const q=data().fields.find(f=>f.documentId===id&&f.quickChoice);assert.ok(q,'missing test question');
    state.panel.question=q;return action("operate('decide',question,null,'No')");
  };
  const fail=(id,k,when='before')=>state.faults.push({id,k,when});
  const targets=()=>state.calls.filter(c=>c.k==='undo').map(c=>c.documentId);
  const clear=()=>{state.calls.length=0};
  const original=()=>{assert.equal(A.address.value,profile.city);assert.equal(B.address.value,profile.country)};
  const first=async()=>{await scan();const f=await fill();original();assert.ok(f.undoHead);return f};
  const rawUndo=(s,tabId=11)=>state.worker.fieldworkRun(tabId,{},{
    mode:'undo',targetURL:tab(tabId).url,undoHead:s.undoHead,undoTrail:clone(s.undoTrail)
  });
  const extras=()=>[new A.Input('Country'),new B.Input('City')];
  return {A,B,state,profile,restart,openPanel,data,ui,action,scan,fill,undo,first,decide,fail,targets,clear,
    original,rawUndo,frame,newTab,extras};
}
for(const id of ['A','B'])add('latest review only on '+id+', then previous two-document transaction',async f=>{
  const first=await f.first(),latest=await f.decide(id);assert.notEqual(latest.undoHead,first.undoHead);
  f.clear();const older=await f.undo();f.original();assert.equal(f[id].choice.value,'');
  assert.deepEqual(f.targets(),[id]);assert.equal(older.undoHead,first.undoHead);
  f.clear();const done=await f.undo();assert.deepEqual(f.targets().sort(),['A','B']);
  assert.equal(f.A.address.value,'');assert.equal(f.B.address.value,'');assert.equal(done.undos,0);
});
add('stale panel action blocked before any document call',async f=>{
  const first=await f.first();await f.decide('B');f.clear();
  await assert.rejects(f.rawUndo(first));f.original();assert.equal(f.B.choice.value,'N');assert.deepEqual(f.targets(),[]);
});
add('consumed ticket cannot be replayed',async f=>{
  await f.first();const old=await f.decide('A');await f.undo();f.clear();
  await assert.rejects(f.rawUndo(old));f.original();assert.deepEqual(f.targets(),[]);
});
add('manual change to newest selection preserves it and unrelated older entries',async f=>{
  await f.first();await f.decide('A');f.A.choice.index=1;f.A.doc.raise('change',f.A.choice,true);
  await f.undo();f.original();assert.equal(f.A.choice.value,'Y');assert.deepEqual(f.targets(),['A']);
});
add('manual restoration of identical answer stays protected',async f=>{
  await f.first();await f.decide('B');f.B.doc.raise('input',f.B.choice,true);
  await f.undo();f.original();assert.equal(f.B.choice.value,'N');assert.deepEqual(f.targets(),['B']);
});
add('writable controls added after first fill in only one document',async f=>{
  await f.first();const e=new f.A.Input('Country');await f.scan();await f.fill();assert.ok(e.value);
  await f.undo();f.original();assert.equal(e.value,'');assert.deepEqual(f.targets(),['A']);
});
add('no-op fill does not create another transaction',async f=>{
  const first=await f.first();const again=await f.fill();
  assert.equal(again.undoHead,first.undoHead);assert.equal(again.undos,1);
});
add('newly opened same-URL tab cannot see or use another tab’s receipt',async f=>{
  const old=await f.first();f.newTab(22);const C=f.frame('C',0,22);f.state.active=22;
  assert.equal((await f.scan()).undos,0);await assert.rejects(f.rawUndo(old,22));f.original();
  assert.equal(C.address.value,'');await f.fill();await f.undo();assert.equal(C.address.value,'');f.original();
  f.state.active=11;assert.equal((await f.scan()).undoHead,old.undoHead);
});
add('a tab returning to its previous panel cannot revive stale evidence after worker suspension',async f=>{
 f.B.address.raw='Earlier manual answer';
 await f.scan();const old=await f.fill();
 assert.equal(old.undoTrail.groups.at(-1).ids.join(','),'A');
 const firstPanel=f.state.panel;
 f.openPanel();await f.scan();const later=await f.decide('B');
 assert.equal(later.undoTrail.groups.at(-1).ids.join(','),'B');
 f.state.panel=firstPanel;
 await f.action('tabChange()');
 f.restart();
 const recovered=await f.scan();
 assert.equal(recovered.undos,0,'stale panel restored the wrong action');
 if(recovered.undos)await f.undo();
 assert.equal(f.A.address.value,f.profile.city,'older action was undone');
 assert.equal(f.B.choice.value,'N');
});
add('background tab refuses stale Undo',async f=>{
  const old=await f.first();f.state.active=22;await assert.rejects(f.rawUndo(old));
  assert.deepEqual(f.targets(),[]);f.original();
});
add('top navigation between preview and action',async f=>{
  await f.first();await f.decide('B');f.state.tabs.get(11).url+='/next';f.A.location.href+='/next';
  await f.undo();assert.deepEqual(f.targets(),[]);assert.equal((await f.scan()).undos,0);
  assert.equal(f.B.choice.value,'N');f.original();
});
add('child navigation before new scan cannot uncover earlier unrelated transaction',async f=>{
  await f.first();await f.decide('B');f.B.location.href+='/next';
  assert.equal((await f.scan()).undos,0);f.original();assert.equal(f.B.choice.value,'N');
});
add('child navigation after preview vetoed inside document',async f=>{
  await f.first();await f.decide('B');f.B.location.href+='/next';await f.undo();
  assert.deepEqual(f.targets(),['B']);f.original();assert.equal(f.B.choice.value,'N');
  assert.equal((await f.scan()).undos,0);
});
add('child URL changes while latest write settles',async f=>{
  await f.first();f.B.doc.onTimer=()=>f.B.location.href+='/next';
  await f.decide('B');assert.equal((await f.scan()).undos,0);
  assert.equal(f.B.choice.value,'N');f.original();
});
add('a full reload at the same URL starts fresh in the same tab',async f=>{
  await f.first();await f.decide('B');
  f.state.docs.clear();
  f.frame('next',0);f.frame('new-child',1);
  assert.equal((await f.scan()).undos,0);
  await f.fill();
  assert.equal((await f.scan()).undos,1);
  await f.undo();
  assert.equal((await f.scan()).undos,0);
});
add('replaced frame never receives the original transaction',async f=>{
  await f.first();await f.decide('B');f.state.docs.delete('B');const replacement=f.frame('replacement',1);
  replacement.choice.index=2;await f.undo();
  assert.equal(replacement.choice.value,'N');assert.deepEqual(f.targets(),[]);assert.equal((await f.scan()).undos,0);
  f.original();
});
for(const stage of ['fill','decide','undo'])add('worker restart after '+stage,async f=>{
  await f.scan();f.state.rebirth=stage;await f.fill();await f.decide('B');await f.undo();
  f.original();assert.equal(f.B.choice.value,'');assert.deepEqual(f.targets(),['B']);
  await f.undo();assert.equal(f.A.address.value,'');assert.equal(f.B.address.value,'');
});
add('fresh panel recovers worker-owned action while worker remains live',async f=>{
  await f.first();const second=await f.decide('B');f.openPanel();assert.equal((await f.scan()).undoHead,second.undoHead);
  await f.undo();f.original();assert.equal(f.B.choice.value,'');
});
add('no live receipts after both panel and worker restart',async f=>{
  await f.first();await f.decide('B');f.openPanel();f.restart();assert.equal((await f.scan()).undos,0);
  f.original();assert.equal(f.B.choice.value,'N');
});
for(const when of ['before','after']){
  add('missing '+when+'-write response recovers only touched documents',async f=>{
    await f.first();const [a,b]=f.extras();await f.scan();f.fail('B','fill',when);
    const partial=await f.fill();assert.equal(partial.undos,0);assert.equal(partial.errors.length,1);
    assert.ok((await f.scan()).undoHead);f.clear();await f.undo();f.original();
    assert.equal(a.value,'');assert.equal(b.value,'');assert.deepEqual(f.targets().sort(),when==='before'?['A']:['A','B']);
  });
  add('missing '+when+'-undo response leaves older batch intact',async f=>{
    await f.first();const [a,b]=f.extras();await f.scan();await f.fill();f.fail('B','undo',when);
    await f.undo();assert.equal(a.value,'');f.original();
    if(when==='before'){
      assert.ok(b.value);f.clear();await f.undo();assert.deepEqual(f.targets(),['B']);f.original();
    }
    assert.equal(b.value,'');
  });
}
add('unresolved failed write in a missing document cannot expose the old group',async f=>{
  await f.first();f.extras();await f.scan();f.fail('B','fill','after');await f.fill();f.state.docs.delete('B');
  const view=await f.scan();assert.equal(view.undos,0);assert.equal(view.undoHead,undefined);f.original();
});
add('incomplete scan cannot authorize any older document',async f=>{
  await f.first();await f.decide('A');f.fail('A','scan');
  const partial=await f.scan();assert.equal(partial.undos,0);assert.equal(partial.undoHead,undefined);
  assert.ok((await f.scan()).undoHead);await f.undo();f.original();
});
add('additional blank frame is not visited by Undo',async f=>{
  await f.first();f.frame('C',2);await f.scan();await f.undo();assert.deepEqual(f.targets().sort(),['A','B']);
});
add('tickets remain bounded, opaque and separate from form data',async f=>{
  await f.first();
  for(let k=0;k<13;k++){new f.A.Input('Country');await f.scan();await f.fill()}
  const prior=f.data();assert.equal(prior.undoTrail.groups.length,12);
  assert.deepEqual(Object.keys(prior.undoTrail).sort(),['groups','tabId','topDocument']);
  assert.equal(prior.undoTrail.topDocument,'A');
  for(const x of prior.undoTrail.groups)assert.deepEqual(Object.keys(x).sort(),['ids','pending','ticket']);
  assert.ok(!/Canada|Testville|fixture|City|Country/.test(JSON.stringify(prior.undoTrail)));
  await f.undo();const u=f.state.calls.find(c=>c.k==='undo');
  assert.deepEqual(u.p,{});assert.ok(!u.o.memory&&!u.o.undoTrail);
});
(async()=>{
  let passed=0;
  for(const {name,run} of tests){
    try{
      const f=setup();await run(f);assert.equal(f.state.writes.length,0);
      assert.ok(!f.state.calls.some(c=>c.o.undoTrail||c.o.undoHead),'receipt list was sent to a document');
      passed++;if(process.argv.includes('--verbose'))console.log('PASS',name);
    }catch(error){console.error('FAIL',name,error.stack);process.exitCode=1}
  }
  console.log(passed+'/'+tests.length+' synthetic transaction tests passed');
})();
