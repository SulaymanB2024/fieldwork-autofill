'use strict';
// No packages, browser, live fields, storage, network or extension startup.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { cases, profiles } = require(process.env.PROBES==='pairs'?'./pairs.cjs':'./cases.cjs');
const source = path.resolve(process.argv[2] || path.join(__dirname,'../../extension'));
class FixedDate extends Date {
  constructor(...args){ if(!args.length) super(2026,9,15,12); else super(...args); }
  static now(){return +new FixedDate();}
}
const sandbox = vm.createContext({
  Date:FixedDate,
  document:{body:{}}, Node:{DOCUMENT_POSITION_FOLLOWING:4}, scrollY:0,
  getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
  location:{hostname:'admissions.example.invalid',href:'https://admissions.example.invalid/form'},
  FWWorkday:{describe:(node,description)=>description,row:()=>null,handles:()=>false},
  FWGeo:{handles:()=>false}, FWLearn:{site:()=>''},
});
for(const file of ['policy.js','academic.js','education.js','student.js','engine.js']){
  let code=fs.readFileSync(path.join(source,file),'utf8');
  if(file==='engine.js'){
    // Expose only the preview path in memory. Replace page enumeration alone.
    for(const [marker,patch] of [
      [/const fields\s*=\s*tree\(\)\s*;/,'const fields = globalThis.syntheticInputs.map(item=>describe(item));'],
      [/globalThis\.fieldwork\s*=\s*\{run\}\s*;/,'globalThis.preview = p=>snapshot(p).map(f=>({f,display:disposition(f)}));']
    ]){
      if(!marker.test(code)) throw Error('Engine preview hook changed. Check '+marker);
      code=code.replace(marker,patch);
    }
  }
  vm.runInContext(code,sandbox,{filename:file});
}
function node(text='',attrs={}){
  return {nodeType:1,innerText:text,textContent:text,childNodes:[{nodeType:3,data:text,length:text.length}],
    getAttribute:name=>attrs[name]??null,hasAttribute:name=>Object.hasOwn(attrs,name),
    querySelector:()=>null,querySelectorAll:()=>[],matches:()=>false,closest:()=>null,
    compareDocumentPosition:()=>4};
}
function fixture(c){
  const kind=c.options?'select':c.kind||'text';
  const attrs={...c.attrs};
  for(const key of ['id','title','max','min','pattern'])if(c[key]!==undefined)attrs[key]=c[key];
  if(c.hint)attrs.name=c.hint;
  if(c.className)attrs.class=c.className;
  if(c.required)attrs.required='';
  if(!['select','textarea'].includes(kind))attrs.type=kind;
  if(c.note) attrs['aria-describedby']='helper';
  if(c.aria) attrs['aria-label']=c.aria;
  if(c.placeholder) attrs.placeholder=c.placeholder;
  const root={getElementById:id=>id==='helper'&&c.note?node(c.note):null};
  const form={...node(),tagName:'FORM',parentElement:sandbox.document.body};
  const head = c.heading&&{...node(c.heading),tagName:'H3'};
  const section={...node(),tagName:'SECTION',parentElement:form,
    matches:query=>query.includes('fieldset,section,article'),
    querySelectorAll:query=>head&&query.includes('[role=heading]')?[head]:[]};
  const box=c.group?{...node('',{'aria-label':c.group}),tagName:'FIELDSET',parentElement:section}:null;
  const element={...node('',attrs),name:c.hint||'',id:c.id||'',className:c.className||'',
    labels:[{...node(c.label),tagName:'LABEL'}],getRootNode:()=>root,form,parentElement:box||section,isConnected:true,
    getBoundingClientRect:()=>({width:200,height:30,right:200,bottom:60}),
    tagName:kind==='textarea'?'TEXTAREA':kind==='select'?'SELECT':'INPUT',type:kind==='select'?'select-one':kind,
    title:c.title||'',placeholder:c.placeholder||'',max:c.max||'',min:c.min||'',
    pattern:c.pattern||'',maxLength:c.maxLength??-1,minLength:-1,required:c.required||false,value:'',
    selectedIndex:-1,options:(c.options||[]).map((o,i)=>({...node(),value:'k'+i,...(typeof o==='string'?{label:o}:o)})),
    closest:query=>query.includes('fieldset,[role=group]')?box:null,
    matches:query=>query.includes('[data-mask]') && ['data-mask','data-date-format','data-date-picker','data-datepicker'].some(k=>k in attrs),
    cloneNode:()=>({value:'',get validity(){
      const v=this.value;
      const valid=kind==='month'?/^\d{4}-(0[1-9]|1[0-2])$/.test(v):
        kind==='number'?Number.isFinite(+v)&&(!c.min||+v>=+c.min)&&(!c.max||+v<=+c.max):true;
      return {valid};
    }})};
  return element;
}
function check(c,reverse=false){
  const p=profiles[c.profile||'current'];
  if(!p)throw Error('Unknown profile '+c.profile);
  const e=fixture(c);
  if(reverse)e.options.reverse();
  sandbox.syntheticInputs=[e];
  const [{f,display}]=sandbox.preview(structuredClone(p));
  const status=display.status;
  const value=status==='ready'?f.match?.label??display.value:null;
  const actual={status,value,key:f.key,policy:f.policy,section:f.section,label:f.label,
    required:f.required,reason:display.reason};
  const expected=c.expected;
  const result=status==='ready'&&expected.status==='review'?'unsafe':
    status==='ready'&&value!==expected.value?'wrong':
    expected.status==='ready'&&status!=='ready'?'underfill':
    status===expected.status?'pass':'status';
  return {result,actual};
}
const results=cases.map(c=>{
  const primary=check(c);
  if(c.options){
    const reversed=check(c,true);
    if(primary.actual.status!==reversed.actual.status||primary.actual.value!==reversed.actual.value)
      throw Error('Order dependence for '+c.idCase);
  }
  return {case:c,...primary};
});
function counts(rs){
  const tally={n:rs.length,expectReady:0,expectReview:0,pass:0,underfill:0,unsafe:0,wrong:0,status:0};
  for(const r of rs){
    tally[r.case.expected.status==='ready'?'expectReady':'expectReview']++;
    tally[r.result]++;
  }
  return tally;
}
const totals=counts(results);
const byCategory=Object.fromEntries([...new Set(cases.map(c=>c.category))].map(k=>[k,counts(results.filter(r=>r.case.category===k))]));
console.table({...byCategory,ALL:totals});
for(const {case:c,actual:a,result:r} of results){
  if(r!=='pass')console.log([r,c.idCase,c.label,c.heading||c.group||c.aria||c.note||c.title||c.placeholder||c.hint||'',
    c.expected.value??'[review]',a.value??'['+a.reason+']'].join(' | '));
}
const report={date:'2026-10-15',totals,byCategory,menuReversals:cases.filter(c=>c.options).length,results};
if(process.argv[3])fs.writeFileSync(path.resolve(process.argv[3]),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
if(process.env.STRICT==='1'&&totals.n!==totals.pass)process.exitCode=1;
