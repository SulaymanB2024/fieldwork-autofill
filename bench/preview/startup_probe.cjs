'use strict';
// Offline control-flow experiment. No browser, real storage, workers or timing data.
// Every independent asynchronous API call receives a manually-advanced turn.
// A turn is a dependency boundary. It has no assumed cost in milliseconds.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const dir=process.argv[2]||path.resolve(__dirname,'../../extension');
const source=name=>fs.readFileSync(path.join(dir,name+'.js'),'utf8');
const modules=['learning','intelligence','resume'].map(source);
const [base,candidate]=require('./probe_source.cjs')(source('panel'),'startup','panel');
const copy=o=>JSON.parse(JSON.stringify(o));
const next=()=>new Promise(resolve=>setImmediate(resolve));
const original={id:7,windowId:1,url:'https://example.invalid/form'};
const alternate={id:8,windowId:1,url:'https://example.invalid/other'};
const identity={firstName:'Synthetic'};
const ready={id:'1',documentId:'d1',frameId:0,kind:'text',key:'firstName',label:'First name',value:'Synthetic',status:'ready',policy:'fact',required:true};
const file={id:'2',documentId:'d1',frameId:0,kind:'file',key:'resume',label:'Resume',value:'',status:'file',policy:'file',required:true};
const no=()=>{};
async function open(code,mode){
  const queue=[],calls=[],messages=[],rendered=[],steps=[],writes=[],listeners={};
  const storage={profile:mode==='emptyProfile'?{}:identity,memory:mode==='expired'?[{expires:0,id:'expired'}]:[],
    resumeName:'sample.pdf',resumeRevision:'synthetic-v1',localSuggestions:mode==='optedIn'};
  const dom={},attrs={};let selected=original,lock=false,reads=0,requests=0;
  function pending(name,fn){
    calls.push(name);
    return new Promise((resolve,reject)=>queue.push({name,release(){try{resolve(fn())}catch(e){reject(e)}}}));
  }
  function hook(k){return {addListener(fn){listeners[k]=fn}}}
  const chrome={
    storage:{onChanged:hook('storage'),local:{
      get(keys){
        assert.ok(!keys.includes('resume'));
        const initial=++reads===1;
        assert.equal(lock,initial);
        return pending(initial?'load':'recheck',()=>{
          const result=Object.fromEntries(keys.map(k=>[k,storage[k]]));
          if(!initial&&mode==='profileMismatch')result.profile={firstName:'Revised'};
          if(!initial&&mode==='freshMemory')result.memory=[{id:'approved',expires:4102444800000}];
          return copy(result);
        });
      },
      set(v){
        assert.equal(lock,true);assert.deepEqual(Object.keys(v),['memory']);
        writes.push(copy(v));return pending('prune',()=>Object.assign(storage,copy(v)));
      }
    }},
    tabs:{onActivated:hook('tab'),onUpdated:hook('url'),query(q){
      assert.ok(q.active&&q.currentWindow); const n=++requests;
      const snap=copy(selected);
      return pending('activeTab',()=>{
        if(n>1&&mode==='tabMismatch')return [alternate];
        if(n>1&&mode==='urlMismatch')return [{...original,url:alternate.url}];
        return [snap];
      });
    }},
    runtime:{sendMessage(msg){
      assert.equal(lock,false);messages.push(copy(msg));
      return pending('worker('+msg.options.mode+')',()=>mode==='error'?{error:'Document unavailable'}:
        {fields:mode==='noFields'?[]:mode==='reviewOnly'?[file]:[ready,file]});
    }}
  };
  const navigator={locks:{request(_,fn){return pending('lock',async()=>{lock=true;try{return await fn()}finally{lock=false}})}}};
  function element(key){
    let html='';
    return {addEventListener:no,setAttribute:(k,v)=>{attrs[key+'/'+k]=String(v)},insertAdjacentHTML:(p,s)=>{html+=s},
      get innerHTML(){return html},set innerHTML(v){
        html=v;
        if(key==='#actions'){
          const action=v.match(/data-action="(.*?)"/)?.[1];
          rendered.push([action,!!dom['#rescan'].disabled]);
        }
      }};
  }
  const document={addEventListener:no,querySelector:s=>dom[s]??=element(s),querySelectorAll:()=>[]};
  const ctx=vm.createContext({window:{scrollTo:no},document,navigator,chrome,URL,setTimeout:no,clearTimeout:no});
  for(const file of modules)vm.runInContext(file,ctx);
  vm.runInContext(code,ctx,{filename:'panel.js'});
  async function drain(){
    await next();
    for(let i=0;queue.length;i++){
      assert.ok(i<15);
      const batch=queue.splice(0);steps.push(batch.map(c=>c.name));
      for(const op of batch)op.release();
      await next();
    }
  }
  if(mode==='switchWhileOpening'||mode==='leaveWhileOpening'){
    await next();
    if(mode==='switchWhileOpening'){selected=alternate;listeners.tab({windowId:1});}
    else dom['#profileTab'].onclick();
  }
  await drain();
  if(mode==='rescan'){
    selected=alternate;dom['#rescan'].onclick({type:'click',id:99});await drain();
  }
  const ui=Object.fromEntries(['#actions','#domain','#summary','#review','#warning','#filters','#notification']
      .map(k=>[k,[dom[k]?.innerHTML,dom[k]?.textContent]]));
  ui.attrs=attrs;
  ui.sections=['#app','#profile','#manage'].map(k=>dom[k]?.hidden);
  assert.equal(dom['#notification']?.textContent,undefined);
  return {calls,messages,rendered,steps,writes,ui,route:vm.runInContext('route',ctx)};
}
(async()=>{
  const comparable=['ready','expired','noFields','reviewOnly','emptyProfile','profileMismatch','error','freshMemory','optedIn','rescan'];
  for(const mode of comparable){
    const old=await open(base,mode),cur=await open(candidate,mode);
    if(/fillPdf/.test(old.ui['#summary'][0])){
      // The saved résumé moved from its own card into the main button.
      assert.match(cur.ui['#actions'][0],/data-action="fillPdf"/);
      assert.ok(!cur.ui['#summary'][0].includes('fillPdf'));
      for(const k of ['#actions','#summary']){delete cur.ui[k];delete old.ui[k]}
      cur.pdf=true;
    }
    assert.deepEqual(cur.ui,old.ui);assert.deepEqual(cur.messages,old.messages);assert.deepEqual(cur.writes,old.writes);
    assert.equal(cur.messages.length,['profileMismatch','emptyProfile'].includes(mode)?0:mode==='rescan'?2:1);
    for(const m of cur.messages){
      assert.equal(m.options.mode,'scan');assert.deepEqual(m.profile,identity);
      assert.equal(m.options.targetURL,m.tabId===original.id?original.url:alternate.url);
      assert.ok(!('resume' in m.options)&&!('file' in m.options));
      if(mode==='freshMemory')assert.equal(m.options.memory[0].id,'approved');
    }
    if(mode==='expired')assert.deepEqual(cur.writes,[{memory:[]}]);else assert.deepEqual(cur.writes,[]);
    if(mode==='emptyProfile')assert.deepEqual(cur.rendered,[['setup',false]]);
    else assert.deepEqual(cur.rendered[0],['cancel',true]);
    if(mode==='ready'){
      assert.deepEqual(old.rendered,[['scan',false],['cancel',true],['fill',false]]);
      assert.deepEqual(cur.rendered,[['cancel',true],['fill',false]]);
      assert.ok(cur.pdf);
      console.log('Baseline',JSON.stringify(old.steps),JSON.stringify(old.rendered));
      console.log('Proposal',JSON.stringify(cur.steps),JSON.stringify(cur.rendered));
    }
    console.log('PASS',mode);
  }
  for(const mode of ['tabMismatch','urlMismatch','switchWhileOpening','leaveWhileOpening']){
    const cur=await open(candidate,mode);
    assert.deepEqual(cur.messages,[]);assert.deepEqual(cur.writes,[]);
    if(mode==='leaveWhileOpening')assert.equal(cur.route,'profile');
    if(mode.endsWith('Mismatch'))assert.match(cur.ui['#summary'][0],/Tab changed/);
    console.log('PASS',mode);
  }
})().catch(e=>{console.error(e);process.exitCode=1});
