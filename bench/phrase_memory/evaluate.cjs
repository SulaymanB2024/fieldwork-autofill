'use strict';
// Test first, reveal the synthetic intended choice second, then update.
// No future profile choices, labels or frequencies enter any decision.
const assert=require('node:assert/strict');
const {screen,create,keys,DAY}=require('./vocabulary.cjs');
const {receipt,streams,schedule,shifted,ordinary,words}=require('./synthetic.cjs');
const {FWLearn:L,FWIntelligence:M}=globalThis;
const rank=(keys,k)=>k?[k,...keys.filter(x=>x!==k)]:[...keys];
const counters=()=>({visits:0,actions:0,teaching:0,expansions:0,hits:0,misses:0,abstained:0,
  learnedHits:0,learnedMisses:0,inspected:0,shown:0});
function proposed(mode,ctx,now,mem,q){
  const {profile:p}=ctx;
  const learned=['adaptive','adaptiveOpen','pinned'].includes(mode);
  const open=['open','ruleOpen','adaptiveOpen'].includes(mode);
  const panel=['exact','weighted','auto','noSave'].includes(mode);
  const weighted=mode==='weighted'||mode==='weightedRank';
  let top=null,source='',save=false,view,plan={};
  if(learned){
    view=mem.vocab.inspect(ctx,now);
    assert(view);
    top=view.top;source=view.source;
  } else if(mode==='rule'||mode==='ruleOpen'){
    top=q.base;source='rule';
  } else if(mode!=='open'&&mode!=='noSave'){
    const f=q.f;
    plan=L.plan(f,p,mem.items,now);
    if(plan.link){
      top=plan.link;source=plan.verified?'auto':'exact';
    }else if(weighted){
      const hit=M.fit(mem.items,p,now).predict(f);
      if(hit){top=hit.key;source='weighted'}
    }
    if(!panel&&!top){top=q.base;source='rule'}
  }
  // Freeze the offered order before the evaluator reveals the target.
  const offered=Object.freeze(rank(q.opts,top));
  return function reveal(goal,stats){
    assert(offered.includes(goal));
    const hit=goal===top, index=offered.indexOf(goal)+1;
    stats.visits++;
    stats[!top?'abstained':hit?'hits':'misses']++;
    if(['approved','weighted','exact','auto'].includes(source))
      stats[hit?'learnedHits':'learnedMisses']++;
    if(panel){
      // Optimistic for today's panel. Saved is 1 click, suggest + confirm is
      // 2 clicks, manual is details + open select + choose key + confirm.
      // Existing automatic mode costs zero marginal clicks once active.
      assert(!(source==='auto'&&!hit),'Inconsistent exact automatic target');
      const a=hit?({auto:0,exact:1,weighted:2})[source]:4;
      stats.actions+=a;
      save=mode!=='noSave'&&(!hit||mode==='auto'&&source!=='auto');
      if(save){
        const effort=(source==='exact'?0:1)+(mode==='auto'?1:0);
        stats.teaching+=effort;stats.actions+=effort;
      }
    }else{
      // One explicit "Fill [full URL]" click. With no rank, all alternatives
      // are visible. If collapsed and the first is wrong, expand once.
      const expand=Number(!open&&!!top&&!hit);
      stats.actions+=1+expand;stats.expansions+=expand;
      stats.inspected+=index;
      stats.shown+=open||!top||expand?offered.length:1;
      if(learned){
        // One opt-in for a manual alternative, or for a cold, unranked pin.
        const teach=view.canTeach&&!hit;
        const action=mem.vocab.select(view,ctx,now+1,goal,true,teach);
        assert.equal(action?.key,goal);
        assert(mem.vocab.settle(action,ctx,now+2,receipt(ctx,goal)));
        if(teach){stats.actions++;stats.teaching++}
      }else if(['exactRank','weightedRank'].includes(mode)){
        save=!hit;
        if(save){stats.actions++;stats.teaching++}
      }
    }
    if(save){
      // Same-tenant partition even for the optional weighted comparator.
      // Successful explicit alternatives only. Never train from a suggestion.
      const f=q.f, prior=mem.items.find(x=>x.id===f.memoryId);
      const next=L.vote(f,p[goal],goal,mode==='auto',prior,now+2);
      const entry=weighted?M.teach(next,f,p,prior,now+2):next;
      if(weighted)assert(entry.ml);
      mem.items=[entry,...mem.items.filter(x=>x.id!==f.memoryId)].slice(0,100);
    }
  };
}
const modes=['noSave','exact','auto','weighted','exactRank','weightedRank','rule','adaptive','open','ruleOpen','adaptiveOpen','pinned'];
function evaluate(rows){
  const states=new Map();
  const results=Object.fromEntries(modes.map(m=>[m,counters()]));
  for(const row of rows){
    const {ctx,now}=row,{owner,profile}=ctx;
    const q=screen(ctx.snapshot,profile,owner);
    assert(q,'Unexpected ineligible positive');
    if(!states.has(owner))states.set(owner,new Map());
    const scope=states.get(owner);
    const locked=modes.map(m=>{
      if(!scope.has(m))scope.set(m,{items:[],vocab:create(owner,profile,{neutral:m==='pinned'})});
      return proposed(m,ctx,now,scope.get(m),q);
    });
    for(const [i,reveal] of locked.entries())reveal(row.goal,results[modes[i]]);
  }
  for(const [mode,r] of Object.entries(results)){
    assert.equal(r.visits,r.hits+r.misses+r.abstained);
    if(['noSave','exact','auto','weighted'].includes(mode)){
      delete r.inspected;delete r.shown;delete r.expansions;
    }else assert.equal(r.actions,r.visits+r.teaching+r.expansions);
  }
  return results;
}
function run(){
  const cases=Object.fromEntries(Object.entries(streams()).map(([name,rows])=>[name,evaluate(rows)]));
  const byTopic=words.map((word,i)=>{
    const trial=fn=>evaluate(schedule(8,fn,1,8,DAY,[i]));
    return {word,ordinary:trial(ordinary),shifted:trial(shifted)};
  });
  // Stable preference break-even. The "open" arm uses fixed profile order.
  const horizon=Array.from({length:8},(_,i)=>{
    const r=evaluate(schedule(i+1,shifted));
    return {visits:i+1,...Object.fromEntries(modes.map(m=>[m,r[m].actions]))};
  });
  const totals={};
  for(const kind of ['ordinary','shifted']){
    totals[kind]={};
    for(const mode of modes){
      const sum={};
      for(const trial of byTopic)
        for(const [name,value] of Object.entries(trial[kind][mode]))sum[name]=(sum[name]||0)+value;
      totals[kind][mode]=sum;
    }
  }
  return {cases,byTopic,totals,horizon};
}
if(require.main===module){
  const output=run();
  if(process.argv.includes('--json'))console.log(JSON.stringify(output,null,2));
  else if(process.argv.includes('--csv')){
    const names=Object.keys(counters());
    console.log(['schedule','arm',...names].join(','));
    for(const [name,arms] of Object.entries({...output.cases,...output.totals}))
      for(const [arm,counts] of Object.entries(arms))
        console.log([name,arm,...names.map(k=>counts[k]??'')].join(','));
  }else{
    console.table(Object.fromEntries(Object.entries(output.cases).map(([k,r])=>
      [k,Object.fromEntries(modes.map(m=>[m,r[m].actions]))])));
    console.table(output.horizon);
    console.table(output.totals.shifted);
    console.table(Object.fromEntries(Object.entries(output.cases).map(([k,r])=>[k,r.adaptive])));
  }
}
module.exports={run,evaluate,modes};
