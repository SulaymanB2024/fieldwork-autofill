'use strict';
// Synthetic DOM only. Never inject into a browser or read saved answers.
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const directory=path.resolve(__dirname,'../../extension');
const modules=['policy','academic','student','learning','intelligence','geo','education','workday','engine'];
function load(root=directory) {
  return modules.map(name=>{
    const local=path.join(root,name+'.js');
    return new vm.Script(fs.readFileSync(local,'utf8'),{filename:name+'.js'});
  });
}
function bus(){
  const listeners=new Map();
  return {
    addEventListener(k,fn){if(!listeners.has(k)) listeners.set(k,new Set());listeners.get(k).add(fn)},
    removeEventListener(k,fn){listeners.get(k)?.delete(fn)},
    raise(type,target,trusted=false){for(const fn of listeners.get(type)||[])fn({type,target,isTrusted:trusted})},
  };
}
function realm(scripts, name='page'){
  const nodes=[],writes=[],events=[],timers=[];
  const win=bus();
  const location={href:'https://fixture.invalid/'+name,hostname:'fixture.invalid'};
  const doc={...bus(),body:{},documentElement:{},hidden:false,activeElement:null,
    getElementById(id){return nodes.find(e=>e.id===id&&e.isConnected)},
    querySelectorAll(s){
      const live=nodes.filter(n=>n.isConnected);
      if(s==='*'||s.startsWith('input:not([type=hidden]'))return live;
      if(s.startsWith('input[type=radio]'))return live.filter(n=>n.type==='radio'&&(!s.includes(':checked')||n.checked)&&(!s.includes('[name=')||s.includes('"'+n.name+'"')));
      return [];
    }
  };
  const makeForm=()=>({tagName:'FORM',parentElement:doc.body,isConnected:true,attrs:{},getAttribute(k){return this.attrs[k]||null},
    querySelector(){return null},querySelectorAll(){return []},matches(s){return s.startsWith('form,')}});
  const form=makeForm();
  let tick=1000;
  class Input {
    constructor(label,type='text',key='item'+nodes.length){
      Object.assign(this,{tagName:'INPUT',type,form,name:key,id:'q'+nodes.length,label,labels:[],attrs:{},
        isConnected:true,disabled:false,readOnly:false,required:true,maxLength:-1,minLength:-1,
        title:'',placeholder:'',pattern:'',validity:{valid:true},raw:'',on:false,parentNode:form,parentElement:form});
      nodes.push(this);
    }
    get value(){return this.raw}
    set value(x){writes.push([this.id,'value',x]);this.raw=x}
    set checked(x){
      writes.push([this.id,'checked',x]);
      if(x&&this.type==='radio'&&this.name)for(const n of nodes)if(n.type==='radio'&&n.name===this.name&&n.form===this.form&&n.isConnected)n.on=false;
      this.on=x;
    }
    get checked(){return this.on}
    getAttribute(k){return k==='aria-label'?this.label:this.attrs[k]??null}
    getRootNode(){return doc}
    getBoundingClientRect(){return {width:this.hidden?0:70,height:30,right:200,bottom:100}}
    closest(s){return s.startsWith('fieldset,[role=group],[role=radiogroup]')?this.box||null:null}
    matches(s){return s.startsWith(':disabled')&&this.disabled}
    focus(){doc.activeElement=this;this.onFocus?.()}
    blur(){doc.activeElement=null;this.onBlur?.()}
    dispatchEvent(e){events.push([this.id,e.type]);doc.raise(e.type,this);this.onEvent?.(e.type);return true}
    click(){this.checked=true;for(const type of ['input','change'])doc.raise(type,this,true);this.onClick?.()}
    person(value){this.raw=value;doc.raise('input',this,true)}
  }
  class Select extends Input {
    constructor(label,options,idx=0){
      super(label,'select-one');
      this.tagName='SELECT';this.options=[];this.index=idx;
      for(const item of options)this.options.push(this.option(...item));
    }
    option(label,value,disabled=false){
      const select=this;
      return {label,value,disabled,isConnected:true,get index(){return select.options.indexOf(this)},
        get selected(){return this.index===select.index},matches:s=>s.startsWith(':disabled')&&disabled,
        getAttribute:()=>null,closest:()=>null};
    }
    get selectedIndex(){return this.index}
    set selectedIndex(i){writes.push([this.id,'selectedIndex',i]);this.index=i}
    get value(){return this.options[this.index]?.value??''}
    get selectedOptions(){return this.index<0?[]:[this.options[this.index]]}
  }
  function radio(label,key='group'){
    const box={getAttribute:k=>k==='aria-label'?label:null,querySelector:()=>null};
    return ['Yes','No'].map(v=>{const e=new Input(v,'radio',key);e.raw=v.toLowerCase();e.box=box;return e});
  }
  const ctx=vm.createContext({
    document:doc,window:win,performance:{now:()=>tick},scrollY:0,location,URL,URLSearchParams,
    HTMLInputElement:Input,HTMLSelectElement:Select,CSS:{escape:x=>x},Event,
    MutationObserver:class{observe(){}disconnect(){}},
    getComputedStyle:()=>({visibility:'visible',opacity:'1',display:'block'}),
    setTimeout(done,ms){timers.push(ms);tick+=ms;queueMicrotask(()=>{doc.onTimer?.(ms);done()})},
  });
  for(const s of scripts)s.runInContext(ctx);
  const profile={city:'Testville',country:'Canada',student:'Yes'};
  const run=(mode,opts={})=>ctx.fieldwork.run(profile,{mode,...opts});
  const scan=()=>run('scan');
  const fill=async(preview=null)=>run('fill',{preview:(preview||await scan()).fields.map(f=>f.id)});
  const undo=()=>run('undo');
  return {nodes,writes,events,timers,doc,location,Input,Select,radio,ctx,profile,run,scan,fill,undo,makeForm};
}
module.exports={load,realm};
