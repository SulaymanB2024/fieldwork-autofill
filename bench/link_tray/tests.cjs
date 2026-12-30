'use strict';
// Offline synthetic adapter. No browser, disk profile, network, or measured time.
const {readFileSync,writeFileSync}=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const student=path.resolve(process.env.FIELDWORK_STUDENT||path.join(__dirname,'../..'));
const ext=process.argv[2]||path.join(__dirname,'extension');
const src=k=>readFileSync(path.join(ext,k+'.js'),'utf8');
const {words,wrappers}=require(path.join(student,'bench/phrase_memory/synthetic.cjs'));
const appScripts=['policy','academic','student','learning','intelligence','workday','geo','education','engine']
  .map(k=>new vm.Script(src(k),{filename:k+'.js'}));
const profile={website:'https://studio.example.invalid/home',portfolio:'https://studio.example.invalid/design/blue',
  linkedin:'https://network.example.invalid/in/lee',github:'https://code.example.invalid/lee',firstName:'Lee',phone:'555'};
const keys=['linkedin','github','website','portfolio'];
const pageURL='https://form.example.invalid/apply';
const copy=x=>structuredClone(x);
let checks=0;
function check(x,y,msg){assert.deepEqual(copy(x),copy(y),msg);checks++}
function page(){
  const inputs=[],changes=[],listeners={},win={addEventListener(k,fn){listeners[k]=fn},removeEventListener(k){delete listeners[k]}};
  const doc={body:{},hidden:false,addEventListener(k,fn){listeners[k]=fn},
    querySelectorAll:s=>s==='*'||s.startsWith('input:not([type=hidden]')?inputs:[],getElementById:()=>null};
  win.top=win;
  const state={doc,win,changes,inputs,listeners};
  const box={nodeType:1,isConnected:true,attrs:{},id:'',name:'',childNodes:[],
    querySelector:()=>null,querySelectorAll:()=>[],matches:()=>false,closest:()=>null,
    getRootNode:()=>doc,getAttribute(k){return this.attrs[k]??null},hasAttribute(k){return Object.hasOwn(this.attrs,k)},
    getBoundingClientRect(){return {width:this.invisible?0:60,height:21,right:60,bottom:20}}};
  const form={...box,tagName:'FORM',parentElement:doc.body,attrs:{},
    querySelectorAll:s=>s==='label'?inputs.flatMap(e=>e.labels):[]};
  class Input{
    get value(){return this.contents||''}
    set value(x){this.contents=x}
    focus(){doc.activeElement=this;this.onFocus?.()}
    blur(){doc.activeElement=null;this.onBlur?.()}
    dispatchEvent(e){if(e.type==='input')changes.push([this.id,this.value]);this.onEvent?.(e)}
  }
  function add(prompt='Showcase URL'){
    const label={...box,tagName:'LABEL',parentElement:form,attrs:{},
      get childNodes(){return [{nodeType:3,data:this.textContent,length:this.textContent.length}]},textContent:prompt};
    const e=Object.assign(new Input(),box,{id:'q'+(inputs.length+1),attrs:{autocomplete:'url',placeholder:'https://'},
      type:'url',tagName:'INPUT',parentNode:form,parentElement:form,form,labels:[label],required:true,minLength:-1,
      maxLength:-1,pattern:'',validity:{valid:true},closest:s=>s==='form'?form:null});
    label.control=e;
    inputs.push(e);return e;
  }
  const location=new URL(pageURL);
  const realm=vm.createContext({document:doc,window:win,HTMLInputElement:Input,URL,location,
    Event,scrollY:0,getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    performance:{now:()=>10},setTimeout:fn=>{state.onSettle?.();fn()}});
  for(const script of appScripts)script.runInContext(realm);
  const run=async(opts={},p=profile)=>{
    const result=await realm.fieldwork.run(copy(p),{mode:'scan',memory:[],...copy(opts)});
    return copy({frames:1,errors:[],blocked:[],cancelled:false,interrupted:false,blockedSubmission:false,
      ...result,fields:result.fields.map(f=>({...f,documentId:'doc',frameId:0}))});
  };
  return Object.assign(state,{form,add,location,run,e:add(),first:async(...args)=>(await run(...args)).fields[0]});
}
const opts=(f,k='website')=>({mode:'apply',documentId:f.documentId,id:f.id,draftToken:f.draftToken,onceLink:k,value:profile[k]});
async function boundary(){
  const p=page();
  for(const word of words)for(const wrapper of wrappers){
    const label=wrapper.replace('{}',word);p.e.labels[0].textContent=label;
    const f=await p.first();check(f.onceLinks,keys,label);
  }
  for(const label of ['GitHub URL','LinkedIn URL','Website URL','Portfolio URL','Consent to share your gallery',
    'Disability status','Eligibility status','Authorization to work','Sponsor profile','Work visa','Race','Gender',
    'Veteran status','Reference showcase URL','Showcase URL and gallery','Your spouse’s showcase URL',
    'Manager profile URL','Profile URL','Please share your password','Professional profile of your manager',
    'Professional profile or code profile','Showcase URL if available','Signature','Last name','Gallery password',
    'Date of birth','Gallery\u200b','My relative works here','Tell us about yourself','Professional URL for my previous employer']){
    p.e.labels[0].textContent=label;
    const f=await p.first();check(f?.onceLinks,undefined,label);
  }
  check(p.changes,[],'scans never write');
  for(const raw of ['http://plain.example.invalid','https://name@home.example.invalid/', 'https://home.example.invalid/?secret=0',
    'https://home.example.invalid/#frag','javascript:test()','https://home.example.invalid/a/../b','https://intranet/',
    'https://127.0.0.1/','https://x..invalid/','https://home.example.invalid/%0a','https://home.example.invalid/a b',
    'https://home.example.invalid/\n','https://home.example.invalid/\u202e','https://home.example.invalid/'+('z'.repeat(181)),
    'https://home.example.invalid/<tag>','',null,{},false]){
    const f=await page().first({},{website:raw});
    check(f.onceLinks,undefined,'ineligible URL '+raw);
  }
  check((await page().first({},{website:'https://test.example.invalid',github:'https://test.example.invalid/'})).onceLinks,
    undefined,'duplicate canonical paths');
  check((await page().first({},{website:profile.website,github:'bad',firstName:'Lee'})).onceLinks,['website'],'single valid URL');
  const q=page();q.e.maxLength=profile.website.length;check((await q.first()).onceLinks,
    keys.filter(k=>profile[k].length<=q.e.maxLength),'respect length limits');
  q.e.minLength=160;check((await q.first()).onceLinks,undefined);
  for(const mutate of [
    x=>x.doc.hidden=true,x=>x.win.top={},x=>x.location.protocol='http:',x=>x.e.type='text',x=>x.e.multiple=true,
    x=>x.e.attrs['aria-invalid']='true',x=>x.e.attrs['aria-describedby']='missing',x=>x.e.attrs['aria-description']='Reference',
    x=>x.e.attrs.title='Sponsor',x=>x.e.attrs['aria-label']='Code profile',x=>x.e.attrs.autocomplete='email',
    x=>x.e.attrs.placeholder='Consent',x=>x.e.attrs['aria-controls']='list',x=>x.e.attrs['data-automation-id']='manager',
    x=>x.e.pattern='https://example.*',x=>x.e.name='reviewer',x=>x.e.labels[0].invisible=true,x=>x.e.labels[0].control={},
    x=>x.e.closest=()=>null,x=>x.e.disabled=true,x=>x.e.readOnly=true,x=>x.e.value=profile.website,
    x=>x.e.invisible=true,x=>x.e.list={},x=>x.e.validity.customError=true,x=>x.add('Showcase URL'),
    x=>x.e.getRootNode=()=>({}),x=>x.e.attrs.list='some-list',x=>x.e.labels=[],
    x=>x.form.childNodes=[{nodeType:3,data:'For your reference only'}],
    x=>x.form.childNodes=[{...x.e.labels[0],tagName:'P',childNodes:[{nodeType:3,data:'I consent to sharing',length:20}]}],
    x=>x.form.attrs['aria-label']='Reference',x=>x.listeners.input({isTrusted:true,target:x.e})
  ]){
    const x=page();await x.first();mutate(x);
    check((await x.first())?.onceLinks,undefined,String(mutate));
  }
}
const panelCode=src('panel');
const intro=panelCode.indexOf('handle(async()=>{\n  const opening=epoch;'),outro=panelCode.indexOf('function showResume()',intro);
assert.ok(intro>0&&outro>intro);
const panelScripts=[src('learning'),src('intelligence'),panelCode.slice(0,intro)+panelCode.slice(outro)].map(x=>new vm.Script(x));
async function panel(x=page(),adjust=()=>{},localSuggestions=false){
  const listeners={},nodes=new Map(),buttons=[],cards=[],calls=[],writes=[],tab={id:1,url:pageURL};
  const saved={profile:copy(profile),memory:[{id:'unrelated',value:'unchanged',expires:Date.now()+1e6}],localSuggestions};
  const state={x,tab,saved,buttons,cards,calls,writes,initial:await x.run({mode:'scan',localSuggestions})};
  adjust(state);
  function redraw(html){
    for(const b of buttons)b.isConnected=false;
    cards.length=buttons.length=0;
    for(const m of html.matchAll(/<article class="card">([\s\S]*?)<\/article>/g)){
      const item=m[1],controls={
        '[data-value]':{value:item.match(/data-value value="([^"]*)"/)?.[1]||''},'[data-link]':{value:''},
        '[data-remember]':{checked:item.includes('data-remember checked')},'[data-auto]':{checked:false},
        'details.answer':{open:false},'.linkTray':item.includes('class="linkTray"')?{}:null};
      const card={controls,querySelector(k){if(k==='[data-remember]:checked,[data-auto]:checked')
          return [controls['[data-remember]'],controls['[data-auto]']].find(c=>c.checked)||null;
        return controls[k]||null},
        querySelectorAll:k=>k.split(',').flatMap(a=>controls[a]?[controls[a]]:[])};
      cards.push(card);
      for(const b of item.matchAll(/<button [^>]*data-action="([^"]+)"[^>]*>([\s\S]*?)<\/button>/g)){
        const button={dataset:{action:b[1]},html:b[2],isConnected:true,
          closest:k=>k==='[data-action]'?button:k==='article'||k==='.card'?card:null,insertAdjacentHTML(){}};
        buttons.push(button);
      }
    }
  }
  const document={
    addEventListener(k,fn){listeners[k]=fn},
    querySelectorAll:k=>k==='#review [data-action^="apply:"]'?buttons.filter(b=>b.dataset.action.startsWith('apply:')):[],
    querySelector(k){
      if(!nodes.has(k))nodes.set(k,{setAttribute(){},addEventListener(type,fn){listeners[k+' '+type]=fn},
        set innerHTML(v){this.html=v;if(k==='#review')redraw(v)},get innerHTML(){return this.html}});
      return nodes.get(k)
    }
  };
  const sink={addListener(){}};
  const chrome={tabs:{query:async()=>[state.tab],onActivated:sink,onUpdated:sink},storage:{onChanged:sink,local:{
    get:async()=>copy(state.saved),set:async o=>{writes.push(copy(o));Object.assign(saved,copy(o))}}},
    runtime:{sendMessage:async m=>{
      calls.push(copy(m));state.beforeSend?.(m);
      const r=await x.run(m.options,m.profile);
      state.afterSend?.(r,m.options);
      return r;
    }}};
  const realm=vm.createContext({chrome,document,state,window:{scrollTo(){}},URL,navigator:{locks:{request:(_,fn)=>fn()}},
    clearTimeout(){},setTimeout(){}});
  for(const script of panelScripts)script.runInContext(realm);
  const run=code=>vm.runInContext(code,realm);
  run('profile=state.saved.profile;memory=state.saved.memory;tab=state.tab;data=state.initial;localSuggestions=state.saved.localSuggestions;render()');
  const button=k=>buttons.find(b=>b.dataset.action==='once:0:'+k);
  const click=(k='website',ev={})=>listeners.click({target:button(k),button:0,detail:1,isTrusted:true,...ev});
  const html=()=>document.querySelector('#review').innerHTML;
  return Object.assign(state,{document,run,button,click,html,listeners,notice:()=>document.querySelector('#notification').textContent});
}
async function good(){
  for(const [i,key] of keys.entries()){
    const s=await panel(page(),()=>{},!!(i%2));
    const html=s.html();
    check(s.buttons.filter(b=>b.dataset.action.startsWith('once:')).map(b=>b.dataset.action),keys.map(k=>'once:0:'+k));
    check(s.button(key).html.includes(profile[key]),true);
    check(/<a\s|\schecked|\sselected|autofocus|aria-pressed|<script|\sformaction=/.test(html),false);
    check(html.includes('Fieldwork won’t remember this choice.'),true);
    check(html.includes('data-action="apply:0"'),true);
    check(s.calls,[]);check(s.writes,[]);check(s.x.changes,[]);
    if(!i&&process.argv.includes('--preview')){
      const css=readFileSync(path.join(ext,'panel.css'),'utf8');
      const mock='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'+
        '<title>Fieldwork · Profile links</title><style>'+css+'main{max-width:390px;padding-bottom:15px}</style>'+
        '<main><h1>Fieldwork</h1><p class="hint">Static preview with fictional links. The controls are inactive.</p>'+
        '<section inert>'+html+'</section></main></html>\n';
      writeFileSync(path.join(__dirname,'preview.html'),mock);
    }
    const before=copy(s.saved.memory);
    await s.click(key,{detail:i%2}); // keyboard or primary pointer
    check(s.calls.map(c=>c.options.mode),['apply','scan'],s.notice());
    const o=s.calls[0].options;
    check(o.onceLink,key);check(o.value,profile[key]);check(o.link,undefined);check(o.reviewFeatures,undefined);
    check(o.draftToken,s.initial.fields[0].draftToken);
    check(s.x.changes,[[s.x.e.id,profile[key]]]);
    check(s.writes,[]);check(s.saved.memory,before);
    check(s.notice(),'Answer confirmed.');
    check(s.run('data.fields[0].status'),'filled');
    check(!!s.button(key),false);
    await s.run("operate('undo')");
    check(s.x.e.value,'');check(s.writes,[]);check(s.saved.memory,before);
    check(!!s.button(key),true,'fresh choice needed after undo');
  }
}
async function denied(){
  const s=await panel();
  for(const ev of [{isTrusted:false},{defaultPrevented:true},{detail:2},{button:1},{shiftKey:true},{metaKey:true},{ctrlKey:true},{altKey:true}]){
    await s.click('website',ev);check(s.calls,[],JSON.stringify(ev));
  }
  const b=s.button('website');
  s.run('render()');await s.click('website',{target:b});check(s.calls,[],'stale button');
  const card=s.cards[0];
  for(const [k,prop,v] of [['[data-value]','value','Local draft'],['[data-value]','value',' '],['[data-link]','value','website'],
    ['[data-remember]','checked',true],['[data-auto]','checked',true]]){
    card.controls[k][prop]=v;await s.click();check(s.calls,[],'keep '+k);check(card.controls[k][prop],v);card.controls[k][prop]=typeof v==='string'?'':false;
  }
  card.controls['[data-link]'].value='website';
  s.listeners['#review change']({target:{closest:()=>card,matches:k=>k==='[data-link]',value:'website'}});
  check(card.controls['[data-value]'].value,profile.website);
  check(card.controls['[data-remember]'].checked,false,'manual dropdown here cannot imply consent');
  s.run('render()');check(!!s.button('website'),false,'retained draft suppresses tray');
  check(s.cards[0].controls['[data-value]'].value,profile.website);
  check(s.x.changes,[]);check(s.writes,[]);
  const t=await panel();
  for(const delta of [{frames:0},{frames:2},{cancelled:true},{interrupted:true},{errors:['incomplete']},
    {blocked:['iframe']},{blockedSubmission:true},{lostAnswers:true}]){
    t.run('data=JSON.parse(JSON.stringify(state.initial))');
    t.run('Object.assign(data,'+JSON.stringify(delta)+');render()');
    check(!!t.button('website'),false,JSON.stringify(delta));
  }
  for(const delta of [{source:'saved'},{source:'learned'},{status:'preserved'},{status:'filled'},{status:'ready'},
    {status:'suggested'},{learned:true},{key:'website'},{kind:'text'},{policy:'manual'},{frameId:2},{documentId:''},
    {options:['one']},{link:'github'},{draftToken:0},{memoryId:''},{value:'something'},{scope:'other'},
    {explicitLink:true},{quickChoice:true},{onceLinks:['email']},{learnable:[]}]){
    t.run('data=JSON.parse(JSON.stringify(state.initial));Object.assign(data.fields[0],'+JSON.stringify(delta)+');render()');
    check(!!t.button('website'),false,JSON.stringify(delta));
  }
  t.run('data=JSON.parse(JSON.stringify(state.initial));data.fields.push({...data.fields[0]});render()');
  check(!!t.button('website'),false,'duplicate row key');
  t.run('data=state.initial;localSuggestions=true;FWIntelligence={fit:()=>({predict:()=>({key:"github",support:2})})};render()');
  check(!!t.button('website'),false,'existing proposal keeps its original path');
  for(const expr of ['busy=true','guiding=true','document.hidden=true','route="profile"','data.fields[0].label="Changed"',
    'profile.website="https://new.example.invalid"','data.fields[0].draftToken++','tab.url+="?other"',
    'memory.push({id:data.fields[0].memoryId})','localSuggestions=true']){
    const r=await panel();r.run(expr);await r.click();check(r.calls,[],expr);
  }
  const owner=await panel();
  owner.saved.profile={...profile,website:profile.github};await owner.click();check(owner.calls,[],'changed durable profile');
  const race=await panel();
  race.saved.memory=[{id:race.initial.fields[0].memoryId,expires:Date.now()+1e5}];
  await race.click();check(race.x.changes,[],'new saved answer wins');check(race.writes,[]);
  const halted=await panel();
  halted.run('chrome.storage.local.get=async()=>{stopEpoch=epoch;return state.saved}');
  await halted.click();check(halted.calls,[],'Stop before dispatch');
  const double=await panel();await Promise.all([double.click(),double.click('github')]);
  check(double.x.changes,[[double.x.e.id,profile.website]],'only one active answer');
  check(double.writes,[]);
}
async function live(){
  for(const change of [o=>o.onceLink='firstName',o=>o.onceLink='unavailable',o=>o.onceLink='github',
    o=>o.link='website',o=>o.draftToken++,o=>delete o.draftToken,o=>o.value='https://changed.example.invalid/',
    o=>o.value+=' ',o=>o.id='wrong',o=>o.reviewFeatures=[1]]){
    const x=page(),o=opts(await x.first());change(o);
    await assert.rejects(x.run(o));check(x.changes,[],String(change));
  }
  for(const mutate of [
    x=>x.form.childNodes=[{nodeType:3,data:'For your manager'}],
    x=>x.e.value=profile.portfolio,x=>x.e.attrs.title='Work visa',x=>x.e.attrs['aria-label']='Reference showcase URL',
    x=>x.add('Showcase URL'),x=>x.e.labels[0].textContent='Different prompt',x=>x.e.attrs['aria-invalid']='true',
    x=>x.e.labels[0].invisible=true,x=>x.e.attrs.placeholder='Do not paste',x=>x.e.required=false,
    x=>x.e.maxLength=7,x=>x.e.type='text',x=>x.e.attrs['aria-controls']='options',
    x=>x.e.readOnly=true,x=>x.e.isConnected=false,x=>x.doc.hidden=true,x=>x.e.parentNode={},
    x=>x.location.pathname='/different',x=>x.listeners.input({isTrusted:true,target:x.e})
  ])for(const timing of ['before','focus']){
    const x=page(),f=await x.first();
    if(timing==='before')mutate(x);else x.e.onFocus=()=>mutate(x);
    try{
      const r=await x.run(opts(f));check(r.fields[0]?.status==='filled',false,String(mutate));
    }catch(err){assert.match(err.message,/changed|edited|answer this item/)}
    check(x.changes,[],timing+' '+String(mutate));
  }
  const once=page(),o=opts(await once.first());
  once.e.onFocus=()=>once.e.labels[0].invisible=true;
  check((await once.first(o)).status,'review');
  once.e.labels[0].invisible=false;once.e.onFocus=undefined;
  await assert.rejects(once.run(o),/Link or question changed/);check(once.changes,[],'spent ticket cannot replay');
  const old=page();old.e.value=profile.website;const s=await panel(old);
  check(!!s.button('website'),false);check(old.changes,[]);
  const regular=page(),f=await regular.first();
  await regular.run({mode:'fill',preview:[f.id]});check(regular.changes,[],'ordinary autofill cannot pick a URL');
}
async function proof(){
  for(const mutate of [
    s=>s.x.onSettle=()=>s.x.e.value='',
    s=>s.x.e.onBlur=()=>s.x.e.required=false,
    s=>s.x.e.onBlur=()=>s.x.form.childNodes=[{nodeType:3,data:'For your employer'}],
    s=>s.x.e.onBlur=()=>s.x.e.validity.valid=false,
    s=>s.x.e.onBlur=()=>s.x.e.labels[0].invisible=true,
    s=>s.x.e.onBlur=()=>s.x.e.labels[0].textContent='Changed',
    s=>s.beforeSend=o=>{if(o.options.mode==='scan')s.x.e.value=profile.github},
    s=>s.beforeSend=o=>{if(o.options.mode==='scan')s.x.add('Showcase URL')},
    s=>s.beforeSend=o=>{if(o.options.mode==='scan')s.x.e.attrs.title='Changed'},
    s=>s.afterSend=(r,o)=>{if(o.mode==='scan')r.fields[0].proof++},
    s=>s.afterSend=(r,o)=>{if(o.mode==='apply')r.cancelled=true},
    s=>s.afterSend=(r,o)=>{if(o.mode==='apply')r.blockedSubmission=true},
    s=>s.afterSend=(r,o)=>{if(o.mode==='scan')r.interrupted=true},
    s=>s.afterSend=(r,o)=>{if(o.mode==='scan')r.errors=['partial']}
  ]){
    const s=await panel();mutate(s);await s.click();
    check(s.notice()==='Answer confirmed.',false,String(mutate));check(s.writes,[]);
  }
}
(async()=>{
  for(const fn of [boundary,good,denied,live,proof]){
    const start=checks;await fn();console.log(fn.name,checks-start);
  }
  console.log(checks+' link tray checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
