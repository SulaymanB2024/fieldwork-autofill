'use strict';
const {execute}=require('./clock.cjs');
const path=require('node:path');
const assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]||path.join(__dirname,'../../extension'));
const pair=async(plan,arm)=>[await execute(root,'base',plan),await execute(root,arm,plan)];
const actual=result=>result.clicks.map(x=>x[1]);
const show=result=>({ms:result.ms,writes:result.writes.length,clicks:actual(result),verified:result.verified});
const long=(count)=>Array.from({length:count},(_,i)=>['x'+i,'Question '+i]);
function replace(kind,correction){
  return {kind,query:c=>{
    c.after(315,()=>c.remount([[correction?'stale':'right']]));
    if(correction)c.after(405,()=>c.rows([['right']]));
  }};
}
function partial(correction){
  // An initial filter may run against yesterday's local catalog until
  // hydration replaces it. Refresh after a stale request is slower than
  // the normal search on the now-warm catalog.
  let hydrated=false;
  return {kind:'discipline',open:c=>{
      c.busy(false);c.status('Type at least 2 characters');c.after(1200,()=>{hydrated=true});
    },
    query:c=>{
      const stale=correction&&!hydrated;
      c.busy(true);
      if(stale)c.after(400,()=>{c.busy(false);c.rows([['stale']])});
      c.after(stale?1810:905,()=>{c.busy(false);c.rows([['right']])});
    }};
}
function simplify(result){
  const {geometry,styles,labels,...behavior}=result;
  return behavior;
}
async function main(){
  for(const kind of ['school','city'])for(const correction of [false,true]){
    const [base,arm]=await pair(replace(kind,correction),'remount');
    console.log(kind,'remount',correction?'late correction':'single paint',show(base),show(arm));
    assert.deepEqual(actual(base),['right']);
    assert.deepEqual(actual(arm),[correction?'stale':'right']);
    assert(arm.verified);
  }
  for(const correction of [false,true]){
    const base=await execute(root,'base',partial(correction)),arm=await execute(root,'partial',partial(correction));
    console.log('discipline early filter',correction?'late correction':'single paint',show(base),show(arm));
    assert.deepEqual(actual(base),['right']);
    assert.deepEqual(actual(arm),[correction?'stale':'right']);
  }
  for(const plan of [
    {kind:'city',state:'—'}, {kind:'school',target:'...'}, {kind:'degree',target:'—'},
    {kind:'discipline',target:'---'}, {kind:'school',target:'Other'}
  ]){
    const [base,arm]=await pair(plan,'preflight');
    assert.deepEqual(await execute(root,'combined',plan),arm);
    assert.equal(arm.focuses,0);assert.equal(arm.ms,0);
    assert(!arm.writes.length&&!arm.picked&&!arm.verified&&!base.picked&&!base.verified);
    console.log(plan.kind,'rejected before focus',base.ms,arm.ms,'virtual ms');
  }
  const checks=[];
  for(const kind of ['school','discipline','city','degree']){
    const mount=(c,fn)=>kind==='city'?c.after(220,()=>fn(c)):fn(c);
    function scenario(name,fn,expected=[],onMouse){
      const plan={kind,[kind==='city'?'query':'open']:c=>mount(c,fn),onMouse};
      checks.push({name:kind+' '+name,plan,expected});
    }
    scenario('long list',c=>c.rows([...long(249),['right']]),['right']);
    scenario('hidden dupe',c=>c.rows([['right'],['wrong',undefined,{hidden:true}]]),['right']);
    scenario('disabled dupe',c=>c.rows([['right'],['wrong',undefined,{disabled:true}]]),['right']);
    scenario('two identical labels',c=>c.rows([['a'],['b']]));
    scenario('normalized dupe',c=>c.rows([['a'],['b',c.choice.toUpperCase()]]));
    scenario('first row disabled and irrelevant',c=>c.rows([['x','Decoy',{disabled:true}],['right']]),['right']);
    scenario('all unrelated until filter',c=>c.rows([['x','Decoy'],['y','Unrelated']]));
    scenario('hidden option becomes eligible',c=>{c.rows([['a'],['b',undefined,{hidden:true}]]);c.after(20,()=>{c.box.children[1].hidden=false})});
    scenario('manual edit',c=>{c.busy(true);c.after(211,()=>{c.input.value='Manual entry'})});
    scenario('loses focus',c=>{c.busy(true);c.after(211,()=>c.input.blur())});
    scenario('disabled first',c=>{c.rows([['a',undefined,{disabled:true}]]);c.after(160,()=>c.rows([['right']]))},['right']);
    scenario('busy then duplicate',c=>{c.busy(true);c.rows([['a']]);c.after(110,()=>{c.rows([['a'],['b']]);c.busy(false)})});
    scenario('late duplicate',c=>{c.rows([['a']]);c.after(30,()=>c.rows([['a'],['b']]))});
    scenario('late relabel',c=>{c.rows([['stale']]);c.after(30,()=>c.rows([['right']]))},['right']);
    scenario('replacement at mousedown',c=>c.rows([['a']]),[],c=>c.rows([['b']]));
    scenario('new duplicate at mousedown',c=>c.rows([['a'],['b','No match']]),[],c=>{c.box.children[1].innerText=c.choice});
    scenario('cancel while busy',c=>{c.busy(true);c.after(211,()=>c.cancel())});
    scenario('valid near deadline',c=>{c.after(kind==='city'?6270:6140,()=>c.rows([['right']]))},['right']);
    scenario('empty then response',c=>{c.busy(true);c.after(20,()=>{c.busy(false);c.status('No results')});c.after(450,()=>c.rows([['right']]))},['right']);
    scenario('timeout',()=>{});
  }
  for(const test of checks.filter(t=>t.plan.kind==='city')){
    for(const site of ['lever','greenhouse']){
      checks.push({...test,name:site+' '+test.name,plan:{...test.plan,site}});
    }
  }
  for(const kind of ['city','school','discipline']){
    for(const correction of [false,true])checks.push({name:kind+' remount '+correction,plan:replace(kind,correction),expected:['right']});
  }
  for(const [name,items,expected] of [
    ['broad only',[['broad','Bachelors Degree']],['broad']],
    ['direct over broad',[['direct'],['broad','Bachelors Degree']],['direct']],
    ['duplicate direct blocks broad',[['a'],['b'],['c','Bachelors Degree']],[]],
    ['duplicate broad',[['a','Bachelors Degree'],['b','Bachelors Degree']],[]],
    ['hidden direct',[['a',undefined,{hidden:true}],['broad','Bachelors Degree']],['broad']],
  ])checks.push({name:'degree '+name,plan:{kind:'degree',open:c=>c.rows(items)},expected});
  for(const {name,plan,expected} of checks){
    const [base,arm]=await pair(plan,'filtered');
    assert.deepEqual(simplify(arm),simplify(base),name);
    const preflight=await execute(root,'preflight',plan);
    assert.deepEqual(simplify(preflight),simplify(base),name+' preflight');
    assert.deepEqual(await execute(root,'combined',plan),arm,name+' combined');
    assert.deepEqual(actual(base),expected,name);
    if(name.endsWith('manual edit'))assert.equal(base.final,'Manual entry');
    if(name.endsWith('timeout'))assert.equal(base.ms,plan.kind==='city'?(plan.site==='greenhouse'?6700:6550):6250,name);
    if(name.endsWith('valid near deadline'))assert(base.verified,name);
    if(plan.site==='lever')assert.deepEqual(base.keys.slice(0,2),[[0,'keydown','End'],[0,'keyup','End']]);
    if(name.includes('long list'))console.log(name,
      'geometry',base.geometry,arm.geometry,'style',base.styles,arm.styles,'innerText',base.labels,arm.labels);
  }
  console.log(checks.length,'paired cases per arm (filtered, preflight, combined) identical in virtual duration, events, selection keys, values, and verification.');
}
main().catch(e=>{console.error(e);process.exitCode=1});
