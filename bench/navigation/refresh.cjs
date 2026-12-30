'use strict';
// Hold only the transport completion. The actual side-panel state machine
// decides whether an answer or an error belongs to the active scan.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(process.argv[2]||path.resolve(__dirname,'../../extension'),'panel.js'),'utf8');
const inert=()=>{};
function deferred(){
  let resolve,reject;
  const wait=new Promise((ok,err)=>{resolve=ok;reject=err});
  return {resolve,reject,wait};
}
function setup(){
  const listener={addListener:inert,addEventListener:inert};
  const el={...listener};
  const pending=deferred(),called=deferred(),log=[],messages=[];
  const stage=async mode=>{
    log.push(mode);
    if(mode==='scan'||mode==='attach'){
      called.resolve(mode);return pending.wait;
    }
    if(mode==='fill')return {fields:[{documentId:'doc',frameId:0,id:'2',label:'Resume',key:'resume',kind:'file',status:'file',required:true}]};
    if(mode==='decide')return {fields:[{documentId:'doc',frameId:0,id:'1',label:'Choice',status:'filled',proof:1}]};
    if(mode==='undo')return {fields:[],reverted:1};
    throw Error('Unexpected mode '+mode);
  };
  const ctx=vm.createContext({stage,messages,log,
    navigator:{locks:{request:()=>new Promise(()=>{})}},
    window:{scrollTo:inert},document:{...listener,querySelector:()=>el,querySelectorAll:()=>[]},
    // Keep both opening reads pending while this test owns the active scan.
    chrome:{tabs:{query:()=>new Promise(()=>{}),onUpdated:listener,onActivated:listener},storage:{onChanged:listener},
      runtime:{sendMessage:()=>Promise.resolve({})}},
  });
  vm.runInContext(source,ctx);
  vm.runInContext(`
    tab={id:4,url:'https://example.invalid/application'};
    profile={firstName:'One'};
    data={fields:[{id:'1',documentId:'doc',quickChoice:true},
      {documentId:'doc',frameId:0,id:'2',label:'Resume',key:'resume',kind:'file',status:'file',required:true}]};
    resumeRevision='rev';
    send=options=>stage(options.mode);
    savedPdf=async()=>({});
    foot=()=>{};
    render=()=>log.push('render');
    notify=t=>messages.push(t);
    globalThis.fixture={
      action:m=>operate(m,m==='decide'?data.fields[0]:null,null,'No'),
      rescan:inspect,
      move:(read)=>{current=read;return tabChange()},
      target:read=>current=read,
      replace:next=>{
        ++epoch;busy=false;
        tab={id:5,url:'https://example.invalid/next'};
        data=next;lastAction='';problem='';
      },
      state:()=>({data,lastAction,busy,problem,tab:tab?.id})
    };
  `,ctx);
  return {api:ctx.fixture,pending,called,log,messages};
}

const latest={fields:[{id:'1',documentId:'new',label:'New form',status:'review'}]};
const old={fields:[{id:'1',documentId:'doc',label:'Choice',status:'preserved',proof:1}]};
async function afterChange(mode,present,error){
  const {api,pending,called,log,messages}=setup();
  const action=api.action(mode);
  assert.equal(await called.wait,mode==='fillPdf'?'attach':'scan');
  const next=present?JSON.parse(JSON.stringify(latest)):null;
  api.replace(next);
  if(error)pending.reject(Error('Old page failure'));else pending.resolve(JSON.parse(JSON.stringify(old)));
  await action;
  assert.equal(api.state().data,next);
  assert.equal(api.state().lastAction,'');
  assert.equal(api.state().busy,false);
  assert.deepEqual(messages,[]);
  assert.equal(log.includes('render'),false);
}
async function tabOrder(){
  const {api,pending,log}=setup();
  const first=api.move(()=>pending.wait);
  await api.move(async()=>({id:9,url:'https://example.invalid/live'}));
  pending.resolve({id:5,url:'https://example.invalid/old'});
  await first;
  assert.equal(api.state().tab,9);assert.deepEqual(log,['render']);
}
async function pendingInspect(){
  const {api,pending,log}=setup();
  api.target(()=>pending.wait);
  const wait=api.rescan();
  api.replace(latest);
  pending.resolve({id:4,url:'https://example.invalid/old'});
  await wait;
  assert.equal(api.state().tab,5);assert.equal(api.state().data,latest);
  assert.deepEqual(log,[]);
}
async function ordinary(mode){
  const {api,pending,called,messages,log}=setup();
  const action=api.action(mode);
  await called.wait;
  pending.resolve(JSON.parse(JSON.stringify(old)));
  await action;
  assert.equal(api.state().tab,4);assert.equal(api.state().busy,false);
  assert.equal(api.state().lastAction,mode==='undo'?'undo':'fill');
  assert.equal(log.filter(m=>m==='render').length,1);assert.equal(messages.length,1);
}
(async()=>{
  const tests=[['out-of-order changes',tabOrder],['stale target lookup',pendingInspect]];
  for(const mode of ['decide','undo','fillPdf']){
    tests.push([mode+' ordinary',()=>ordinary(mode)]);
    for(const present of [true,false])for(const error of [true,false]){
      tests.push([[mode,present?'next':'blank',error?'rejected':'resolved'].join(' '),
        ()=>afterChange(mode,present,error)]);
    }
  }
  let failed=0;
  for(const [name,run] of tests){
    const alarm=setTimeout(()=>{console.error('Timed out',name);process.exit(1)},3000);
    try{await run()}
    catch(e){failed++;console.log('FAIL',name,e.message.split('\n')[0])}
    finally{clearTimeout(alarm)}
  }
  console.log('panel checks',tests.length,'passed',tests.length-failed,'failed',failed);
  process.exitCode=failed?1:0;
})().catch(e=>{console.error(e);process.exitCode=1});
