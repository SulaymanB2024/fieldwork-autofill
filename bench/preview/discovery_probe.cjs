'use strict';
// Evaluates the existing scan with a deterministic synthetic read-only DOM.
// Query counts can explain the algorithm. This does not measure wall time.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=name=>fs.readFileSync((process.argv[2]||__dirname+'/../../extension')+'/'+name+'.js','utf8');
const modules=['policy','academic','student','learning','intelligence','workday','geo','education'].map(source);
const [base,candidate]=require('./probe_source.cjs')(source('engine'),'inventory','engine');
function fixture(code,n){
  const counters={};const fields=[];const read=()=>({...counters});
  const reset=()=>{counters.heads=counters.password=0};
  const doc={body:{},activeElement:null,addEventListener(){},querySelectorAll(q){
    if(q==='*'||q.startsWith('input:not([type=hidden]'))return fields;
    return [];
  }};
  const parent=(parentElement,index)=>({
    parentElement,index,className:'',id:'',getAttribute:()=>null,headings:[],
    querySelectorAll(s){
      if(!s.startsWith(':scope > :is(legend,h2,h3,'))throw Error(s);
      counters.heads++;return this.headings;
    },
    querySelector(s){
      assert.equal(s,'input[type=password]');counters.password++;return this.locked?{}:null;
    }
  });
  const heading=(innerText,index)=>({innerText,index,compareDocumentPosition(other){return this.index<other.index?4:2}});
  const form=parent(doc.body,0),group=parent(form,1);
  group.headings=[heading('Personal information',-1),heading('Emergency contact',n/2-.5)];
  for(let i=0;i<n;i++){
    fields.push({tagName:'INPUT',type:'text',id:'q'+i,name:'q'+i,form,parentElement:parent(group,i),
      isConnected:true,getAttribute:k=>k==='aria-label'?'First name':null,
      closest:()=>null,matches:()=>false,value:'',getRootNode:()=>doc,required:true,
      getBoundingClientRect:()=>({width:100,height:20,right:150,bottom:80})});
  }
  const ctx=vm.createContext({document:doc,location:new URL('https://example.invalid/form'),URL,
    performance:{now:()=>0},scrollY:0,Node:{DOCUMENT_POSITION_FOLLOWING:4},
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'})});
  for(const src of [...modules,code])vm.runInContext(src,ctx);
  return {form,group,fields,heading,async scan(){
    reset();
    const data=await ctx.fieldwork.run({firstName:'Synthetic'},{mode:'scan'});
    const result=JSON.parse(JSON.stringify(data));
    assert.equal(result.fields.length,n);
    return {counts:read(),result};
  }};
}
(async()=>{
  for(const n of [8,48]){
    const original=fixture(base,n),proposed=fixture(candidate,n);
    async function compare(){
      const a=await original.scan(),b=await proposed.scan();
      assert.deepEqual(a.result,b.result);return {original:a.counts,proposed:b.counts,fields:b.result.fields};
    }
    const first=await compare();
    assert.deepEqual(first.fields.map(f=>f.status),Array.from({length:n},(_,i)=>i<n/2?'ready':'review'));
    assert.deepEqual(first.original,{heads:2*n,password:n});
    // The installed academic guard also examines the form above the nearest
    // heading for an overriding owner. That last ancestor is shared once.
    const ancestors=process.argv.includes('--installed')?2:1;
    assert.deepEqual(first.proposed,{heads:n+ancestors,password:1});
    console.log('n='+n,'baseline',first.original,'proposal',first.proposed);
    for(const env of [original,proposed])env.group.headings=[env.heading('Emergency contact',-1),env.heading('Personal information',n/2-.5)];
    assert.deepEqual((await compare()).fields.map(f=>f.status),Array.from({length:n},(_,i)=>i>=n/2?'ready':'review'));
    for(const env of [original,proposed])env.form.locked=true;
    assert.ok((await compare()).fields.every(f=>f.status==='review'&&f.reason==='Outside application scope'));
    for(const env of [original,proposed]){
      env.form.locked=false;env.group.headings=[];env.fields[0].value='Applicant-provided';env.fields[n-1].value='No';
    }
    assert.deepEqual((await compare()).fields.map(f=>f.status),Array.from({length:n},(_,i)=>!i||i===n-1?'preserved':'ready'));
    console.log('PASS original/revised receipts equal across four inventories, including changed ownership, protected form and manual data');
  }
})().catch(e=>{console.error(e);process.exitCode=1});
