'use strict';
const {fixture}=require('./fixture.cjs');
const {attach}=require('./review.cjs');
const assert=require('node:assert/strict');
const press=(d,key,attrs={})=>{
  const event={key,isTrusted:true,focused:true,visible:true,...attrs};
  const packet=d.down(event);d.up(event);return packet;
};
const values=s=>Array.from(s,x=>({y:'Yes',n:'No',' ':'Skip'})[x]);
const trace=s=>values(s).map((v,i)=>[i,v]).filter(([,v])=>v!=='Skip');
function draft(d,s){
  assert.deepEqual(d.values,[undefined,undefined,undefined]);
  for(const letter of s)assert.equal(press(d,letter),undefined);
  assert.deepEqual(d.values,values(s));
  return press(d,'Enter');
}
async function baseline(s){
  const m=fixture();
  const {fields}=await m.run({mode:'scan'});
  assert.equal(fields.filter(f=>f.quickChoice).length,3);
  for(const [i,value] of trace(s)){
    const result=await m.run({mode:'decide',id:fields[i].id,value});
    assert.equal(result.fields[0].status,'filled');
    const scanned=await m.run({mode:'scan'});
    assert.equal(scanned.fields[i].proof,result.fields[0].proof);
  }
  assert.deepEqual(m.trace,trace(s));
  assert.deepEqual(m.timers,[270,270,270]);
  assert.deepEqual(m.scans,['scan','decide','scan','decide','scan','decide','scan']);
  return {postPreviewInventories:m.scans.length-1,scheduledMs:m.timers.reduce((a,b)=>a+b,0)};
}
async function stable(s){
  const m=attach(fixture()), d=await m.open(),packet=draft(d,s);
  assert.deepEqual(m.trace,[]);
  assert.deepEqual(m.scans,['scan']);
  assert.equal(await m.commit(packet),true);
  assert.deepEqual(m.trace,trace(s));
  assert.deepEqual(m.scans,['scan','lab','scan']);
  assert.deepEqual(m.timers,[...Array(trace(s).length-1).fill(0),270]);
  const report={postPreviewInventories:m.scans.length-1,scheduledMs:m.timers.reduce((a,b)=>a+b,0)};
  assert.equal(await m.commit(packet),false);
  assert.deepEqual(m.trace,trace(s));
  return report;
}
async function controls(){
  const m=attach(fixture()),d=await m.open();
  for(const attr of ['repeat','metaKey','ctrlKey','altKey','shiftKey','isComposing','defaultPrevented'])press(d,'y',{[attr]:true});
  for(const attr of ['isTrusted','focused','visible'])press(d,'y',{[attr]:false});
  assert.equal(d.position,0);
  const e={key:'y',isTrusted:true,focused:true,visible:true};
  d.down(e);d.down(e);d.down({...e,key:'n'});
  assert.equal(d.position,1);
  d.up(e);
  press(d,'y');press(d,'Backspace');press(d,'n');
  assert.equal(press(d,'Enter'),undefined);
  press(d,'y');
  assert.equal(d.position,3);
  assert.deepEqual(d.values,['Yes','No','Yes']);
  assert.equal(await m.commit(press(d,'Enter')),true);
  assert.deepEqual(m.trace,trace('yny'));
  const m2=attach(fixture()),d2=await m2.open();
  press(d2,'y');press(d2,'Escape');press(d2,'n');
  assert.deepEqual(d2.values,[undefined,undefined,undefined]);
  assert.equal(press(d2,'Enter'),undefined);
  assert.equal(draft(await m2.open(),'   '),undefined);
  assert.deepEqual(m2.trace,[]);
}
const flipQuestion=m=>{m.rows[1].prompt.innerText='Do you need visa sponsorship in the future?'};
const rekey=m=>{m.rows[2].nodes[1].attrs['data-option']='changed'};
const reorder=m=>{[m.rows[1],m.rows[2]]=[m.rows[2],m.rows[1]]};
const retitle=m=>{m.rows[0].prompt.innerText='Are you legally authorized to work in India?'};
const replace=m=>{
  const row=m.rows[2],prior=row.nodes[1];
  row.nodes[1]={...prior};prior.isConnected=false;
};
const clear=m=>{m.rows[0].select.selectedIndex=0};
const duplicate=m=>{m.rows[3].prompt.innerText=m.rows[2].prompt.innerText};
const peer=m=>{m.rows[1].nodes[1].attrs['aria-invalid']='true'};
const helpers=m=>{m.rows[2].nodes[1].attrs['aria-describedby']='new-help'};
const hide=m=>{m.doc.hidden=true};
const before={
  rename:flipQuestion, reorder, replace, rekey, duplicate, peer, helpers, hide, retitle,
  stalePreview:async m=>{await m.run({mode:'scan'})},
  changedURL:m=>{m.ctx.location.href+='?different-step'},
  answered:m=>{m.rows[0].select.selectedIndex=1},
  reorderOptions:m=>{m.rows[0].nodes.reverse()},
  reorderButtons:m=>{m.rows[2].nodes.reverse()},
  reorderRadios:m=>{m.rows[1].nodes.reverse()},
  labelsOnly:m=>{for(const n of m.rows[2].nodes)n.innerText=n.innerText==='Yes'?'No':'Yes'},
  renamedConsent:m=>{m.rows[1].prompt.innerText='Do you consent to a review of your application?'},
  newOwner:m=>{m.rows[1].nodes[1].parentElement={...m.rows[1].box}},
  title:m=>{m.rows[0].select.attrs.title='For a different office'},
  staleDuringFocus:m=>{m.focus=()=>retitle(m)},
  nextReorderedDuringFocus:m=>{m.focus=()=>reorder(m)},
  unrelatedId:(m,p)=>{p.items[1].id='other'},
  repeatedId:(m,p)=>{p.items[1].id=p.items[0].id},
  missing:(m,p)=>{p.items.pop()},
  implicit:(m,p)=>{delete p.items[1].value},
  invalid:(m,p)=>{p.items[1].value='Maybe'},
};
const afterFirst={
  rename:flipQuestion,reorder,replace,rekey,peer,helpers,hide,clear,
  changedQuestion:retitle,
  newlyAnswered:m=>{m.rows[1].nodes[1].checked=true},
  submitEvent:m=>m.handlers.submit({preventDefault(){},stopImmediatePropagation(){}}),
  userEdit:m=>m.handlers.keydown({type:'keydown',isTrusted:true,key:'a'}),
  stop:m=>m.run({mode:'cancel'}),
};
const late={rename:flipQuestion,reorder,replace,rekey,peer,helpers,hide,clear,
  flip:m=>{m.rows[0].select.selectedIndex=1},
  double:m=>{m.rows[2].nodes[1].attrs['aria-pressed']='true'},
  invalid:m=>{m.rows[0].select.validity.valid=false},
};
async function changes(){
  let count=0;
  for(const [time,variants] of Object.entries({before,afterFirst,settling:late,between:late})){
    for(const [name,change] of Object.entries(variants)){
      const m=attach(fixture()),packet=draft(await m.open(),'yny');
      if(time==='before')await change(m,packet);
      if(time==='afterFirst')m.timer=ms=>{if(ms===0)change(m)};
      if(time==='settling')m.timer=ms=>{if(ms===270)change(m)};
      if(time==='between')m.between=()=>change(m);
      const label=time+' '+name;
      assert.equal(await m.commit(packet),false,label);
      const expected=({before:'',afterFirst:'y',settling:'yny',between:'yny'})[time];
      assert.deepEqual(m.trace,trace(expected),label);
      count++;
    }
  }
  return count;
}
(async()=>{
  for(const s of ['yny','nyn']){
    const native=6+(s[2]==='n'?1:0);
    const keys=5;
    console.log(s,{current:await baseline(s),prototype:await stable(s),nativeKeys:native,
      stagedKeys:keys,minimumNativeBreakEvenMsPerKey:270/(native-keys)});
  }
  for(const s of ['yyy','nnn','ynn','nny','yyn','nyy','y n',' y ','  n'])await stable(s);
  await controls();
  console.log('Passed',await changes(),'adversarial change checks plus stable, skip, correction and input checks.');
})().catch(err=>{console.error(err);process.exitCode=1});
