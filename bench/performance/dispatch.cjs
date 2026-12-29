'use strict';
// Deterministic dispatch checks. The browser suite covers the corresponding
// writes. These mocks only count module injections and document targets.
const path=require('node:path');
const assert=require('node:assert/strict');
const ext=process.argv[2]||path.join(__dirname,'../../extension');
const url='http://localhost/application';
const frames=[{documentId:'top',frameId:0},{documentId:'child',frameId:1}];
const calls=[];
let onCommand;
const chrome=globalThis.chrome={
  sidePanel:{async setPanelBehavior(){}},
  storage:{local:{async setAccessLevel(){}}},
  runtime:{onMessage:{addListener(){}}},
  tabs:{async get(){return {url}}},
  scripting:{
    async executeScript(details){
      if(details.files){calls.push('modules');return frames}
      const [id]=details.target.documentIds;
      const options=details.args[1];
      calls.push([id,options.mode,options.preview]);
      const frame=frames.find(f=>f.documentId===id);
      if(!frame)throw Error('No document with id '+id);
      const result=onCommand?await onCommand(options):{fields:[]};
      return [{...frame,result}];
    }
  }
};
require(path.resolve(ext,'worker.js'));
const run=(mode,options={})=>fieldworkRun(7,{},{mode,targetURL:url,...options});

(async()=>{
  await run('scan');
  assert.deepEqual(calls.splice(0),['modules',['top','scan',undefined],['child','scan',undefined]]);
  const preview=[{documentId:'child',id:'one'},{documentId:'child',id:'two'},{documentId:'top',id:'one'}];
  await run('fill',{preview});
  assert.deepEqual(calls.splice(0),[['child','fill',['one','two']],['top','fill',['one']]]);
  for(const mode of ['focus','apply','attach']){
    await run(mode,{documentId:'child',id:'two'});
    assert.deepEqual(calls.splice(0),[['child',mode,undefined]]);
  }
  await assert.rejects(run('fill',{preview:[{documentId:'old',id:'one'}]}),/document has changed/i);
  assert.deepEqual(calls.splice(0),[['old','fill',['one']]]);
  await assert.rejects(run('fill',{targetURL:url+'/elsewhere',preview}),/page changed/i);
  assert.deepEqual(calls,[]);

  const get=chrome.tabs.get;
  let release;
  chrome.tabs.get=()=>new Promise(resolve=>{release=resolve});
  const starting=run('fill',{preview});
  await assert.rejects(run('fill',{preview}),/busy/);
  assert.equal((await run('cancel')).cancelled,true);
  release({url});
  assert.equal((await starting).cancelled,true);
  assert.deepEqual(calls,[]);
  chrome.tabs.get=get;

  let start,stop,operation;
  const dispatched=new Promise(resolve=>{start=resolve});
  onCommand=opts=>{
    if(opts.mode==='fill'){
      operation=opts.operation;
      return new Promise(resolve=>{stop=resolve;start()});
    }
    assert.equal(opts.mode,'cancel');
    assert.equal(opts.operation,operation);
    const result={cancelled:true,fields:[]};
    stop(result);
    return result;
  };
  const active=run('fill',{preview:preview.slice(0,2)});
  await dispatched;
  await assert.rejects(run('cancel',{targetURL:url+'/new'}),/page changed/i);
  assert.equal((await run('cancel')).cancelled,true);
  assert.equal((await active).cancelled,true);
  assert.deepEqual(calls.splice(0),[['child','fill',['one','two']],['child','cancel',undefined]]);
  onCommand=undefined;
  await run('scan');
  assert.equal(calls[0],'modules');
  console.log('PASS document dispatch, missing or stale preview, busy guard, early and active Stop, and full rescan');
})().catch(error=>{console.error(error);process.exitCode=1});
