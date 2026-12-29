'use strict';
const assert=require('node:assert/strict');
const {ordinary,session}=require('./program.cjs');
const {profile:full,time,schedule}=require('./fixtures.cjs');
const strategies=['two programs','current only','current rule','one click per field','pick program','current rule + pick'];
function compare(apps=schedule(),{manual=2,extraReview=0}={}){
  const p1={...full,education:[full.education[0]]};
  const now=new Date(time);
  const rows={};
  for(const name of strategies){
    const profile=name==='current only'?p1:full;
    const tally={fills:apps.length,manualFields:0,selections:0,extraReview:0,avoidedWrong:0,
      unavailable:0,fields:0,ordinary:0,rule:0,bound:0};
    for(const groups of apps)for(const {g,record} of groups){
      const plan=session();
      const view=plan.preview(g,profile,time);
      const results=g.fields.map(f=>ordinary(f,profile,now));
      const intended=full.education[record];
      const allCurrent=g.fields.every(f=>/^Current /.test(f.label));
      const picked=name==='pick program'||name==='current rule + pick';
      const useRule=!!view&&name.includes('current rule')&&allCurrent&&view.items.length===1;
      let selected=null;
      if(view&&useRule){
        selected=view.items[0];
      }else if(view&&(picked||name==='one click per field')){
        // The student actively chooses the target program for this section.
        assert(plan.select(view,record,true));
        selected=plan.fill(g,profile,time+1500,true);
        assert(selected);
        tally.selections+=picked?1:g.fields.length;
        tally.extraReview+=extraReview;
      }
      for(const [i,f] of g.fields.entries()){
        const expected=intended[f.savedKey];
        assert(expected);
        tally.fields++;
        if(selected){
          const a=selected.answers.find(x=>x.id===f.id);
          assert.equal(a?.display,expected);
          if(f.kind==='select')assert.equal(f.options.find(o=>o.value===a.value)?.label,expected);
          else assert.equal(a.value,expected);
          if(useRule)tally.rule++;else tally.bound++;
        }else if(results[i]?.display===expected)tally.ordinary++;
        else{
          // Optimistic for the workaround. A student notices unsuitable
          // previews before Fill and supplies the right facts first.
          tally.manualFields++;
          if(results[i]?.display)tally.avoidedWrong++;
          if(!view)tally.unavailable++;
        }
      }
    }
    assert.equal(tally.ordinary+tally.bound+tally.rule+tally.manualFields,tally.fields);
    rows[name]={...tally,gestures:tally.fills+tally.selections+tally.extraReview+manual*tally.manualFields};
  }
  return rows;
}
function scenarios(){
  const apps=schedule(),normal=compare(apps);
  const conditions=Object.fromEntries([
    ['standard',normal],
    ['one gesture per manual field',compare(apps,{manual:1})],
    ['extra review for every group',compare(apps,{extraReview:1})],
    ['one grouped application only',compare(apps.map((app,i)=>i===3?app:[]))],
    ['no prior program requested',compare(apps.map(groups=>groups.some(x=>x.record===1)?[]:groups))],
    ['no groups',compare(apps.map(()=>[]))]
  ].map(([scenario,items])=>[scenario,Object.fromEntries(strategies.map(k=>[k,items[k].gestures]))]));
  const g=normal['pick program'].gestures;
  return {normal,conditions,correctedBefore:g+1,correctedAfterWithNativeUndo:g+3};
}
if(require.main===module){
  const result=scenarios();
  if(process.argv.includes('--json'))process.stdout.write(JSON.stringify(result));
  else{
    console.log('Authored action model. One Fill on each application. No browser or student timing.');
    console.table(result.normal);console.table(result.conditions);
    console.log('One corrected program selection before Fill',result.correctedBefore);
    console.log('One correction after Fill, assuming successful Undo, reselect and Fill',result.correctedAfterWithNativeUndo);
  }
}
module.exports={compare,strategies};
