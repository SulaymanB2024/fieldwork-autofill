'use strict';
const vm = require('node:vm');
const {sources} = require('./variants.cjs');
const assert = require('node:assert/strict');

class Clock {
  now = 0;
  seq = 0;
  tasks = new Map();
  set = (fn, ms) => {
    const id = ++this.seq;
    this.tasks.set(id,{id,t:this.now+Math.ceil(ms),fn});
    return id;
  };
  clear = id => {this.tasks.delete(id)};
  async run(job) {
    let done = false, value, failure;
    job.then(x=>{done=true;value=x},e=>{failure=e;done=true});
    for(let steps=0;steps<500;steps++){
      await new Promise(resolve=>setImmediate(resolve));
      if(done){if(failure)throw failure;return value}
      const next = [...this.tasks.values()].sort((a,b)=>a.t-b.t||a.id-b.id)[0];
      assert(next, 'unresolved wait');
      this.tasks.delete(next.id);
      this.now=next.t;
      next.fn();
    }
    throw Error('runaway timer');
  }
}

const scripts = new Map();
function code(root,arm){
  const key=root+'|'+arm;
  if(!scripts.has(key)){
    const {engine,policy,geo,education}=sources(root,arm);
    scripts.set(key,[policy,engine,education,geo].map(source=>new vm.Script(source)));
  }
  return scripts.get(key);
}

