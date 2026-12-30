'use strict';
// Current code with authored input doubles, no browser, network or real timers.
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const candidate=process.argv[2]?path.resolve(process.argv[2]):path.join(__dirname,'../../extension');
const read=(dir,file)=>fs.readFileSync(path.join(dir,file),'utf8');
const us={city:'Portland',state:'OR',country:'United States',location:'Portland, OR',postalCode:'97201',address:'Example Street'};
const ca={city:'London',state:'Ontario',country:'Canada',location:'London, Ontario'};
function environment(dir){
  let clock=0;
  const body={querySelector(){return null}};
  class Input {get value(){return this._value||''}set value(v){this._value=v}}
  class Ev { constructor(type,opts){Object.assign(this,opts,{type})} }
  const ctx=vm.createContext({
    document:{body},location:{hostname:'example.invalid',href:'about:blank'},
    window:{},scrollY:0,Node:{DOCUMENT_POSITION_FOLLOWING:4},
    HTMLInputElement:Input,MouseEvent:Ev,Event:Ev,InputEvent:Ev,KeyboardEvent:Ev,
    getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'}),
    performance:{now:()=>clock},setTimeout:(fn,ms)=>{clock+=ms;queueMicrotask(fn)},clearTimeout(){},
    MutationObserver:class{observe(){}disconnect(){}},
    FWWorkday:{describe:(_,d)=>d,handles:()=>false},FWEdu:{handles:()=>false},
    FWLearn:{site:()=>''}
  });
  const run=(s,file)=>vm.runInContext(s,ctx,{filename:file});
  for(const file of ['policy.js','academic.js','student.js','geo.js','engine.js']){
    let s=read(dir,file);
    if(file==='engine.js'){
      // Inject a one-control list in memory. Keep real prompt extraction, classification,
      // profile resolution, option matching, readiness and generic combo interaction.
      s=s.replace('const fields=tree();assignRows(fields,p);',
        'const fields=[{...describe(globalThis.input),record:globalThis.record}];')
        .replace('globalThis.fieldwork={run};','globalThis.fieldwork={snapshot,allowed,optionFor,combo,testValue};');
    }
    run(s,file);
  }
  const target=ctx.fieldwork;
  function sample({label,kind='text',hint='',group='',heading='',profile=us,record,opts=[],existing='',maxLength=-1,native=false,help=''}){
    let root,box;
    const calls={queries:0,clicks:0};
    const common={
      isConnected:true,getAttribute(){return null},closest(){return null},querySelector(){return null},
      querySelectorAll(){return []},matches(){return false},getRootNode(){return root},
      getBoundingClientRect:()=>({left:1,right:21,width:20,height:20,top:1,bottom:21})
    };
    const e=Object.assign(new Input(),common,{
      tagName:kind==='select'?'SELECT':kind==='textarea'?'TEXTAREA':'INPUT',type:'text',name:hint,id:'',
      value:existing,selectedIndex:existing?1:-1,maxLength,labels:[],parentElement:body,
      matches(sel){return (sel==='input'||sel==='input,textarea')&&kind!=='select'||
        native&&['input:not([disabled],[readonly])','.ashby-application-form-input-autocomplete'].includes(sel)},
      closest(sel){if(group&&sel.startsWith('fieldset,'))return {...common,getAttribute:n=>n==='aria-label'?group:''};return null},
      addEventListener(){},removeEventListener(){},focus(){root.activeElement=e},blur(){root.activeElement=null},
      dispatchEvent(event){if(event.type==='input'&&e.value)calls.queries++;if(event.key==='Escape')props['aria-expanded']='false'}
    });
    if(heading)e.parentElement={...common,parentElement:body,querySelectorAll:sel=>sel.includes('heading')?
      [{...common,innerText:heading,compareDocumentPosition:()=>4}]:[]};
    const props={'aria-label':label,'aria-description':help};
    if(kind==='combo')Object.assign(props,{role:'combobox','aria-controls':'menu','aria-expanded':'true'});
    e.getAttribute=n=>props[n]||null;
    e.options=opts.map((opt,i)=>{
      const [text,key]=typeof opt==='string'?[opt,String(i+1)]:opt;
      return {...common,index:i,innerText:text,label:text,value:key,getAttribute:n=>n==='data-value'?key:null,
        dispatchEvent(ev){if(ev.type==='click'){calls.clicks++;e.value=text;props['aria-expanded']='false'}}};
    });
    box={...common,querySelectorAll:sel=>sel==='[role=option]'?e.options:[]};
    root={activeElement:null,querySelectorAll:sel=>sel==='[role=listbox]'?[box]:[],getElementById:id=>id==='menu'?box:null};
    ctx.input=e;ctx.record=record;
    const [f]=target.snapshot(profile);
    const options=e.options.map(o=>({label:o.label,value:o.value,e:o}));
    const actual=target.allowed(f)?kind==='combo'?target.optionFor(options,f)?.label||'':kind==='select'?f.match?.label||'':f.value:'';
    return {f,actual,calls,props};
  }
  async function interact(config){
    const {f,calls}=sample({...config,kind:'combo'}),start=clock;
    let committed=false;
    if(target.allowed(f)){
      const clicked=await target.combo(f,{url:'about:blank'});
      committed=clicked&&target.testValue(f);
    }
    return {...calls,committed,ms:clock-start};
  }
  return {sample,interact,ctx};
}
const cases=[];
const add=(category,label,expected='',opts={})=>cases.push({category,label,expected,...opts});
const positive=(label,expected,params={})=>add('Residence',label,expected,params);
const negative=(label,params={})=>add('Residence',label,'',params);
for(const label of ['Current location (city, state)','Current location (City/State/Province)','Location [city, state]',
 'What city and state do you live in?','What city and state are you currently based in?',
 'Where do you currently reside? (City & State)','Where are you currently located? (City and State)',
 'City and state (required)','Please list your current city and state of residence',
 'Please provide your city and state or province','Current city / state','Town, province',
 'Please list the city and state/province that you are located in today.'])positive(label,'Portland, OR');
