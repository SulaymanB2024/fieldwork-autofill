'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),os=require('node:os');
const assert=require('node:assert/strict'),stage=require('./guarded.cjs');
const base=path.resolve(__dirname,'../../extension');
const p=path.resolve(__dirname,'../location_context/checks.cjs'),test=fs.readFileSync(p,'utf8');
const env=vm.runInNewContext(test.slice(0,test.indexOf('const cases=[];'))+'\nenvironment',
  {require,__dirname:path.dirname(p),process:{argv:[]},queueMicrotask});
const checked=require('../../results/known_phrases/contracts.json');
const compiler=fs.mkdtempSync(path.join(os.tmpdir(),'menu-check-'));
try{
  stage(base,compiler);
  for(const name of ['policy','academic','student','geo'])fs.copyFileSync(path.join(base,name+'.js'),path.join(compiler,name+'.js'));
  const candidate=env(compiler);
  for(const {query,expected} of checked.evidence)assert.equal(candidate.sample(query).actual,expected,query.label);
  const label='Please choose the country where you currently live.';
  let tests=0;
  for(const mode of ['United States (+1)','United States +1','United States (＋1)','United States Phone code',
                      'United States Dialing prefix',['United States','+1'],['United States','US'],'United States']){
    const items=['Canada',mode];
    const value=mode==='United States'||Array.isArray(mode)&&mode[1]==='US'?'United States':'';
    for(const opts of [items,items.slice().reverse()]){
      const r=candidate.sample({kind:'select',label,opts});
      assert.equal(r.actual,value,'country or phone '+JSON.stringify(mode));
      tests++;
    }
  }
  console.log(checked.evidence.length,'original checks and',tests,'country permutations passed');
}finally{fs.rmSync(compiler,{recursive:true,force:true})}
