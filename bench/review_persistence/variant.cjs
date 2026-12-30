'use strict';
// Isolated display experiment. No changes to the page engine or stored profile.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const root=path.resolve(__dirname,'../..');
const lock=JSON.parse(fs.readFileSync(path.join(root,'results/release_qa/0.3.3/lock.json')));
function replaceOnce(src,anchor,next){
  assert.equal(src.split(anchor).length,2,'Missing or ambiguous anchor: '+anchor);
  return src.replace(anchor,()=>next);
}

// A verification scan is not a fresh student request to retry a rejected
// field. Use the previous view only to retain unchanged, unattempted preview
// items. Never recover old values, editor state, choices or capability tokens.
function keepReview(previous,scan){
  function unique(fields){
    const map=new Map();
    for(const f of fields){
      const key=rowKey(f);
      map.set(key,map.has(key)?null:f);
    }
    return map;
  }
  const old=unique(previous.fields),now=unique(scan.fields);
  const clear=completeRead(previous)&&completeRead(scan);
  scan.changedRequired=previous.fields.some(f=>manualRequired(f)&&!samePrompt(f,now.get(rowKey(f))));
  for(let i=0;i<scan.fields.length;i++){
    const f=scan.fields[i];
    if(f.status!=='ready')continue;
    const prior=old.get(rowKey(f));
    if(clear&&now.get(rowKey(f))===f&&prior?.status==='ready'&&samePrompt(prior,f))continue;
    // No stale suggestion or confirmation controls. Keep focus navigation
    // and offer a new preview without voting, writing or caching an answer.
    const {documentId,frameId,id,kind,key,label,required,scope,policy}=f;
    scan.fields[i]={documentId,frameId,id,kind,key,label,required,scope,policy,
      status:'retry',value:'',reason:'Still blank. Check the field on the page or scan again to retry.'};
  }
}

function edit(base,out){
  assert.notEqual(path.resolve(base),path.resolve(out));
  assert.notEqual(path.resolve(out),path.resolve(root,'extension'));
  let src=fs.readFileSync(path.join(base,'panel.js'),'utf8');
  assert.equal(createHash('sha256').update(src).digest('hex'),lock.sources['panel.js']);
  const edit=(a,b)=>{src=replaceOnce(src,a,b)};
  edit("const statuses={ready:", "const statuses={retry:'Review',ready:");
  edit("const pending=f=>['suggested','review','file']", "const pending=f=>['suggested','review','file','retry']");
  edit("if((family||f.policy==='unknown')&&pending(f)", "if(f.status!=='retry'&&(family||f.policy==='unknown')&&pending(f)");
  edit("opts.preview=data.fields.map(", "opts.preview=data.fields.filter(x=>x.status!=='retry').map(");
  const point='async function operate(';
  edit(point,keepReview.toString()+'\n'+point);
  const completed='      scanned.lostAnswers=retained<previous.length;';
  edit(completed,completed+'\n      keepReview(data,scanned);');
  const warn='  if(data?.lostAnswers)';
  edit(warn,"  if(data?.changedRequired)warnings.push('A required question changed or disappeared. Check the updated form.');\n"+warn);
  const groups='    if(!count(groups.find(';
  edit(groups,"    if(post&&ready)groups.splice(3,0,['ready','Ready',f=>f.status==='ready']);\n"+groups);
  fs.writeFileSync(path.join(out,'panel.js'),src,{flag:'wx'});
}
module.exports=edit;
if(require.main===module)edit(process.argv[2],process.argv[3]);