positive('City / state','Portland, OR',{kind:'textarea'});
positive('What is your current location (city, state, country)?','Portland, OR, United States');
positive('Where are you based? City, state/province, country','Portland, OR, United States');
positive('What is your current country of residence, including state/province/region and city?','Portland, OR, United States');
positive('Current location (city and country)','Portland, United States');
positive('What is your city and country of residence?','Portland, United States',{kind:'textarea'});
positive('Current location','Portland, OR');
positive('City','Portland',{group:'Current home address'});
positive('Location','Tucson, AZ',{heading:'Work experience',record:{location:'Tucson, AZ'}});
positive('Postal code','97201');
positive('Street address','Example Street');
for(const label of ['Foreign postal code','City and ZIP code','Location and postal code','State and ZIP',
 'City or state','State and city','City, state and country','City, state and ZIP code','City or country',
 'Preferred city and state','Where would you like to be based? (City, State)','City and state of birth',
 'What city and state will you work in?', 'City and state of your previous employer','Current city, state and school',
 'Current location (city and state) if willing to relocate','City, state and phone','Current location of your supervisor',
 'Are you willing to relocate to this city?','State of citizenship','Where are you located during your internship?',
 'Where can you work? (city, state)','Please indicate if you are based in this city','City, state and country of citizenship'])negative(label);
