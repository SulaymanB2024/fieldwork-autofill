// Offline research replay. Run only on the reviewed, unmodified study files and matching local packages.
// node replay.cjs [directory of unpacked snapshots]
// Writes NDJSON to stdout. No imports from the extensions or browser activity.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),vm=require('node:vm'),assert=require('node:assert/strict');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const read=f=>fs.readFileSync(path.join(__dirname,f));
const roots=process.argv.length>2?process.argv.slice(2):['../job-autofill'].map(x=>path.resolve(__dirname,x));
const data=JSON.parse(read('choice-inputs.json'));
const diagnostics=JSON.parse(read('diagnostic-inputs.json'));
const audit=read('slices.json');
assert.equal(sha(audit),'3b620f8602b81d995088a53d38676a945b60dfb4016556363418e12e328be8ed');
for (const def of JSON.parse(audit)){
  const file=roots.map(root=>path.join(root,def.product,def.file)).find(x=>fs.existsSync(x));
  assert.ok(file,def.file);
  const b=fs.readFileSync(file);
  assert.equal(sha(b),def.sha256);
  const body=def.segments.map(s=>{
    if(typeof s==='string')return s;
    const sample=b.subarray(s.start,s.end);
    assert.equal(sha(sample),s.sha256);
    return sample.toString('utf8');
  }).join('');
  const run=new vm.Script(`"use strict";(()=>{
    const {input,query,rows}=JSON.parse(trial);
    const items=(rows||[]).map(([key,textContent])=>({keyId:key,textContent,value:'bucket'+key,
      getAttribute:k=>k==='data-automation-label'?textContent:null}));
    const chosen=(()=>{${body}})();
    return JSON.stringify(${def.group==='choice'?'chosen?.keyId??null':'chosen'});
  })()`,{filename:def.id});
  const call=obj=>JSON.parse(run.runInNewContext({trial:JSON.stringify(obj)},{timeout:300,contextCodeGeneration:{strings:false,wasm:false}}));
  if(def.group==='choice'){
    for(const f of data) for(const order of ['ab','ba']){
      const selected=call({query:f.query,rows:[...order].map(k=>[k,f.options[k]])});
      assert.ok(['a','b','label_only',null].includes(selected));
      const result=f.expected===null?(selected===null?'abstained':'unsafe_pick'):(selected===null?'missed':selected===f.expected?'correct':'wrong_pick');
      console.log(JSON.stringify({slice:def.id,case:f.id,order,selected,result}));
    }
  }else{
    for (const d of diagnostics.filter(x=>x.slice===def.id)) console.log(JSON.stringify({slice:def.id,case:d.id,output:call({input:d.input})}));
  }
}
