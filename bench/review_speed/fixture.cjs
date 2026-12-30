'use strict';
// A small, deterministic mock of only the select, radio and toggle paths in
// the eligibility fixture. No browser, persistent storage or external I/O.
const {readFileSync}=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const source=file=>readFileSync(path.join(__dirname,'../../extension',file+'.js'),'utf8');
const text=label=>({innerText:label,nodeType:1,matches:()=>false,getAttribute:()=>null,
  get childNodes(){return [{nodeType:3,data:this.innerText,length:this.innerText.length}]}});
const labels=['Are you legally authorized to work in Canada?',
  'Do you need visa sponsorship now?', 'Will you require sponsorship in the future?',
  'Do you consent to a review of your application?'];
const scripts=['policy','learning'].map(f=>new vm.Script(source(f)));
const panel=source('panel');
const direct=new vm.Script(panel.slice(panel.indexOf('function directQuestion'),panel.indexOf('function decisionSet')));
let engine=source('engine');
function splice(anchor,replacement){
  assert.equal(engine.split(anchor).length,2,'Engine changed. Verify mock anchor '+anchor);
  engine=engine.replace(anchor,()=>replacement);
}
// Instrument in memory only, never emit a patched extension. Reuse run's
// cancellation / submit guards and the select's post-focus check.
splice("if(!['fill','apply','attach','decide','focus','undo'].includes(o.mode))",
       "if(!['lab','fill','apply','attach','decide','focus','undo'].includes(o.mode))");
splice('if(f.decision&&!quickChoice(f))return false;',
       'if(f.decision&&(!quickChoice(f)||f.labGuard&&!f.labGuard()))return false;');
splice('const first=snapshot(p,o.memory,o.localSuggestions);',
       'const first=snapshot(p,o.memory,o.localSuggestions); inventory(mode,first);');
splice('checkPreview(first);',"checkPreview(first); if(mode==='lab')return await perform(first,token,batch,o);");
splice('globalThis.fieldwork={run};',`globalThis.fieldwork={run,id,read,viewKey,signature,connected,quickChoice,
  describe,list,validate,info,write,remember,choose,validPeers,visible};`);
const instrumented=new vm.Script(engine);
function fixture(){
  const trace=[],timers=[],scans=[],handlers={};
  const model={trace,timers,scans};
  const doc={body:{},activeElement:null,hidden:false,addEventListener(){},
    getElementById(){return null},
    querySelectorAll(s){
      if(s.includes('[data-option="yes"]'))return rows.filter(q=>q.kind==='toggle').map(q=>q.nodes.find(b=>b.attrs['data-option']==='yes')).filter(Boolean);
      if(s.startsWith('input[type=radio]'))return rows.find(q=>q.kind==='radio')?.nodes||[];
      if(s.startsWith('input:not'))return rows.filter(q=>q.kind!=='toggle').flatMap(q=>q.kind==='select'?[q.select]:q.nodes);
      return [];
    }};
  const form={querySelector:()=>null,querySelectorAll:()=>[],getAttribute:()=>'',parentElement:doc.body,matches:()=>false};
  function group(i,kind){
    const prompt=text(labels[i]);
    const q={i,kind,prompt,nodes:[]};
    function node(tag,parentElement){
      return {tagName:tag,attrs:{},getAttribute(k){return this.attrs[k]||''},isConnected:true,
        validity:{valid:true},required:true,disabled:false,parentElement,getRootNode:()=>doc,form,
        matches(s){return this.disabled&&s.includes(':disabled')},
        closest(s){return kind==='radio'&&s.startsWith('fieldset,')?outer:null},
        getBoundingClientRect(){return {width:100,height:40,right:400,bottom:200}},
        compareDocumentPosition(b){return rows.indexOf(q)<rows.indexOf(b.q)?4:2},q,
        querySelector:()=>null,querySelectorAll:()=>[],
      };
    }
    const outer=node('DIV',form);
    outer.querySelector=s=>s.includes('legend')?prompt:null;
    const box=node('DIV',outer);
    box.querySelectorAll=s=>s.startsWith('button')?q.nodes:[];
    q.box=box;
    const record=b=>{trace.push([i,b.innerText]);model.after?.(i)};
    if(kind==='select'){
      const select=q.select=node('SELECT',box);
      Object.assign(select,{labels:[prompt],focus(){doc.activeElement=this; model.focus?.(q)},
        blur(){doc.activeElement=null},dispatchEvent(e){if(e.type==='input')record(q.nodes[this.selectedIndex])},
        selectedIndex:0,options:q.nodes});
      Object.defineProperty(select,'value',{get(){return q.nodes[this.selectedIndex]?.value??''}});
    }
    for(const name of kind==='select'?['Select','No','Yes']:['Yes','No']){
      const n=node(({select:'OPTION',toggle:'BUTTON',radio:'INPUT'})[kind],q.select||box);
      Object.assign(n,{innerText:name,label:name,labels:[text(name)],value:name==='Select'?'':name.toLowerCase()});
      if(kind==='toggle')Object.assign(n,{type:'button',attrs:{'aria-pressed':'false','data-option':n.value}});
      if(kind==='radio')Object.assign(n,{type:'radio',name:'choice'+i,checked:false});
      if(kind==='select'){
        Object.defineProperty(n,'selected',{get(){return q.select.selectedIndex===this.index}});
        Object.defineProperty(n,'index',{get(){return q.nodes.indexOf(this)}});
      }else n.click=function(){
        for(const b of q.nodes){
          if(kind==='radio')b.checked=b===this;
          else b.attrs['aria-pressed']=String(b===this);
        }
        record(this);
      };
      q.nodes.push(n);
    }
    return q;
  }
  const rows=['select','radio','toggle','toggle'].map((kind,i)=>group(i,kind));
  const checks={handles:()=>false};
  const ctx=vm.createContext({
    document:doc,window:{addEventListener(k,h){handlers[k]=h},removeEventListener(k){delete handlers[k]}},
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    Node:{DOCUMENT_POSITION_DISCONNECTED:1,DOCUMENT_POSITION_FOLLOWING:4},Event,
    HTMLSelectElement:class{set selectedIndex(i){this.selectedIndex=i}},
    CSS:{escape:s=>s},URL,scrollY:0,performance,location:{href:'https://sample.invalid/form',hostname:'sample.invalid'},
    FWWorkday:{...checks,describe:(e,p)=>p}, FWEdu:checks, FWGeo:checks,
    FWStudent:{answer:()=>null,inspect:()=>null},FWAcademic:{classify:()=>null,resolve:()=>null},
    inventory(mode,fields){scans.push(mode);model.onInventory?.(mode,fields)},
    perform(...args){return model.perform(...args)},
    setTimeout(done,ms){timers.push(ms);model.timer?.(ms);queueMicrotask(done)}
  });
  for(const script of [...scripts,direct,instrumented])script.runInContext(ctx);
  return Object.assign(model,{ctx,doc,rows,handlers,api:ctx.fieldwork,run:o=>ctx.fieldwork.run({},o)});
}
module.exports={fixture};
