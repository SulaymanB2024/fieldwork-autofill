'use strict';
const assert=require('node:assert/strict');
const vm=require('node:vm');
const {fixture,patched}=require('./synthetic.cjs');
const clone=v=>JSON.parse(JSON.stringify(v));
let count=0;
async function run(name,fn){await fn();count++;console.log('PASS',name)}
function values(f){return Object.fromEntries(Object.entries(f.controls).map(([k,e])=>[k,e.tag==='select'&&e.value?e.selectedOptions[0].label:e.value]))}
function same(got,wanted){assert.deepEqual(clone(got),clone(wanted))}
function changeLabel(f,k,value){f.labelNodes[k].childNodes[0].data=value}
function eligible(scan){assert.equal(scan.program?.choices.length,2);return scan}
const choices=['school','major','degree','gpa'];
async function normalCompare(opts,edit=()=>{}){
  const results=[];
  for(const original of [true,false]){
    const f=fixture({...opts,original});edit(f);
    const scan=await f.run();
    const before=clone(scan);delete before.program;
    const filled=await f.run('fill',{preview:scan.fields.map(x=>x.id)});
    const after=clone(filled);delete after.program;
    results.push({before,after,values:values(f),events:f.events});
  }
  same(...results);
}
async function transfer(index,reverse=false,wrapped=false){
  const f=fixture({wrapped});
  if(reverse)f.profile.education.reverse();
  const original=clone(f.profile);
  const scan=eligible(await f.run()),target=f.profile.education[index];
  assert(scan.fields.every(x=>x.status==='review'&&!x.value));
  assert(!f.events.length);
  const result=await f.apply(scan,index);
  assert.equal(result.fields.length,4);
  for(const row of result.fields){
    assert.equal(row.status,'filled');assert.equal(row.record,index);
    assert.equal(row.value,target[row.key]);assert(row.proof>0);
  }
  same(values(f),Object.fromEntries(choices.map(k=>[k,target[k]])));
  const read=await f.run();
  assert(!read.program);
  for(const row of result.fields){
    const after=read.fields.find(r=>r.id===row.id);
    assert.equal(after.proof,row.proof);assert.equal(after.record,index);assert.equal(after.status,'preserved');
  }
  same(f.profile,original);
  const undone=await f.run('undo');
  assert.equal(undone.reverted,4);assert.equal(undone.undos,0);
  assert(Object.values(values(f)).every(v=>v===''));assert.equal(f.controls.degree.selectedIndex,0);
  eligible(await f.run());
}
const negative={
  'one saved program':f=>f.profile.education.pop(),
  'three saved programs':f=>f.profile.education.push(clone(f.profile.education[0])),
  'missing start':f=>delete f.profile.education[1].startDate,
  'future start':f=>Object.assign(f.profile.education[1],{startDate:'2027-05',endDate:'2030-05'}),
  'reversed dates':f=>f.profile.education[1].startDate='2025-07',
  'invalid month':f=>f.profile.education[0].endDate='2029-13',
  'graduation conflict':f=>f.profile.expectedGraduation='2031-05',
  'stale enrollment':f=>f.profile.student=false,
  'indistinguishable programs':f=>Object.assign(f.profile.education[1],{...f.profile.education[0],gpa:'3.14'}),
  'only GPA differs among visible answers':f=>{for(const k of ['school','major','degree'])f.profile.education[1][k]=f.profile.education[0][k]},
  'GPA lacks target scale':f=>changeLabel(f,'gpa','GPA'),
  'conflicting target scale':f=>changeLabel(f,'gpa','GPA out of 5.0'),
  'one program missing scale':f=>delete f.profile.education[1].gpaScale,
  'different program scales':f=>f.profile.education[1].gpaScale='5.0',
  'inline scale conflicts':f=>f.profile.education[1].gpa='3.45/5.0',
  'above maximum':f=>f.profile.education[0].gpa='4.88',
  'weighted GPA':f=>changeLabel(f,'gpa','Weighted GPA out of 4.0'),
  'current only':f=>changeLabel(f,'school','Current school'),
  'different owner':f=>changeLabel(f,'major','Your dependent’s major'),
  'ambiguous owner heading':f=>f.legend.childNodes[0].data='Education of parent',
  'different owner outside form':f=>f.doc.body.append(new f.Element('h2',{},'Your reference')),
  'inconsistent accessible name':f=>f.controls.school.attrs['aria-label']='Parent school',
  'hidden helper':f=>f.box.append(new f.Element('span',{hidden:''},'Major GPA only')),
  'extra instruction':f=>f.box.addText('List the previous institution only.'),
  'hidden field':f=>f.controls.school.hiddenLayout=true,
  'disabled field':f=>f.controls.school.attrs.disabled='',
  'optional field':f=>delete f.controls.gpa.attrs.required,
  'body specifies a different owner':f=>f.doc.body.attrs.class='parent',
  'duplicate DOM identity':f=>f.doc.body.append(new f.Element('script',{id:'major'})),
  'unrecognized credential':f=>f.profile.education[0].major='Unknown',
  'owner mismatch':f=>f.controls.school.formOverride=new f.Element('form'),
  'indexed name':f=>f.controls.school.attrs.name='education[0][school]',
  'duplicate record':f=>f.form.append(new f.Element('fieldset')),
  'duplicate answer key':f=>f.addControl('school'),
  'preexisting text':f=>f.controls.major.value='History',
  'preexisting choice':f=>f.controls.degree.selectedIndex=1,
  'unknown blank-looking choice':f=>f.controls.degree.options[0].childNodes[0].data='Undeclared',
  'unselected list':f=>f.controls.degree.selectedIndex=-1,
  'disabled option':f=>f.controls.degree.options[2].attrs.disabled='',
  'nonexact alias':f=>f.controls.degree.options[1].childNodes[0].data="Bachelor's",
  'letter-case drift':f=>f.controls.degree.options[1].childNodes[0].data='Bachelor of SCIENCE',
  'duplicate label':f=>f.controls.degree.options[3].childNodes[0].data='Associate of Science',
  'duplicate option ID':f=>f.controls.degree.options[3].attrs.value='choice2',
  'native max length':f=>f.controls.major.attrs.maxlength='4',
  'binder mask':f=>f.controls.gpa.attrs.pattern='.*',
  'hidden frame':f=>f.doc.body.append(new f.Element('iframe')),
  'child document':f=>f.context.window.top={},
  'additional graduation question':f=>f.addControl('endDate'),
  'extra calendar':f=>f.form.append(new f.Input({type:'date'}))
};
const stale={
  'saved record reordering':f=>f.profile.education.reverse(),
  'unselected record changes':f=>f.profile.education[0].major='English',
  'identity changes':f=>f.profile.firstName='Dee',
  'degree changes':f=>f.profile.education[1].degree='Bachelor of Arts',
  'profile graduation changes':f=>f.profile.expectedGraduation='2099-12',
  'manual edit cleared':f=>{f.controls.major.emitTrusted();f.events.length=0},
  'silent page answer':f=>f.controls.major.value='Biology',
  'form replacement':f=>{const fresh=new f.Element('form');fresh.append(f.box);f.form.replaceWith(fresh)},
  'fieldset replacement':f=>{const fresh=new f.Element('fieldset');fresh.append(...f.box.children);f.box.replaceWith(fresh)},
  'identical label replacement':f=>f.labelNodes.major.replaceWith(new f.Element('label',{for:'major'},'Field of study')),
  'renamed label':f=>changeLabel(f,'major','Major'),
  'new option same text and ID':f=>f.controls.degree.options[2].replaceWith(new f.Element('option',{value:'choice2'},'Associate of Science')),
  'reordered menu':f=>f.controls.degree.childNodes.push(f.controls.degree.childNodes.splice(1,1)[0]),
  'option remapped':f=>f.controls.degree.options[2].attrs.value='new-option',
  'changed form action':f=>f.form.attrs.action='/next',
  'URL changed':f=>f.context.location.pathname='/next',
  'expired scan':f=>f.advance(120001),
  'new scan':async f=>{await f.run()},
  'cancelled':async f=>{await f.run('cancel')},
  'new frame context':f=>f.context.window.top={},
  'hidden doc':f=>f.doc.hidden=true
};
async function main(){
  for(const [i,reverse,wrapped] of [[0,false,false],[1,false,false],[0,true,true],[1,true,true]])
    await run('transfer record '+i+' reversed '+reverse+' wrapped '+wrapped,()=>transfer(i,reverse,wrapped));
  await run('concurrent degrees at the same school still require an explicit choice',async()=>{
    const f=fixture();
    Object.assign(f.profile.education[1],{endDate:'2028-04',school:f.profile.education[0].school});
    const scan=eligible(await f.run());
    const result=await f.apply(scan,1);assert.equal(result.fields.length,4);
    assert.equal(values(f).major,'Statistics');
  });
  await run('two text prompts without a GPA are eligible even when the scales differ',async()=>{
    const f=fixture({keys:['school','major'],select:false});f.profile.education[1].gpaScale='5.0';
    const final=await f.apply(eligible(await f.run()));assert.equal(final.fields.length,2);
    same(values(f),{school:'Alder College',major:'Statistics'});
  });
  await run('ordinary Fill and Undo retain separate transactions',async()=>{
    const f=fixture({contact:true});const scan=eligible(await f.run());
    const fill=eligible(await f.run('fill',{preview:scan.fields.map(r=>r.id)}));
    same(f.events,[['firstName','Ari']]);assert.equal(fill.undos,1);
    const selected=await f.apply(fill,1);assert.equal(selected.undos,2);
    const undo=await f.run('undo');assert.equal(undo.reverted,4);assert.equal(undo.undos,1);
    assert.equal(f.controls.firstName.value,'Ari');assert.equal((await f.run('undo')).reverted,1);
  });
  await run('preserve a user edit and reverse other unchanged answers',async()=>{
    const f=fixture();await f.apply(eligible(await f.run()));
    f.controls.major.value='Literature';f.controls.major.emitTrusted();
    const undo=await f.run('undo');assert.equal(undo.reverted,3);assert.equal(values(f).major,'Literature');
  });
  await run('trusted repeated input blocks Undo even for the same value',async()=>{
    const f=fixture();await f.apply(eligible(await f.run()));
    f.controls.major.emitTrusted();
    assert.equal((await f.run('undo')).reverted,3);assert.equal(values(f).major,'Statistics');
  });
  await run('no Undo through replaced labels or options',async()=>{
    const f=fixture();await f.apply(eligible(await f.run()));
    stale['identical label replacement'](f);stale['new option same text and ID'](f);
    const read=await f.run();
    assert(!read.fields.find(r=>r.key==='major').proof);assert(!read.fields.find(r=>r.key==='degree').proof);
    const undo=await f.run('undo');assert.equal(undo.reverted,2);
    assert.equal(values(f).major,'Statistics');assert.equal(values(f).degree,'Associate of Science');
  });
  await run('no offer for '+Object.keys(negative).length+' unsupported or ambiguous inputs',async()=>{
    for(const [name,edit] of Object.entries(negative)){
      const f=fixture();edit(f);const scan=await f.run();assert(!scan.program,name);
      const attempt=await f.run('program',{programIndex:0,programSerial:1});
      assert(!attempt.fields.length,name);assert(!f.events.length,name);
    }
  });
  await run('stale choice rejected for '+Object.keys(stale).length+' scan, owner or profile changes',async()=>{
    for(const [name,edit] of Object.entries(stale)){
      const f=fixture(),scan=eligible(await f.run());await edit(f);
      const attempt=await f.apply(scan);assert(attempt.cancelled,name);assert(!f.events.length,name);
    }
  });
  await run('one-use ticket rejects invalid indices and replay',async()=>{
    for(const index of [-1,2,'1',true,null]){
      const f=fixture(),scan=eligible(await f.run());assert((await f.apply(scan,index)).cancelled);
      assert((await f.apply(scan,1)).cancelled);assert(!f.events.length);
    }
    const f=fixture(),scan=eligible(await f.run());assert.equal((await f.apply(scan)).fields.length,4);
    assert((await f.apply(scan)).cancelled);assert.equal(f.events.length,4);
  });
  await run('focus-time owner changes prevent every write',async()=>{
    for(const edit of [stale['form replacement'],stale['fieldset replacement'],stale['identical label replacement'],
      stale['new option same text and ID'],negative['different owner'],negative['additional graduation question']]){
      const f=fixture(),scan=eligible(await f.run());f.controls.school.onFocus=()=>edit(f);
      const result=await f.apply(scan);assert(result.cancelled);assert(!f.events.length);
    }
  });
  await run('dependent page update interrupts the batch and preserves earlier Undo',async()=>{
    const f=fixture(),scan=eligible(await f.run());f.controls.school.onBlur=()=>{f.controls.major.value='From page'};
    const failed=await f.apply(scan);assert(failed.cancelled);assert(!failed.fields.length);
    same(f.events,[['school','Alder College']]);assert.equal(failed.undos,1);
    assert.equal((await f.run('undo')).reverted,1);assert.equal(f.controls.major.value,'From page');
  });
  await run('interruption blocks further writes and prevents a success receipt',async()=>{
    for(const type of ['pointerdown','submit']){
      const f=fixture(),scan=eligible(await f.run());
      const event=new f.FakeEvent(type,{isTrusted:true});
      f.controls.school.onBlur=()=>f.context.window.dispatchEvent(event);
      const failed=await f.apply(scan);
      assert(failed.cancelled);assert(!failed.fields.length);assert.equal(failed.undos,1);
      assert.equal(failed[type==='submit'?'blockedSubmission':'interrupted'],true);
      if(type==='submit')assert(event.defaultPrevented);
      assert.equal((await f.run('undo')).reverted,1);
    }
  });
  await run('ordinary current and indexed questions still have their own owners',async()=>{
    for(const current of [true,false]){
      const f=fixture({keys:['school','major'],labels:current?{school:'Current school',major:'Current major'}:{}});
      f.profile.education.reverse();
      if(!current)for(const [key,node] of Object.entries(f.controls))node.attrs.name='education[0]['+key+']';
      const scan=await f.run();assert(!scan.program);
      const fill=await f.run('fill',{preview:scan.fields.map(r=>r.id)});
      const row=current?1:0;
      assert(fill.fields.every(r=>r.status==='filled'&&r.record===row));
      assert.equal(values(f).major,f.profile.education[row].major);
    }
  });
  await run('regular current-program, indexed, graduation and mixed resolutions match the unpatched engine',async()=>{
    await normalCompare({keys:['school','major'],labels:{school:'Current school',major:'Current major'}});
    await normalCompare({keys:['school','major','degree']},f=>{
      for(const [key,node] of Object.entries(f.controls))node.attrs.name='education[0]['+key+']';
    });
    await normalCompare({keys:['endDate'],labels:{endDate:'Expected graduation date (MM/YYYY)'}});
    await normalCompare({keys:['school','major','endDate']});
    await normalCompare({},f=>f.controls.school.value='Alder College');
    await normalCompare({contact:true});
  });
  await run('panel choices, proof retention and worker binding',panelWorker);
  console.log(count+' groups passed. Synthetic controls only.');
}
async function panelWorker(){
  const f=fixture(),options=[];
  const chrome={sidePanel:{setPanelBehavior:async()=>{}},storage:{local:{setAccessLevel:async()=>{}}},
    runtime:{onMessage:{addListener(){}}},tabs:{get:async()=>({active:true,url:f.context.location.href})},
    scripting:{executeScript:async req=>{
      if(req.files)return [{documentId:'synthetic',frameId:0}];
      const [p,o]=req.args;options.push(o);
      return [{documentId:'synthetic',frameId:0,result:await f.context.fieldwork.run(p,o)}];
    }}};
  const worker=vm.createContext({chrome,console,URL,crypto:require('node:crypto').webcrypto});
  vm.runInContext(patched['worker.js'],worker);
  const send=(mode,opts={})=>worker.fieldworkRun(1,clone(f.profile),{mode,targetURL:f.context.location.href,...opts});
  f.profile.education[0].school='College <Larch> & Bay';
  const data=await send('scan');
  assert.equal(data.program.documentId,'synthetic');
  const p=patched['panel.js'];
  const pick=(start,end)=>p.slice(p.indexOf(start),p.indexOf(end,p.indexOf(start)));
  const sel=[{value:'0',checked:false},{value:'1',checked:false}];
  const button={disabled:true},card={isConnected:true,querySelector:()=>button,querySelectorAll:()=>sel,contains:x=>sel.includes(x)};
  for(const el of sel){el.closest=()=>card;el.matches=()=>true}
  const field={data,profile:f.profile,card,sel,dirty:false,guiding:false,route:'app',busy:false,filter:'pending',
    document:{addEventListener:(type,fn)=>{field[type]=fn}}};
  vm.createContext(field);
  vm.runInContext([pick('const esc=', 'const icons=').split('\n')[0],pick('const snapshot=', 'const identityFields='),
    pick('function btn(', 'function foot('),pick('function completeRead(', 'async function operate('),
    pick('let programView=null;', 'function reviewCards('),
    'programView=programGroup(data.fields);programView.card=card;globalThis.html=programMarkup(programView);'].join('\n'),field);
  assert.match(field.html,/College &lt;Larch&gt; &amp; Bay/);assert(!field.html.includes('<Larch>'));
  assert.equal((field.html.match(/type="radio"/g)||[]).length,2);assert(!field.html.includes('checked'));
  assert.match(field.html,/disabled/);
  sel[1].checked=true;field.change({target:sel[1],isTrusted:false});assert(button.disabled);assert.equal(field.programAction(card),undefined);
  field.change({target:sel[1],isTrusted:true});assert(!button.disabled);const action=field.programAction(card);
  assert.equal(action.index,1);assert.equal(field.programAction(card),undefined);
  await assert.rejects(send('program',{programSerial:data.program.serial,programIndex:1}),/fresh preview/);
  const result=await send('program',{programSerial:data.program.serial,programIndex:1,documentId:'synthetic',value:'injected'});
  assert(!Object.hasOwn(options.at(-1),'value'));
  const scan=await send('scan');assert(field.verifiedProgram(action,result,scan));
  assert.equal(scan.undos,1);assert.equal(scan.undoHead,result.undoHead);
  const modified=clone(scan);modified.fields[0].proof++;assert(!field.verifiedProgram(action,result,modified));
  const altered=clone(result);altered.fields[0].value='changed';assert(!field.verifiedProgram(action,altered,scan));
  const hidden=clone(scan);hidden.frames=2;assert(!field.verifiedProgram(action,result,hidden));
  const undone=await send('undo',{undoHead:scan.undoHead});assert.equal(undone.reverted,4);
}
main().catch(e=>{console.error(e);process.exitCode=1});
