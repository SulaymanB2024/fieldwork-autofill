'use strict';
// No browser, API service, extension storage or network. Only the three named
// source modules execute. Real routing, guide and focus logic see synthetic DOMs.
// node guide_contract.cjs <extension-dir> --observe   reports known pre-batch gaps
// node guide_contract.cjs <extension-dir> --batched   enforces all acceptance checks
// Simulated trusted events test code paths only. They are not browser evidence.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const dir = process.argv[2] || path.resolve(__dirname,'../../extension');
const source = Object.fromEntries(['panel','worker','engine'].map(k =>
  [k, fs.readFileSync(path.join(dir,k+'.js'),'utf8')]));
const stub = () => {};
const never = () => new Promise(()=>{});
const initial = {id:19, windowId:1, url:'https://fixture.invalid/application'};
const clock = {now:()=>1};
const copy = value => JSON.parse(JSON.stringify(value));
function bus(){
  const events=new Map();
  return {
    addEventListener(type,fn){
      if(!events.has(type))events.set(type,new Set());
      events.get(type).add(fn);
    },
    removeEventListener(type,fn){events.get(type)?.delete(fn)},
    emit(type,details={}){
      const ev={type, ...details};
      for(const handler of [...events.get(type)||[]])handler(ev);
    }
  };
}
async function frame(doc, count, trace){
  const nodes=[];
  const page={...bus(),body:{},activeElement:null,hidden:false,
    querySelectorAll(s){
      if(s==='*'||s.startsWith('input:not([type=hidden]'))return nodes.filter(e=>e.isConnected);
      return [];
    }
  };
  const win=bus();
  win.top=doc==='A'?win:{};
  const location={hostname:'fixture.invalid',href:doc==='A'?initial.url:initial.url+'/child'};
  const context=vm.createContext({
    window:win,document:page,location,performance:clock,scrollY:0,setTimeout,clearTimeout,
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    FWPolicy:{jobHeading:()=>false,clean:v=>String(v??'').trim(),norm:v=>String(v??'').trim().toLowerCase(),
      addressKeys:new Set(['city','state','country','location','address','postalCode']),
      classify:()=>({policy:'manual',key:''}),reviewChoice:()=>false},
    FWLearn:{site:()=>''},FWAcademic:{classify:()=>null,resolve:()=>null},
    FWStudent:{inspect:()=>null,answer:()=>null},FWGeo:{handles:()=>false},
    FWWorkday:{describe:(_,d)=>d,handles:()=>false},
  });
  for(let i=1;i<=count;i++){
    let value='';
    const key=doc+'/'+i;
    nodes.push({
      tagName:'TEXTAREA',type:'textarea',name:'q'+i,id:'q'+i,parentElement:page.body,required:true,
      isConnected:true,label:'Project detail '+doc+' '+i,validity:{valid:true},
      get value(){return value},
      set value(v){trace.writes.push(key);value=v},
      userEdit(v){value=v;page.emit('input',{isTrusted:true,target:this})},
      getAttribute(k){return k==='aria-label'?this.label:k==='aria-invalid'&&this.invalid?'true':null},
      matches:()=>false,closest:()=>null,getRootNode:()=>page,
      getBoundingClientRect:()=>({height:30,width:210,right:260,bottom:500}),
      scrollIntoView(){trace.scrolls.push(key)},
      focus(){page.activeElement=this; trace.focuses.push(key);this.onFocus?.(this)},
      dispatchEvent(){trace.events.push(key);return true},
    });
  }
  vm.runInContext(source.engine,context,{filename:'engine.js'});
  const scan=await context.fieldwork.run({},{mode:'scan'});
  const rows=scan.fields.map(f=>({...f,documentId:doc,frameId:doc==='A'?0:1}));
  assert.deepEqual(copy(rows.map(f=>f.id)),nodes.map((e,i)=>String(i+1)));
  return {rows,nodes,context,page,win,location};
}
async function setup(after=''){
  const t={requests:[],calls:[],focuses:[],scrolls:[],writes:[],events:[],bad:[]};
  const docs={A:await frame('A',3,t), B:await frame('B',2,t)};
  const active={...initial};
  const listener={addListener:stub};
  const chrome={
    sidePanel:{setPanelBehavior:async()=>{}},
    storage:{onChanged:listener,local:{setAccessLevel:async()=>{},get:()=>t.bad.push('read storage'),set:()=>t.bad.push('wrote storage')}},
    tabs:{get:async()=>{t.beforeGet?.();return active},query:async()=>[active],onActivated:listener,onUpdated:listener},
    runtime:{onMessage:listener},scripting:{}
  };
  const worker=vm.createContext({chrome,performance:clock});
  vm.runInContext(source.worker,worker,{filename:'worker.js'});
  chrome.scripting.executeScript=async req=>{
    const target=req.target;
    if(target.documentIds?.length!==1||target.allFrames||req.files){
      t.bad.push('unexpected broad dispatch');throw Error('Expected a single scanned document');
    }
    const id=target.documentIds[0], frame=docs[id];
    if(!frame||frame.unloaded)throw Error('No document with id');
    const [profile,options]=req.args;
    t.calls.push({doc:id,mode:options.mode});
    if(Object.keys(profile).length||options.memory?.length||options.localSuggestions)t.bad.push('profile included');
    const execute=vm.runInContext('('+req.func.toString()+')',frame.context);
    const result=await execute(...req.args);
    return [{result,documentId:id,frameId:id==='A'?0:1}];
  };
  chrome.runtime.sendMessage=async msg=>{
    t.requests.push(copy(msg));
    if(msg.options.mode!=='cancel' && msg.options.mode!=='focus' && msg.options.mode!=='guide')
      t.bad.push('unexpected mode '+msg.options.mode);
    if(JSON.stringify(msg).includes('MUST_NOT_TRAVEL'))t.bad.push('personal data included');
    const result=await worker.fieldworkRun(msg.tabId,msg.profile,msg.options);
    return t.reply ? await t.reply(result,msg) : result;
  };
  const elements={};
  const document={...bus(),querySelector:s=>elements[s]??={...bus(),textContent:''},querySelectorAll:()=>[]};
  // Leave the unrelated automatic startup pending. Bind the test panel to the
  // real engine's scan receipts, without any saved data read or storage writes.
  const ui=vm.createContext({chrome,document,crypto:require('node:crypto').webcrypto,navigator:{locks:{request:never}},setTimeout:stub,clearTimeout:stub});
  vm.runInContext(source.panel,ui,{filename:'panel.js'});
  vm.runInContext(`
    globalThis.control={
      bind(t,rows,cursor){
        tab=t;data={fields:rows};guideAfter=cursor;lastAction='fill';
        profile={firstName:'MUST_NOT_TRAVEL'};memory=[{value:'MUST_NOT_TRAVEL'}];localSuggestions=true;
      },
      click:()=>handle(guide)(),
      cursor:()=>guideAfter, active:()=>guiding,
      invalidate:()=>{epoch++;data=null},
      stopPreviousTab,
    }
  `,ui);
  const control=ui.control;
  control.bind({...initial},[...docs.A.rows,...docs.B.rows],after);
  const message=()=>elements['#notification']?.textContent??'';
  return {docs,t,control,message,active};
}
const tests=[];
function test(name,fn,{guard=false,batch=false,after=''}={}){tests.push({name,fn,guard,batch,after})}
const answer=(doc,n=doc.nodes.length)=>doc.nodes.slice(0,n).forEach((e,i)=>e.userEdit('Manual '+i));
const called=t=>t.calls.filter(r=>r.mode!=='cancel').map(r=>r.doc);
test('all 192 cursor and answered-mask combinations preserve circular order',async({docs,t,control,message})=>{
  const rows=[...docs.A.rows,...docs.B.rows],nodes=[...docs.A.nodes,...docs.B.nodes];
  const ids=rows.map(f=>f.documentId+'/'+f.id);
  for(let start=-1;start<ids.length;start++){
    for(let mask=0;mask<(1<<ids.length);mask++){
      const order=ids.slice(start+1).concat(ids.slice(0,start+1));
      nodes.forEach((e,i)=>e.userEdit(mask&(1<<i)?'No':''));
      control.bind({...initial},rows,ids[start]||'');
      t.calls.length=t.focuses.length=t.scrolls.length=0;
      const index=order.findIndex(k=>!(mask&(1<<ids.indexOf(k))));
      const prefix=index<0?order:order.slice(0,index+1);
      const target=index<0?'':order[index], context=' after '+(ids[start]||'begin')+' mask '+mask;
      await control.click();
      assert.deepEqual(t.focuses,target?[target]:[],context);
      assert.deepEqual(t.scrolls,t.focuses,context);
      assert.equal(control.cursor(),target||ids[start]||'',context);
      if(target)assert.equal(message(),'Project detail '+target.replace('/',' '),context);
      else assert.match(message(),/no more empty/i,context);
      if(process.argv.includes('--batched')){
        const expected=prefix.map(k=>k[0]).filter((d,i,a)=>d!==a[i-1]);
        assert.deepEqual(called(t),expected,context);
      }
    }
  }
});
test('rotate A2,A3,B1,B2,A1 with duplicate per-document IDs',async({docs,t,control,message})=>{
  docs.A.nodes[1].userEdit('No'); docs.A.nodes[2].userEdit('Manual');
  await control.click();
  assert.deepEqual(t.focuses,['B/1']);assert.equal(control.cursor(),'B/1');assert.equal(message(),'Project detail B 1');
  assert.equal(called(t).at(-1),'B');
},{after:'A/1'});
test('one command per contiguous document run',async({docs,t,control})=>{
  docs.A.nodes[1].userEdit('No'); docs.A.nodes[2].userEdit('Manual');
  await control.click(); assert.deepEqual(called(t),['A','B']);
},{after:'A/1',batch:true});
test('wrap to A only after exhausting the intervening B run',async({docs,t,control,message})=>{
  docs.A.nodes[1].userEdit('No');docs.A.nodes[2].userEdit('Manual');answer(docs.B);
  await control.click();
  assert.deepEqual(t.focuses,['A/1']);assert.equal(control.cursor(),'A/1');assert.equal(message(),'Project detail A 1');
  assert.deepEqual([...new Set(called(t))],['A','B']);assert.equal(called(t).at(-1),'A');
  if(process.argv.includes('--batched'))assert.deepEqual(called(t),['A','B','A']);
},{after:'A/1'});
test('wrap after B1 while skipping a valid B2',async({docs,t,control,message})=>{
  docs.B.nodes[1].userEdit('No');await control.click();
  assert.deepEqual(t.focuses,['A/1']);assert.equal(message(),'Project detail A 1');
},{after:'B/1'});
test('preserve manual values and revisit invalid answer',async({docs,t,control,message})=>{
  answer(docs.A);const second=docs.A.nodes[1];second.invalid=true;
  await control.click();assert.deepEqual(t.focuses,['A/2']);assert.equal(second.value,'Manual 1');
  assert.equal(message(),'Project detail A 2');
});
test('a cleared trusted edit remains a navigation target',async({docs,t,control})=>{
  answer(docs.A);docs.A.nodes[2].userEdit('');
  await control.click();assert.deepEqual(t.focuses,['A/3']);
});
test('all answered makes no focus or scroll',async({docs,t,control,message})=>{
  answer(docs.A);answer(docs.B);await control.click();
  assert.deepEqual(t.focuses,[]);assert.match(message(),/no more empty/i);
});
test('stale field before target stops without advancing',async({docs,t,control,message})=>{
  answer(docs.A);docs.A.nodes[1].label='Changed prompt';
  await control.click();assert.deepEqual(t.focuses,[]);assert.equal(control.cursor(),'');
  assert.match(message(),/changed|scan again/i);assert.ok(!called(t).includes('B'));
});
test('later stale field does not hide an earlier eligible target',async({docs,t,control})=>{
  docs.A.nodes[1].isConnected=false;await control.click();assert.deepEqual(t.focuses,['A/1']);
});
test('unloaded child never falls through to wrapped parent',async({docs,t,control,message})=>{
  docs.A.nodes[2].userEdit('No');docs.B.unloaded=true;
  await control.click();assert.deepEqual(t.focuses,[]);assert.equal(control.cursor(),'A/2');assert.match(message(),/changed/i);
},{after:'A/2'});
test('child URL changed after scan cannot receive focus',async({docs,t,control,message})=>{
  docs.B.location.href+='#new-page';
  await control.click();assert.deepEqual(t.focuses,[]);assert.equal(control.cursor(),'A/3');
  assert.match(message(),/changed|scan again/i);assert.deepEqual(called(t),['B']);
},{after:'A/3'});
test('rapid double activation cannot advance twice',async({control,t})=>{
  await Promise.all([control.click(),control.click()]);assert.deepEqual(t.focuses,['A/1']);
});
test('discard an old response after epoch invalidation',async({docs,t,control,message})=>{
  answer(docs.A);t.reply=r=>{control.invalidate();return r};
  await control.click();assert.deepEqual(called(t),['A']);assert.equal(control.cursor(),'');assert.equal(message(),'');
});
test('tab change between completed sends never causes an all-frame cancel',async({docs,t,control,message})=>{
  answer(docs.A);
  t.reply=(r,m)=>{
    if(m.options.mode!=='cancel'){control.stopPreviousTab();control.invalidate()}
    return r;
  };
  await control.click();await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(t.bad,[]);assert.deepEqual(called(t),['A']);assert.deepEqual(t.focuses,[]);
  assert.equal(control.cursor(),'');assert.equal(message(),'');
});
test('changing tabs during worker lookup cancels before any frame dispatch',async({t,control,message})=>{
  t.beforeGet=()=>{
    t.beforeGet=null;
    control.stopPreviousTab();control.invalidate();
  };
  await control.click();assert.deepEqual(t.focuses,[]);assert.deepEqual(called(t),[]);
  assert.equal(t.requests.filter(m=>m.options.mode==='cancel').length,1);
  assert.equal(control.cursor(),'');assert.equal(message(),'');
},{guard:true});
test('missing document binding cannot trigger unbound or all-frame execution',async({docs,t,control})=>{
  delete docs.A.rows[0].documentId;await control.click();
  assert.deepEqual(t.focuses,[]);assert.deepEqual(t.bad,[]);
},{guard:true});
test('synthetic submit event during focus is intercepted',async({docs,t,control,message})=>{
  let prevented=0,blocked=0;
  docs.A.nodes[0].onFocus=()=>docs.A.win.emit('submit',{
    preventDefault:()=>prevented++,stopImmediatePropagation:()=>blocked++
  });
  await control.click();assert.equal(prevented,1);assert.equal(blocked,1);
  assert.match(message(),/submit event was blocked/i);assert.equal(control.cursor(),'');
  assert.deepEqual(t.focuses,['A/1']);
});
for(const reason of ['interrupted','cancelled']){
  test(reason+' response stops all further frame dispatch',async({docs,t,control,message})=>{
    answer(docs.A);
    t.reply=(r,m)=>m.options.documentId==='A'?{...r,fields:[],[reason]:true}:r;
    await control.click();assert.deepEqual(called(t),['A']);assert.deepEqual(t.focuses,[]);
    assert.equal(control.cursor(),'');assert.doesNotMatch(message(),/no more empty/i);
  },{guard:true});
}
for(const key of ['documentId','id']){
  test('reject mismatched '+key+' in receipt',async({t,control,message})=>{
    t.reply=r=>({...r,fields:[{...r.fields[0],[key]:key==='documentId'?'B':'99'}]});
    await control.click();assert.equal(control.cursor(),'');assert.doesNotMatch(message(),/^Project detail/);
  },{guard:true});
}
test('do not treat unrecognized status as answered',async({docs,t,control,message})=>{
  answer(docs.A);
  t.reply=(r,m)=>m.options.documentId==='A'?{...r,fields:[{...r.fields[0],status:'unknown'}]}:r;
  await control.click();assert.deepEqual(called(t),['A']);assert.deepEqual(t.focuses,[]);
  assert.equal(control.cursor(),'');assert.doesNotMatch(message(),/no more empty/i);
},{guard:true});
test('focus redirected by the page cannot earn success',async({docs,control,message})=>{
  const a=docs.A;a.nodes[0].onFocus=()=>{a.page.activeElement=a.nodes[2]};
  await control.click();assert.equal(control.cursor(),'');assert.doesNotMatch(message(),/^Project detail/);
},{guard:true});
test('focus interruption wins over an apparent focused receipt',async({docs,control,message})=>{
  const a=docs.A;a.nodes[0].onFocus=()=>a.win.emit('pointerdown',{isTrusted:true});
  await control.click();assert.equal(control.cursor(),'');assert.doesNotMatch(message(),/^Project detail/);
},{guard:true});
// Separate functional probes. All scheduled timing scenarios stay unchanged.
async function rebind({docs,control}){
  const scan=await docs.A.context.fieldwork.run({},{mode:'scan'});
  const rows=scan.fields.map(f=>({...f,documentId:'A',frameId:0}));
  control.bind({...initial},[...rows,...docs.B.rows],'');
  return rows[0];
}
for(const method of ['microtask','timer','remove','owner']){
  test(method+' after focus must not advance the cursor',async({docs,control,message})=>{
    const {nodes,page}=docs.A;
    nodes[0].onFocus=node=>{
      const change=()=>{
        if(method==='owner')node.form={querySelector:()=>null,getAttribute:()=>null};
        else if(method==='remove'){node.isConnected=false;page.activeElement=page.body}
        else page.activeElement=nodes[2];
      };
      if(method==='timer')setTimeout(change,0);else queueMicrotask(change);
    };
    await control.click();
    await new Promise(r=>setTimeout(r,5));
    assert.equal(control.cursor(),'');assert.match(message(),/moved|changed|scan/i);
  },{guard:true});
}
for(const change of ['form','name','hidden','inactive']){
  test(change+' before dispatch cannot direct a student to stale data',async f=>{
    const {docs,active,t,control}=f;
    if(change==='form'){
      const form=()=>({querySelector:()=>null,getAttribute:()=>null});
      docs.A.nodes[0].form=form();await rebind(f);
      docs.A.nodes[0].form=form();
    }
    if(change==='name')docs.A.nodes[0].name='replacement';
    if(change==='hidden')docs.A.page.hidden=true;
    if(change==='inactive')t.beforeGet=()=>active.active=false;
    await control.click();assert.equal(control.cursor(),'');assert.deepEqual(t.focuses,[]);
    if(change==='inactive')assert.deepEqual(called(t),[]);
  },{guard:true});
}
test('a required preserved answer may be cleared after preview',async f=>{
  const {docs,t,control}=f,first=docs.A.nodes[0];
  first.userEdit('Previous');assert.equal((await rebind(f)).status,'preserved');
  answer(docs.A);answer(docs.B);first.userEdit('');await control.click();
  assert.deepEqual(t.focuses,['A/1']);assert.equal(control.cursor(),'A/1');
},{guard:true});
for(const confirmed of [false,true]){
  test(confirmed?'a validated selection counts as a choice':'filter text alone is not a choice',async f=>{
    const {docs,t,control}=f,first=docs.A.nodes[0],get=first.getAttribute.bind(first);
    first.tagName='INPUT';first.type='text';first.matches=s=>s==='input,textarea';
    first.getAttribute=k=>k==='role'?'combobox':k==='aria-valuetext'&&confirmed?'Boston':get(k);
    docs.A.page.body.querySelector=()=>null;
    assert.equal((await rebind(f)).kind,'combo');
    answer(docs.A);answer(docs.B);first.userEdit(confirmed?'Boston':'Bos');await control.click();
    assert.deepEqual(t.focuses,confirmed?[]:['A/1']);
  },{guard:true});
}
for(const kind of ['fields-only','wrong-frame','extra-frame','no-stop-status']){
  test(kind+' response cannot authorize another frame',async({docs,t,control,message})=>{
    answer(docs.A);
    t.reply=r=>{
      if(kind==='fields-only')return {fields:r.fields};
      if(kind==='wrong-frame')return {...r,fields:r.fields.map(f=>({...f,frameId:99}))};
      if(kind==='extra-frame')return {...r,frames:2};
      const {cancelled,...rest}=r;return rest;
    };
    await control.click();assert.deepEqual(called(t),['A']);assert.deepEqual(t.focuses,[]);
    assert.equal(control.cursor(),'');assert.match(message(),/changed|scan again/i);
  },{guard:true});
}
(async()=>{
  let passed=0,failed=0,gaps=0;
  for(const x of tests){
    if(x.batch&&!process.argv.includes('--batched'))continue;
    try{
      const f=await setup(x.after);await x.fn(f);
      assert.equal(f.control.active(),false);assert.deepEqual(f.t.bad,[]);assert.deepEqual(f.t.writes,[]);
      assert.deepEqual(f.t.events,[]);assert.deepEqual(f.t.scrolls,f.t.focuses);
      console.log('PASS',x.name);passed++;
    }catch(e){
      const observed=x.guard&&process.argv.includes('--observe');
      console.log(observed?'GAP':'FAIL',x.name,e.message.slice(0,260));if(observed)gaps++;else failed++;
    }
  }
  console.log('passed',passed,'observed gaps',gaps,'failed',failed);
  process.exitCode=failed?1:0;
})();