async function execute(root,arm,plan) {
  const clock = new Clock(), observers = new Set();
  const log = {focuses:0,keys:[],writes:[],clicks:[],mouse:[],geometry:0,styles:0,labels:0};
  const document = {activeElement:null};
  const tree = {activeElement:null,getElementById:id=>id==='portal'?box:null};
  class Observer {
    subscriptions=[]; pending=[];
    constructor(cb){this.cb=cb}
    observe(target,o){this.subscriptions.push({target,o});observers.add(this)}
    disconnect(){this.subscriptions=[];this.pending=[];observers.delete(this)}
    add(record){
      if(!this.subscriptions.some(({target:t,o})=>{
        let r=record.target;
        while(o.subtree&&r&&r!==t)r=r.parentNode;
        return r===t&&o[record.type]&&(!record.attributeName||!o.attributeFilter||o.attributeFilter.includes(record.attributeName));
      }))return;
      if(!this.pending.length)queueMicrotask(()=>{
        if(this.pending.length){const batch=this.pending;this.pending=[];this.cb(batch)}
      });
      this.pending.push(record);
    }
  }
  function fire(target,type,attributeName){
    for(const observer of observers)observer.add({target,type,attributeName});
  }
  class Evt {constructor(type,o){this.type=type;Object.assign(this,o)}}
  class Node {
    attrs={}; listeners=new Map(); isConnected=true; children=[]; content='';
    constructor(parentNode=null){this.parentNode=parentNode;this.parentElement=parentNode}
    get innerText(){if(this.isRow)log.labels++;return this.content}
    set innerText(value){this.content=value;fire(this,'characterData')}
    getAttribute(k){return this.attrs[k]??null}
    attr(k,v){this.attrs[k]=v;fire(this,'attributes',k)}
    getRootNode(){return tree}
    getClientRects(){if(this.isRow)log.geometry++;return this.hidden?[]:[{}]}
    getBoundingClientRect(){return {width:50,height:20,right:50,bottom:50}}
    closest(selector){
      if(selector==='.application-field'&&site==='lever')return ctrl;
      if(selector==='.select__control'&&(!city||site==='greenhouse'))return ctrl;
      return selector.includes('disabled')&&this.disabled?this:null;
    }
    querySelector(sel){
      if(sel==='.dropdown-results')return box;
      if(sel==='[role=option]')return this.children[0]||null;
      if(sel==='[role=status]')return this.status||null;
      if(sel==='.select__single-value')return this.selected||null;
      return null;
    }
    querySelectorAll(sel){return sel==='[role=option]'?this.children:[]}
    addEventListener(type,fn){this.listeners.set(type,fn)}
    removeEventListener(type,fn){if(this.listeners.get(type)===fn)this.listeners.delete(type)}
    dispatchEvent(event){
      this.listeners.get(event.type)?.(event);
      if(event.key)log.keys.push([clock.now,event.type,event.key]);
      if(!this.isRow)return;
      log.mouse.push([clock.now,this.key,event.type]);
      if(event.type==='mousedown')plan.onMouse?.(ctx,this);
      if(event.type==='click'){
        log.clicks.push([clock.now,this.key]);
        input.attr('aria-expanded','false');
        if(city&&site!=='greenhouse')input.value=this.content;
        else {input.value='';ctrl.selected=new Node(ctrl);ctrl.selected.innerText=this.content}
      }
    }
  }
  class Input extends Node {
    get value(){return this._value||''}
    set value(v){this._value=v}
    matches(sel){
      if(city)return ['input:not([disabled],[readonly])',{
        ashby:'.ashby-application-form-input-autocomplete',
        lever:'#location-input.location-input',
        greenhouse:'input[role=combobox]#candidate-location, .select__input[role=combobox]'
      }[site]].includes(sel);
      return sel==='input.select__input[role=combobox]';
    }
    focus(){log.focuses++;tree.activeElement=this;this.attr('aria-expanded','true');plan.open?.(ctx)}
    blur(){tree.activeElement=null;this.dispatchEvent(new Evt('blur'))}
  }
  const city=plan.kind==='city',site=plan.site||'ashby',parent=new Node(),ctrl=new Node(),input=new Input(ctrl);
  input.id=plan.kind+'--1';
  input.attr('aria-controls','portal');input.attr('aria-expanded','false');
  const newBox=()=>{const b=new Node(parent);b.attr('role','listbox');return b};
  let box = newBox();
  const value=plan.target??(city?'Exampleton':plan.kind==='degree'?'Bachelor of Science':plan.kind==='school'?'Example College':'Language Studies');
  const choice=city?'Exampleton, NY, United States':value;
  function rows(data){
    for(const r of box.children)r.isConnected=false;
    box.status=null;
    box.children=data.map(([key,title=choice,extra={}])=>{
      const row=new Node(box);Object.assign(row,{isRow:true,key,content:title},extra);return row;
    });
    box.content=data.map(x=>x[1]||choice).join(' ');
    fire(box,'childList');
  }
  function remount(data){
    box.isConnected=false;
    for(const r of box.children)r.isConnected=false;
    box=newBox();rows(data);fire(parent,'childList');
  }
  function status(text){
    rows([]);box.status=new Node(box);box.status.innerText=text;box.content=text;
    fire(box,'childList');
  }
  const env=vm.createContext({document,performance:{now:()=>clock.now},setTimeout:clock.set,clearTimeout:clock.clear,
    queueMicrotask,window:{},location:{href:'https://offline.invalid/'},scrollY:0,
    MutationObserver:Observer,HTMLInputElement:Input,MouseEvent:Evt,InputEvent:Evt,KeyboardEvent:Evt,
    getComputedStyle:o=>{if(o.isRow)log.styles++;return {visibility:'visible',display:'block',opacity:'1'}}});
  for(const s of code(root,arm))s.runInContext(env);
  const token={url:env.location.href,sameQuestion:()=>true,menu:(e,getBox)=>env.fieldwork.menuWatch(token,e,getBox)};
  const ctx={after:(ms,fn)=>clock.set(fn,ms),rows,remount,status,choice,input,token,get box(){return box},
    busy:v=>box.attr('aria-busy',String(v)),cancel(){token.cancelled=true;token.wake?.()}};
  input.addEventListener('input',event=>{
    log.writes.push([clock.now,event.data]);
    if(event.data)plan.query?.(ctx);
  });
  const f={e:input,value,key:plan.kind==='discipline'?'major':plan.kind};
  if(city)f.geo={city:'Exampleton',state:plan.state??'New York',country:'US'};
  const picker=city?env.FWGeo:env.FWEdu;
  log.picked=await clock.run(picker.pick(f,token,()=>input.isConnected));
  log.verified=!!picker.verified(f);
  log.ms=clock.now;
  log.final=input.value;
  assert.equal(observers.size,0,'observer leak');
  return log;
}
module.exports={execute};
