'use strict';
// Experimental overlay. Inputs must be the QA-verified extension from 0.3.3.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const crypto=require('node:crypto');
const root=path.resolve(__dirname,'../..');
const lock=JSON.parse(fs.readFileSync(path.join(root,'results/release_qa/0.3.3/lock.json'),'utf8'));

function edit(s,key,value){
  assert.equal(s.split(key).length,2,'Ambiguous anchor: '+key);
  return s.replace(key,()=>value);
}

// Parse only a system name plus a clearly delimited campus. Preserve the
// full place, including direction and accents. Never abbreviate either side.
function campusKey(input){
  const text=clean(input).normalize('NFC').toLowerCase();
  if(text.length>160)return '';
  const parts=text.split(/ (?:at|[-–—]) /);
  if(parts.length!==2)return '';
  const school=parts[0].replace(/^the /,''),site=parts[1];
  if(!/^university of [\p{L}\p{M}]{2,}(?: [\p{L}\p{M}]+){0,4}$/u.test(school)||
     !/^[\p{L}\p{M}]{2,}(?: [\p{L}\p{M}]+){0,3}$/u.test(site))return '';
  if(/\b(?:college|institute|department|degree|program|school|medical|campus|system|annex|extension|online|graduate|undergraduate|main|other|unknown|remote|none|all|or|and|not|applicable)\b/.test(text)||
     /\buniversity\b/.test(site))return '';
  return school+'|'+site;
}

function literalMonthPattern(f,hint){
  const e=f.e,format=f.academic?.format||hint;
  if(f.kind!=='text'||e?.type!=='text'||f.academic?.part!=='date'||!['mm/yyyy','yyyy-mm'].includes(format))return false;
  if(f.academic.format&&hint&&f.academic.format!==hint)return false;
  // Exact text masks only. Do not parse or execute a site's expression.
  const p=e.pattern.replace(/^(\^)(.*)\$$/,'$2').replaceAll('\\d','[0-9]').replaceAll('\\/','/');
  return p===(format==='mm/yyyy'?'[0-9]{2}/[0-9]{4}':'[0-9]{4}-[0-9]{2}');
}

function variant(base,out){
  assert.notEqual(path.resolve(base),path.resolve(out));
  assert.notEqual(path.resolve(out),path.join(root,'extension'));
  for(const file of ['academic.js','education.js','engine.js']){
    let src=fs.readFileSync(path.join(base,file),'utf8');
    assert.equal(crypto.createHash('sha256').update(src).digest('hex'),lock.sources[file]);
    if(file==='education.js'){
      const fn='function resolve(values,desired,type){';
      src=edit(src,fn,campusKey.toString()+'\n'+fn);
      const anchor="  if(direct===-1&&broad)return Math.max(-1,unique(broad));";
      src=edit(src,anchor,String.raw`  if(type==='school'){
    const campus=campusKey(desired);
    if(campus){
      let match=-1;
      for(let i=0;i<values.length;i++){
        if(campusKey(values[i])!==campus)continue;
        if(match!==-1)return -1;
        match=i;
      }
      // A second spelling of the exact row makes its ID ambiguous.
      if(direct===-2||direct>=0&&direct!==match)return -1;
      return match;
    }
  }
`+anchor);
      src=edit(src,'norm(selected(e))===norm(f.chosen)&&resolve([f.chosen],f.value,kind(f))===0',
        'norm(selected(e))===norm(f.chosen)&&resolve([f.chosen],f.value,kind(f))===0&&\n    resolve([selected(e)],f.value,kind(f))===0');
    }else if(file==='engine.js'){
      const guard="    if(q.academicContext&&q.key==='gpa'){";
      src=edit(src,guard,"    if(q.academicContext&&q.academic?.key==='endDate')q.academicContext+=JSON.stringify([attr(e,'pattern'),attr(e,'maxlength'),attr(e,'minlength')]);\n"+guard);
    }else{
      const fn='function dateHint(f) {';
      src=edit(src,fn,literalMonthPattern.toString()+'\n'+fn);
      src=edit(src,"e?.hasAttribute?.('list')||e?.pattern||",
        "e?.hasAttribute?.('list')||e?.pattern&&!literalMonthPattern(f,format)||");
    }
    fs.writeFileSync(path.join(out,file),src,{flag:'wx'});
  }
}
module.exports=variant;
if(require.main===module)variant(process.argv[2],process.argv[3]);
