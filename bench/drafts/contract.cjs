// Run node bench/drafts/contract.cjs [path-to-extension] [path-to-learning.js].
// Synthetic Node-only UI contract. No browser, network, profile files, or site data.
'use strict'
const {readFileSync}=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const assert=require('node:assert/strict')
const directory=process.argv[2] || path.join(__dirname,'../../extension')
const source=k=>readFileSync(path.join(directory,k+'.js'),'utf8')
const learning=process.argv[3]?readFileSync(process.argv[3],'utf8'):source('learning')
const panel=source('panel')
const engine=source('engine')
let passed=0
function check(condition,description){assert.ok(condition,description);passed++}

async function engineChecks(){
  const realm=vm.createContext({FWPolicy:{clean:String,reviewChoice:()=>false},document:{body:{},querySelectorAll:()=>[]},scrollY:0,
    location:{href:'opening-A'},performance:{now:()=>10},
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'})})
  vm.runInContext(learning,realm)
  vm.runInContext(engine.replace('globalThis.fieldwork={run};',
    'globalThis.fieldwork={run,bindDraft,signature,viewKey,changed};snapshot=()=>globalThis.present;'),realm)
  const {bindDraft,signature,viewKey,changed}=realm.fieldwork
  const root={},attrs={},form={getAttribute(){return ''}}
  const e={isConnected:true,form,parentNode:form,parentElement:form,id:'draft-control',
    getAttribute:k=>attrs[k],getRootNode:()=>root,matches:()=>false,closest:()=>null,
    getBoundingClientRect:()=>({width:40,height:40,right:40,bottom:40})}
  const f={e,kind:'text',key:'',options:[],policy:'unknown',before:'',memoryId:'q',
    group:'',section:'',semantic:'studio name',label:'Studio name'}
  function bind(prior,url='opening-A'){
    const item={status:'review',policy:f.policy}
    const binding={signature:signature(f,f.options),view:viewKey(f),url,before:f.before}
    bindDraft(f,item,prior,binding)
    assert.deepEqual(Object.keys(item).sort(),binding.draftToken?['draftToken','policy','status']:['policy','status'])
    return binding
  }
  const original=bind()
  check(original.draftToken>0&&bind(original).draftToken===original.draftToken,'stable empty editor')
  const scan=async present=>{
    realm.present=present?[{...f,id:'synthetic',signature:signature(f,f.options)}]:[]
    const result=await realm.fieldwork.run({},{mode:'scan'})
    return result.fields[0]?.draftToken
  }
  const initialToken=await scan(true)
  check(initialToken>0&&initialToken===await scan(true),'real scan loop shares an identical binding')
  await scan(false)
  check(initialToken!==await scan(true),'missing control cannot regain its token')
  check(bind(original,'opening-B').draftToken!==original.draftToken,'changed page')
  for(const [object,key,value] of [[f,'label','New label'],[f,'group','Other row'],[f,'row',3],
      [f,'required',true],[e,'form',{...form}],[e,'parentNode',{}],[e,'id','different'],
      [e,'placeholder','Different prompt'],[attrs,'aria-description','Different instructions']]){
    const prior=object[key];object[key]=value
    check(bind(original).draftToken!==original.draftToken,'changed '+key)
    object[key]=prior
  }
  for(const [object,key,value] of [[f,'kind','file'],[f,'kind','select'],[f,'kind','checkbox'],
      [f,'policy','manual'],[f,'policy','suggest'],[f,'before','answered'],[f,'options',[{label:'One',value:'1'}]],
      [f,'label','Eligibility for work'],[f,'label','Consent'],[e,'readOnly',true],[e,'disabled',true],
      [e,'list',{}],[e,'isConnected',false],[attrs,'aria-controls','picker']]){
    const prior=object[key];object[key]=value
    check(!bind(original).draftToken,'ineligible '+key+' '+value)
    object[key]=prior
  }
  changed.add(e)
  check(!bind(original).draftToken,'trusted manual change')
}

const field={documentId:'document',frameId:0,id:'2',kind:'text',label:'Studio name',policy:'unknown',
  options:[],required:true,status:'review',draftToken:1,source:'profile',value:'',memoryId:'studio',
  learnable:['firstName'],scope:'workspace'}
const first={...field,id:'1',label:'Lab name',memoryId:'lab',draftToken:2}
const ready={...first,policy:'fact',status:'ready',value:'ready',draftToken:undefined}
const savedField={...field,source:'saved',value:'saved answer',link:'firstName'}
const text='hand-typed <local> & unconfirmed'
function fakeCard(html){
  const controls={}
  const answer=html.match(/data-value value="([^"]*)"/)
  if(answer)controls['[data-value]']={value:answer[1]}
  if(html.includes('data-remember'))controls['[data-remember]']={checked:/data-remember checked/.test(html)}
  if(html.includes('data-auto'))controls['[data-auto]']={checked:false}
  if(html.includes('data-link'))controls['[data-link]']={value:html.includes('"firstName" selected')?'firstName':''}
  if(html.includes('<details'))controls['details.answer']={open:false}
  return {controls,querySelector:k=>controls[k]||null,
    querySelectorAll:keys=>keys.split(',').map(k=>controls[k]).filter(Boolean)}
}
function setup(fields=[ready,field]){
  const calls=[],writes=[],nodes=new Map(),buttons=new Map(),listeners={}
  const tab={id:1,url:'synthetic-page'}
  const memory=[{id:'studio',value:'saved answer',expires:Date.now()+1e6}]
  const saved={profile:{firstName:'Artificial'},memory,localSuggestions:false}
  const state={tab,saved,calls,writes,buttons,reply:()=>{throw Error('unexpected send')}}
  const document={
    addEventListener(){},
    querySelectorAll(k){return k==='#review [data-action^="apply:"]'?[...buttons.values()]:[]},
    querySelector(k){
      const found=k.match(/^#review \[data-action="apply:(\d+)"\]$/)
      if(found)return buttons.get(Number(found[1]))||null
      if(!nodes.has(k))nodes.set(k,{
        setAttribute(){},addEventListener(){},insertAdjacentHTML(_,v){this.html=(this.html||"")+v},
        set innerHTML(v){
          this.html=v
          if(k!=='#review')return
          buttons.clear()
          for(const m of v.matchAll(/<article class="card">([\s\S]*?)<\/article>/g)){
            const index=m[1].match(/data-action="apply:(\d+)"/)
            if(!index)continue
            const card=fakeCard(m[1])
            buttons.set(Number(index[1]),{dataset:{action:'apply:'+index[1]},closest:()=>card,insertAdjacentHTML(){card.note=true}})
          }
        },
        get innerHTML(){return this.html}
      })
      return nodes.get(k)
    }
  }
  const listen=kind=>({addListener(fn){listeners[kind]=fn}})
  const chrome={
    tabs:{query:async()=>[state.tab],onActivated:listen('activate'),onUpdated:listen('update')},
    storage:{onChanged:listen('storage'),local:{get:async()=>state.saved,
      async set(value){writes.push(structuredClone(value));Object.assign(state.saved,value)}}},
    runtime:{async sendMessage(msg){
      calls.push(structuredClone(msg))
      return {frames:1,errors:[],blocked:[],cancelled:false,interrupted:false,blockedSubmission:false,
        ...state.reply(msg.options)}
    }}
  }
  const realm=vm.createContext({document,chrome,window:{scrollTo(){}},navigator:{locks:{request:(_,fn)=>fn()}},
    clearTimeout(){},setTimeout(){},initial:structuredClone(fields),state,
    FWIntelligence:{fit:()=>({predict:()=>state.proposal}),teach(item){state.taught=true;return item}}})
  // The panel loads these two before learning.js; older builds have no bank.js.
  for(const name of ['policy','bank'])try{vm.runInContext(source(name),realm)}catch(e){if(e.code!=='ENOENT')throw e}
  vm.runInContext(learning,realm)
  const begin=panel.indexOf('handle(async()=>{\n  const opening=epoch;')
  const end=panel.indexOf('function showResume()',begin)
  assert.ok(begin>0&&end>begin)
  const run=code=>vm.runInContext(code,realm)
  run(panel.slice(0,begin)+panel.slice(end))
  run('tab=state.tab;profile=state.saved.profile;memory=state.saved.memory;data={fields:initial};render()')
  const card=(i=1)=>buttons.get(i)?.closest()
  const input=(i=1)=>card(i).querySelector('[data-value]')
  return Object.assign(state,{run,card,input,listeners,document,filter:k=>run("act('filter:"+k+"')")})
}
async function panelChecks(){
  {
    const s=setup()
    s.input().value=text
    s.card().controls['[data-remember]'].checked=true
    s.card().controls['[data-auto]'].checked=true
    s.card().controls['[data-link]'].value='firstName'
    await s.filter('profile');check(!s.card(),'hidden')
    await s.filter('pending')
    check(s.input().value===text&&s.card().controls['details.answer'].open,'draft reopened after hidden filter')
    check(!s.card().controls['[data-remember]'].checked&&!s.card().controls['[data-auto]'].checked&&
      !s.card().controls['[data-link]'].value,'no consent or linked profile copied')
    check(!s.document.querySelector('#review').innerHTML.includes(text),'draft is not serialized into markup')
    check(!s.calls.length&&!s.writes.length,'filter only')
  }
  for(const cleared of [true,false]){
    const s=setup([ready,savedField])
    if(cleared)s.input().value=''
    s.card().controls['[data-remember]'].checked=false
    await s.filter('profile');await s.filter('pending');await s.filter('all')
    check(s.input().value===(cleared?'':savedField.value),'clear remains explicit')
    check(!s.card().controls['[data-remember]'].checked,'remember off')
    check(!s.calls.length&&!s.writes.length,'no persistence')
  }
  for(const mode of ['apply','decide','fill']){
    const target=mode==='apply'?first:mode==='fill'?ready:{...first,policy:'manual',quickChoice:true}
    const s=setup([target,field])
    s.input().value=text
    const written={...target,status:'filled',source:'confirmed',proof:5,value:mode==='decide'?'Yes':'first answer'}
    s.reply=opts=>opts.mode==='scan'?{fields:[field,{...written,status:'preserved'}]}:
      opts.mode==='fill'?{fields:[field,written]}:{fields:[written]}
    if(mode==='apply'){
      s.input(0).value='first answer'
      s.card(0).controls['[data-remember]'].checked=true
      s.active=s.card(0)
      await s.run("operate('apply',data.fields[0],state.active)")
    }else if(mode==='fill')await s.run("operate('fill')")
    else await s.run("operate('decide',data.fields[0],null,'Yes')")
    check(s.input(0).value===text,'draft follows reordering '+mode)
    check(!JSON.stringify([s.calls,s.writes]).includes(text),'draft never sent '+mode)
    check(s.writes.length===(mode==='apply'?1:0),'only confirmed preference written '+mode)
    if(mode==='apply')check(s.writes[0].memory[0].value==='first answer'&&s.writes[0].memory[1].id==='studio','other preference kept')
  }
  for(const change of ["f.label='New label'","f.options=['A']","f.draftToken=3","f.id='3'","f.documentId='other'",
    "f.frameId=2","f.required=false","f.section='Other'","f.source='saved'","f.value='fresh suggestion'",
    "f.memoryId='other'","delete f.draftToken","f.link='firstName'","f.kind='textarea'",
    "f.learned=true","f.explicitLink=true","f.frameId=-1","delete f.options","memory[0].expires=1",
    "f.quickChoice=true","f.learnable=[]","data.cancelled=true","data.errors=['incomplete']",
    "data.blocked=['frame']","data.fields.push({...f})","tab.id=4","tab.url='new-route'",
    "profile.firstName='New owner'","memory[0].value='new preference'"]){
    const s=setup()
    s.input().value=text
    s.run('{const f=data.fields[1];'+change+';render()}')
    check(s.input()?.value!==text,'drop after '+change)
  }
  {
    const s=setup()
    s.input().value=text
    await s.filter('profile')
    s.run("data.fields[1].draftToken=2;render();data.fields[1].draftToken=1;render()")
    await s.filter('pending')
    check(s.input().value==='','hidden mismatch cannot recover')
  }
  {
    const s=setup()
    s.run("localSuggestions=true;state.proposal={key:'firstName',support:2};render()")
    s.input().value=text
    s.run('state.proposal.support=3;render()')
    check(!s.input().value,'proposal changed')
  }
  {
    const s=setup([ready,savedField])
    s.input().value=text
    s.card().controls['[data-remember]'].checked=false
    await s.filter('profile');await s.filter('pending')
    check(!s.calls.length&&!s.writes.length,'unconfirmed opt-out changes no preference')
    s.active=s.card()
    s.reply=opts=>opts.mode==='scan'?{fields:[ready,{...field,proof:7,status:'preserved'}]}:
      {fields:[{...field,proof:7,source:'confirmed',status:'filled',value:text}]}
    await s.run("operate('apply',data.fields[1],state.active)")
    check(s.calls[0].options.value===text&&!s.calls[0].options.link,'only explicit confirmation sends the text')
    check(s.writes.length===1&&!s.writes[0].memory.length&&!s.taught,'explicit opt-out honored on confirmation')
  }
  {
    const s=setup([{...first,features:{}},field])
    s.saved.localSuggestions=true
    s.run('localSuggestions=true;render()')
    s.input().value=text
    s.input(0).value='Artificial'
    s.active=s.card(0)
    s.active.controls['[data-link]'].value='firstName'
    s.active.controls['[data-auto]'].checked=true
    s.active.controls['[data-remember]'].checked=true
    s.reply=opts=>opts.mode==='scan'?{fields:[field,{...first,proof:8,status:'preserved'}]}:
      {fields:[{...first,proof:8,source:'confirmed',status:'filled',features:{},explicitLink:true,value:'Artificial'}]}
    await s.run("operate('apply',data.fields[0],state.active)")
    check(s.taught&&s.writes[0].memory[0].auto&&s.writes[0].memory[0].link==='firstName','fresh explicit teaching unchanged')
    check(s.input(0).value===text&&!JSON.stringify(s.writes).includes(text),'other draft excluded from teaching')
  }
  for(const [cause,corrupt] of Object.entries({
    missing:v=>{v.fields=[]},duplicate:v=>v.fields.push(v.fields[0]),
    unproved:v=>delete v.fields[0].proof,different:v=>v.fields[0].proof++,
    changed:v=>v.fields[0].label='New',rejected:v=>v.fields[0].status='review',
    document:v=>v.fields[0].documentId='new',frame:v=>v.fields[0].frameId=1,
    error:v=>v.errors=['incomplete'],blocked:v=>v.blocked=['frame'],
    interrupted:v=>v.interrupted=true,cancelled:v=>v.cancelled=true,
    submit:v=>v.blockedSubmission=true,noMetadata:v=>v.frames=0
  }))for(const at of ['apply','scan']){
    const s=setup([first,field])
    s.input(0).value='Confirmation'
    s.active=s.card(0)
    s.active.controls['[data-remember]'].checked=true
    s.reply=opts=>{
      const written={...first,proof:7,source:'confirmed',status:'filled',value:'Confirmation'}
      const result={fields:[opts.mode==='scan'?{...first,proof:7,status:'preserved'}:written]}
      if(opts.mode===at)corrupt(result)
      return result
    }
    await s.run("operate('apply',data.fields[0],state.active)")
    check(!s.writes.length&&!s.taught&&s.document.querySelector('#notification').textContent!=='Answer confirmed.',
      'no positive feedback or memory for '+cause+' on '+at)
  }
  {
    const s=setup()
    s.input().value=text
    s.run("navigate('manage');navigate('app')")
    check(!s.input().value,'leaving application route')
    s.input().value=text
    await s.run('tabChange()')
    check(!s.buttons.size&&s.run('reviewDrafts.size===0'),'tab change clears DOM and memory')
  }
}
;(async()=>{await engineChecks();await panelChecks();console.log(passed+' draft checks passed')})()
  .catch(err=>{console.error(err);process.exitCode=1})
