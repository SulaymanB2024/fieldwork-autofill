'use strict';
// Layer the dial-code experiment onto the verified three-phrase variant.
// Keep the earlier one-control evidence reproducible on its original engine.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const original=require('./variant.cjs');
function geographicCountryList(options){
  return options.length>0&&!Array.from(options).some(o=>
    /(?:\+\s*[\d(]|(?:dial(?:l?ing)?|calling|phone|mobile)\s*(?:code|prefix|number))/iu.test(
      String(o.label).normalize('NFKC')+' '+String(o.value).normalize('NFKC')));
}
function stage(base,dest){
  assert.notEqual(path.resolve(base),path.resolve(dest));
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),'short-phrases-'));
  try{
    original(base,temp);
    const source=fs.readFileSync(path.join(temp,'engine.js'),'utf8');
    const stored=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../../results/known_phrases/contracts.json'),'utf8'));
    assert.equal(createHash('sha256').update(source).digest('hex'),stored.engine);
    const anchor="  const neutral=/^(?:general|personal|contact|applicant|candidate|application|additional)";
    assert.equal(source.split(anchor).length,2);
    const rule="  if(home&&prompt.kind==='select'&&!geographicCountryList(e.options))return prior;\n";
    const code=source.replace(anchor,()=>rule+anchor).replace('function shortFact(prompt,e,prior,heads){',
      ()=>geographicCountryList.toString()+'\nfunction shortFact(prompt,e,prior,heads){');
    fs.writeFileSync(path.join(dest,'engine.js'),code,{flag:'wx'});
  }finally{fs.rmSync(temp,{recursive:true,force:true})}
}
module.exports=stage;
if(require.main===module)stage(process.argv[2],process.argv[3]);