for(const [label,args] of [
 ['Current city and state',{profile:{...us,state:''}}],
 ['Current location (city, state)',{profile:{...us,city:''}}],
 ['Current city, state, country',{profile:{...us,country:''}}],
 ['City and state',{maxLength:3}],['Current location (city, state)',{existing:'Manual'}],
 ['Current location (city, state)',{native:true}],['State and country',{kind:'textarea'}],
 ['City',{heading:'Education'}],['State',{heading:'School address'}],['City',{group:'Campus address'}],
 ['Location',{hint:'desiredLocation'}],['City',{hint:'relocationCity'}],['State',{group:'Work location'}],
 ['City',{heading:'Relocation'}],['City',{heading:'Preferred work location'}],['City',{group:'Foreign address'}],
 ['City',{group:'Canadian address'}],['City',{group:'Permanent address'}],
 ['State',{group:'Outside the United States'}],['Zip code',{heading:'International address'}],
 ['City and state',{group:'Current employer'}],['City and state',{heading:'Previous work experience'}],
 ['Postal code',{hint:'foreignAddressPostalCode'}],['Address',{group:'Relocation'}],
 ['City',{group:'Emergency contact'}],['State',{group:'If you plan to move'}],
 ['City',{help:'Only if you are relocating'}],['Location',{help:'Preferred office'}],
 ['City',{help:'Address of your supervisor'}],['State',{help:'Canadian residents'}],
 ['Postal code',{help:'International address'}],['Street address',{help:'For emergency contact'}],
 ['City',{heading:'Previous address'}],['City',{heading:'Your preferred office'}]
])negative(label,args);
const state=(label,result,profile=us,extra={})=>add('State text',label,result,{profile,...extra});
for(const label of ['State','State/province','Province','State or province','State (US)','U.S. state','Which state do you currently reside in?'])state(label,'OR');
state('Canadian province','Ontario',ca);
state('State','OR',{...us,state:'Oregon'},{maxLength:2});
for(const label of ['State abbreviation','State (two-letter code)','2-letter state abbreviation','State (2 letters)','State code'])state(label,'OR',{...us,state:'Oregon'});
state('State (full name)','Oregon');
state('Full state name','District of Columbia',{...us,state:'DC'});
state('State name','New Mexico',{...us,state:'NM'});
state('Canadian province','');
state('Province (Canada)','');
state('State (US)','',ca);
state('United States state','',ca);
state('US state','',{...us,country:''});
state('State (full name)','',us,{maxLength:2});
state('State abbreviation','',{...us,state:'West'});
state('State abbreviation','',{...us,country:'Canada',state:'Ontario'});
state('State abbreviation','',{...us,country:''});
state('State code','',{...us,state:'OR or WA'});
state('State name of your school','');
state('State abbreviation of preferred office','');
state('State abbreviation','',{...us,state:''});
state('State of birth','');
function menu(label,opts,expected='',extra={}){
  add('Menus',label,expected,{kind:'select',opts,...extra});
}
menu('State',['Oregon (OR)','Ohio (OH)'],'Oregon (OR)');
menu('State',['OR (Oregon)','OH (Ohio)'],'OR (Oregon)');
menu('State',['Oregon — OR','Washington — WA'],'Oregon — OR');
menu('State',['OR - Oregon','ME'],'OR - Oregon');
menu('State',['CA','OR'],'OR');
menu('State',['New York (NY)','New Mexico (NM)'],'New Mexico (NM)',{profile:{...us,state:'New Mexico'}});
menu('State',['Oregon (OR)','OR']);
menu('State',['OR','Oregon']);
menu('State',['OR - Washington - Oregon']);
menu('State',['OR (Ohio)']);
menu('State',['Oregon (WV)']);
menu('State',['OR (Oregon territory)']);
menu('State',[['','OR']]);
menu('State',[['Oregon','10'],['Maine','10']]);
menu('City and state',[['Portland, OR','p'],['Portland, ME','p']]);
menu('Country',[['','US']]);
menu('Country',['United States +1','Canada +1'],'United States +1');
menu('City',['Portland','Albany'],'Portland');
menu('City',['Portland, OR','Portland, ME'],'Portland, OR');
menu('City',['Portland','Portland, ME']);
menu('City',['Portland','Portland']);
menu('Current location',['Portland, Oregon, USA','Portland, Maine, USA'],'Portland, Oregon, USA');
menu('City and state',['Portland, Oregon','Portland, ME'],'Portland, Oregon');
menu('Location',['Portland, Oregon','Portland, OR']);
menu('Location',['Portland, OR','Portland, Oregon, USA']);
menu('Location',['Portland, ME','South Portland, OR']);
menu('Location',['Portland, OR, Canada']);
menu('Location',['Portland, OR'], '', {profile:{...us,city:'Albany'}});
menu('City',['Portland, OR'], '', {profile:{...us,state:''}});
menu('Location',['Portland, OR','Portland, Oregon, USA'],'',{kind:'combo'});
menu('City',['Portland','Portland, Maine, USA'],'',{kind:'combo'});
menu('City',['Portland, OR','Portland, Maine, USA'],'Portland, OR',{kind:'combo'});
menu('City',['Portland, OR, Oregon, USA','Portland, ME'],'Portland, OR, Oregon, USA',{kind:'combo'});
menu('City',['Portland, OR, Ohio, USA'],'',{kind:'combo'});
menu('City',['Portland, OR, USA'],'',{kind:'combo',profile:{...us,country:''}});
menu('State and country',['United States'],'',{kind:'combo'});
menu('Current location (city and country)',['United States'],'',{kind:'combo'});
const patched=environment(candidate);
function check(which,test){
 const counts={};let failed=0;
 for(const c of cases){
    const n=counts[c.category]??={correct:0,positives:0,negatives:0,falsePositive:0,wrongValue:0};
    const {actual}=test.sample(c);
    if(c.expected){n.positives++;if(actual===c.expected)n.correct++;else if(actual)n.wrongValue++}
    else {n.negatives++;if(actual)n.falsePositive++}
    if(actual!==c.expected){
      failed++;
      console.error(which,JSON.stringify(c),'got',JSON.stringify(actual));
    }
    if(c.opts)assert.equal(test.sample({...c,opts:c.opts.slice().reverse()}).actual,actual,'menu order '+c.label);
 }
 console.log(which,cases.length);console.table(counts);
 assert.equal(failed,0,'synthetic expectations');
}
function stateRoundTrips(){
  // Word-like codes, multiword names and the federal district.
  const entries=[
    ['CA','California'],['DC','District of Columbia'],['HI','Hawaii'],['IN','Indiana'],
    ['MA','Massachusetts'],['ME','Maine'],['NH','New Hampshire'],['NY','New York'],
    ['OK','Oklahoma'],['OR','Oregon'],['WA','Washington'],['WV','West Virginia']
  ];
  for(let i=0;i<entries.length;i++){
    const [code,name]=entries[i], [other,wrong]=entries[(i+1)%entries.length];
    const stateValue=(state,label)=>patched.sample({profile:{...us,state},label}).actual;
    assert.equal(stateValue(code,'Full state name'),name);
    assert.equal(stateValue(name,'State abbreviation'),code);
    for(const pos of [code,name,name+' ('+code+')',code+' – '+name]){
      assert.equal(patched.ctx.FWPolicy.matches(pos,code,'state'),true,pos);
    }
    for(const neg of [wrong,other,name+' ('+other+')',code+' - '+wrong+' - '+name]){
      assert.equal(patched.ctx.FWPolicy.matches(neg,code,'state'),false,neg);
    }
  }
  console.log('PASS',entries.length,'state and district round trips with cross-state decoys');
}
async function simulate(){
  for(const [label,opts,selected] of [
    ['Location',['Portland, OR','Portland, Oregon, USA'],false],
    ['City',['Portland','Portland, ME'],false],
    ['State',['Oregon (OR)','OR'],false],
    ['City',['Portland, OR, Oregon, USA','Portland, ME'],true],
    ['City',['Portland, OR','Portland, ME'],true],
    ['State',['Oregon (OR)','Ohio (OH)'],true]
  ]){
    const now=await patched.interact({label,opts});

    assert.equal(now.committed,selected);assert.equal(now.queries,0);
    assert.equal(now.clicks,Number(selected));assert(now.ms<=110);
  }
}
(async()=>{check('candidate',patched);stateRoundTrips();await simulate();console.log("PASS 6 pre-opened menus without filtering")})().catch(e=>{console.error(e);process.exitCode=1});
