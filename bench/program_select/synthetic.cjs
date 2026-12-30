'use strict';
// Tiny deterministic DOM model for native Fieldwork questions. It has no
// renderer, network interface or browser process. The select options, inputs,
// labels, ownership and trusted-edit flags are separate objects.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const src=path.resolve(process.env.BASE_EXT||path.join(__dirname,'../../extension'));
const patched=Object.fromEntries(['worker.js','engine.js','panel.js','panel.css'].map(f=>
  [f,fs.readFileSync(path.join(process.argv[2],f),'utf8')]));
for(const [name,text] of Object.entries(patched))if(name.endsWith('.js'))new vm.Script(text,{filename:name});
const reference=name=>fs.readFileSync(path.join(src,name+'.js'),'utf8');
const base=Object.fromEntries(['policy','academic','student','learning','intelligence','workday','geo','education','engine'].map(k=>[k,reference(k)]));
const scripts=Object.entries(base).map(([name,text])=>[name,new vm.Script(text,{filename:name+'.js'})]);
const patchedScript=new vm.Script(patched['engine.js'],{filename:'patched-engine.js'});
const testProfile=()=>({
  firstName:'Ari',student:true,degreeLevel:"Bachelor's",expectedGraduation:'2029-05',
  education:[
    {school:'Brookvale University',major:'Physics',degree:'Bachelor of Science',startDate:'2025-08',endDate:'2029-05',gpa:'3.80',gpaScale:'4.0'},
    {school:'Alder College',major:'Statistics',degree:'Associate of Science',startDate:'2023-09',endDate:'2025-06',gpa:'3.45',gpaScale:'4.0'}
  ]
});
const captions={school:'School',major:'Field of study',degree:'Degree',gpa:'GPA out of 4.0',endDate:'Expected graduation date',firstName:'First name'};
const defaultOptions=['Select…','Bachelor of Science','Associate of Science','Bachelor of Arts'];
function fixture({keys=['school','major','degree','gpa'],labels={},select=true,contact=false,wrapped=false,original=false}={}){
  let clock=0;
  const now=Date.UTC(2026,9,8,12);
  class FakeDate extends Date{constructor(...xs){super(...(xs.length?xs:[now+clock]))}static now(){return now+clock}}
  class Signal{
    constructor(){this.listeners={}}
    addEventListener(k,fn){(this.listeners[k]??=new Set()).add(fn)}
    removeEventListener(k,fn){this.listeners[k]?.delete(fn)}
    dispatchEvent(event){
      if(!event.target)event.target=this;
      for(const fn of this.listeners[event.type]||[])fn(event);
      if(event.bubbles&&this.parentElement)this.parentElement.dispatchEvent(event);
      return !event.defaultPrevented;
    }
  }
  class FakeEvent{constructor(type,opts={}){Object.assign(this,{type,isTrusted:false,...opts})}
    preventDefault(){this.defaultPrevented=true}stopImmediatePropagation(){}}
  const events=[];
  function match(e,s){
    if(s==='*')return true;
    if(s.startsWith('input:not([type=hidden],')&&s.includes('[role=radiogroup]'))
      return e.tag==='input'&&!['hidden','password','range','color','search','submit','reset','image','button'].includes(e.type)||['select','textarea'].includes(e.tag);
    if(s.startsWith(':is('))s=s.slice(4,-1);
    return s.split(',').some(part=>{
      part=part.trim();
      if(!part)return false;
      if(part===':disabled')return e.disabled;
      if(part.startsWith('.'))return e.className.split(/\s+/).includes(part.slice(1));
      const tag=/^[a-z]+/.exec(part)?.[0];
      if(tag&&tag!==e.tag)return false;
      if(tag===part)return true;
      const attr=/^(?:[a-z]+)?\[([\w-]+)(?:([*^$]?=)"?([^"\] ]+)"?(?: i)?)?\]$/.exec(part);
      if(!attr)return false;
      const seen=e.getAttribute(attr[1]);if(seen===null)return false;
      if(!attr[2])return true;
      const val=attr[3];
      return {'=':seen===val,'*=':seen.includes(val),'^=':seen.startsWith(val),'$=':seen.endsWith(val)}[attr[2]];
    });
  }
  class Element extends Signal{
    constructor(tag,attributes={},txt=''){
      super();this.nodeType=1;this.tag=tag;this.tagName=tag.toUpperCase();this.attrs={...attributes};
      this.childNodes=[];this.parentElement=null;this.hiddenLayout=false;
      if(txt)this.addText(txt);
    }
    addText(data){this.childNodes.push({nodeType:3,data,length:data.length,parentElement:this})}
    append(...nodes){for(const n of nodes){if(n.parentElement)n.remove();n.parentElement=this;this.childNodes.push(n)}}
    remove(){if(this.parentElement){const a=this.parentElement.childNodes;a.splice(a.indexOf(this),1);this.parentElement=null}}
    replaceWith(n){const p=this.parentElement,i=p.childNodes.indexOf(this);this.remove();p.childNodes.splice(i,0,n);n.parentElement=p}
    get children(){return this.childNodes.filter(n=>n.nodeType===1)}
    get firstElementChild(){return this.children[0]||null}
    get previousElementSibling(){const kids=this.parentElement?.children||[];return kids[kids.indexOf(this)-1]||null}
    get parentNode(){return this.parentElement}
    get textContent(){return this.childNodes.map(n=>n.data??n.textContent).join('')}
    get innerText(){return this.textContent}
    get name(){return this.attrs.name||''}
    get id(){return this.attrs.id||''}
    get className(){return this.attrs.class||''}
    get disabled(){return this.hasAttribute('disabled')}
    get readOnly(){return this.hasAttribute('readonly')}
    get multiple(){return this.hasAttribute('multiple')}
    get required(){return this.hasAttribute('required')}
    get type(){return this.attrs.type||({input:'text',select:'select-one',button:'submit'})[this.tag]||''}
    get form(){return this.formOverride||this.closest('form')}
    get labels(){return doc.querySelectorAll('label').filter(n=>n.control===this)}
    get control(){return this.attrs.for?doc.getElementById(this.attrs.for):this.querySelector('input,select')}
    get label(){return this.attrs.label||this.textContent}
    get action(){return this.attrs.action||location.href}
    get value(){return this.attrs.value??this.label}
    get index(){return this.parentElement?.children.indexOf(this)}
    get selected(){return this.parentElement?.selectedIndex===this.index}
    get isConnected(){return this.getRootNode()===doc}
    getAttribute(k){return this.attrs[k]??null}
    setAttribute(k,v){this.attrs[k]=String(v)}
    getAttributeNames(){return Object.keys(this.attrs)}
    hasAttribute(k){return Object.hasOwn(this.attrs,k)}
    getRootNode(){return this.parentElement?.getRootNode()||this}
    getBoundingClientRect(){return {height:20,width:this.hiddenLayout?0:90,right:100,bottom:50}}
    matches(s){return match(this,s)}
    closest(s){return this.matches(s)?this:this.parentElement?.closest(s)||null}
    contains(n){for(let p=n;p;p=p.parentElement)if(p===this)return true;return false}
    descend(){return this.children.flatMap(child=>[child,...child.descend()])}
    querySelectorAll(s){
      if(s.startsWith(':scope > '))return this.children.filter(child=>match(child,s.slice(9)));
      return this.descend().filter(child=>match(child,s));
    }
    querySelector(s){return this.querySelectorAll(s)[0]||null}
    compareDocumentPosition(other){const nodes=doc.descend();return nodes.indexOf(this)<nodes.indexOf(other)?4:2}
    focus(){doc.activeElement=this;this.onFocus?.()}
    blur(){doc.activeElement=doc.body;this.onBlur?.()}
    emitTrusted(){this.dispatchEvent(new FakeEvent('input',{bubbles:true,isTrusted:true}))}
  }
  class Input extends Element{
    constructor(attrs){super('input',attrs);this.v=''}
    get value(){return this.v}
    set value(v){this.v=String(v)}
    get maxLength(){return Number(this.attrs.maxlength??-1)}
    get minLength(){return Number(this.attrs.minlength??-1)}
    get validity(){return {valid:(!this.required||!!this.value)&&!this.invalid}}
    cloneNode(){return new Input(this.attrs)}
  }
  class Select extends Element{
    constructor(attrs){super('select',attrs);this.sel=0}
    get options(){return this.children}
    get selectedIndex(){return this.sel}
    set selectedIndex(v){this.sel=v}
    get value(){return this.options[this.sel]?.value??''}
    get selectedOptions(){return [this.options[this.sel]].filter(Boolean)}
    get validity(){return {valid:(!this.required||!!this.value)&&!this.invalid}}
  }
  const doc=new Element('document');
  doc.body=new Element('body');doc.append(doc.body);doc.documentElement=doc.body;doc.hidden=false;doc.activeElement=doc.body;
  doc.getElementById=k=>doc.descend().find(n=>n.id===k);
  Object.defineProperty(doc,'forms',{get:()=>doc.querySelectorAll('form')});
  const form=new Element('form'),box=new Element('fieldset'),legend=new Element('legend',{},'Education');
  doc.body.append(form);form.append(box);box.append(legend);
  const controls={},labelNodes={};
  function addControl(key,parent=box,caption=labels[key]??captions[key],wrap=wrapped){
    const attrs={id:key,name:key,required:''};
    const e=key==='degree'&&select?new Select(attrs):new Input(attrs);
    const label=new Element('label',wrap?{}:{for:key},caption);
    if(wrap){label.append(e);parent.append(label)}else parent.append(label,e);
    if(e.tag==='select')e.append(...defaultOptions.map((text,i)=>new Element('option',{value:i?'choice'+i:''},text)));
    labelNodes[key]=label;controls[key]=e;
    return e;
  }
  for(const key of keys)addControl(key);
  if(contact)addControl('firstName',form,'First name',true);
  doc.addEventListener('input',event=>events.push([event.target.id,event.target.value]));
  const location=new URL('https://example.test/apply');
  const win=new Signal();win.top=win;
  const context=vm.createContext({document:doc,window:win,location,URL,console,crypto:globalThis.crypto,TextEncoder,
    Event:FakeEvent,HTMLSelectElement:Select,HTMLInputElement:Input,HTMLTextAreaElement:Input,Date:FakeDate,
    Node:{DOCUMENT_POSITION_FOLLOWING:4,DOCUMENT_POSITION_DISCONNECTED:1},scrollY:0,
    getComputedStyle:()=>({opacity:'1',visibility:'visible',display:'block'}),
    performance:{now:()=>clock},setTimeout:(fn,ms)=>{clock+=ms;queueMicrotask(fn);return 1},
    clearTimeout(){},MutationObserver:class{observe(){}disconnect(){}}
  });
  for(const [name,script] of scripts)(name==='engine'&&!original?patchedScript:script).runInContext(context);
  const profile=testProfile();
  const run=(mode='scan',options={},p=profile)=>context.fieldwork.run(p,{mode,...options});
  const apply=(scan,index=1,p=profile)=>run('program',{programIndex:index,programSerial:scan?.program?.serial},p);
  return {doc,box,legend,form,controls,labelNodes,context,run,apply,profile,events,addControl,Element,Select,Input,FakeEvent,advance:n=>{clock+=n}};
}
module.exports={fixture,testProfile,patched};
