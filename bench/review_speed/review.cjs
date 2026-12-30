'use strict';
// Research-only state machine, used with fixture.cjs. Only a confirmed
// packet crosses the modelled panel boundary. There is no storage.
class Draft {
  #answers = new Map();
  #held = new Set();
  #closed = false;
  #index = 0;
  #generation;
  #rows;
  constructor({generation,rows}){
    this.#generation=generation;
    this.#rows=rows;
  }
  get position(){return this.#index}
  get values(){return this.#rows.map(r=>this.#answers.get(r.id))}
  close(){this.#answers.clear();this.#held.clear();this.#closed=true}
  up(e){if(e.isTrusted)this.#held.delete(e.key.toLowerCase())}
  down(e){
    if(this.#closed||!e.isTrusted||!e.focused||!e.visible||e.defaultPrevented||e.repeat||e.isComposing||
       e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
    const key=e.key.toLowerCase();
    if(key==='escape'){this.close();return}
    if(this.#held.size)return;
    this.#held.add(key);
    if(key==='backspace'){
      if(this.#index)this.#answers.delete(this.#rows[--this.#index].id);
      return;
    }
    const r=this.#rows[this.#index];
    if(r&&['y','n',' '].includes(key)){
      this.#answers.set(r.id,key===' '?'Skip':key==='y'?'Yes':'No');
      this.#index++;
    }else if(!r&&key==='enter'){
      const items=this.#rows.map(({id})=>({id,value:this.#answers.get(id)}));
      this.close();
      if(items.some(x=>x.value!=='Skip'))return {mode:'lab',generation:this.#generation,items};
    }
  }
}
function attach(m){
  const {api,ctx,doc}=m;
  const tag=e=>e?api.id(e):null;
  const order=rows=>rows.every((r,i)=>!i||rows[i-1].e.compareDocumentPosition(r.e)===4);
  const pause=ms=>new Promise(resolve=>ctx.setTimeout(resolve,ms));
  // Re-read peer membership and order, never evaluate cached items by index.
  function inspect(e,kind){
    let peers;
    if(kind==='toggle')peers=Array.from(e.parentElement.querySelectorAll('button[type=button][data-option][aria-pressed]'));
    if(kind==='radio')peers=Array.from(e.getRootNode().querySelectorAll('input[type=radio][name="'+ctx.CSS.escape(e.name)+'"]'));
    const f=api.describe(e,peers,true);
    f.options=api.list(f);
    f.signature=api.signature(f,f.options);
    if(f.kind!==kind||!api.quickChoice(f)||!api.connected(f))return;
    if(peers?.some(p=>!api.visible(p)||p.form!==e.form))return;
    const controls=f.kind==='select'?[e,...e.options]:peers;
    if(controls.some(n=>['title','aria-description','aria-describedby'].some(k=>n.getAttribute(k))))return;
    if(f.kind==='toggle'&&f.options.some(o=>o.label.toLowerCase()!==o.value))return;
    return f;
  }
  const key=f=>JSON.stringify([ctx.location.href,f.id,api.viewKey(f),f.signature,tag(f.e.parentElement),
    tag(f.e.parentElement?.parentElement),(f.kind==='select'?[...f.e.options]:f.peers).map(n=>
      [tag(n),tag(n.parentElement),n.name,n.type,n.value,n.label,n.required,n.getAttribute('aria-label')])]);
  function group(fields){
    const entries=[];
    for(const row of fields){
      if(!['select','radio','toggle'].includes(row.kind)||row.before||!api.quickChoice(row))continue;
      if(!ctx.directQuestion({...row,documentId:'mock',quickChoice:true,status:'review'}))continue;
      const f=inspect(row.e,row.kind);
      if(!f)return [];
      entries.push({id:f.id,e:f.e,label:f.label,kind:f.kind,key:key(f)});
    }
    if(entries.length<2||entries.length>8||!order(entries)||
       entries.some(r=>r.e.form!==entries[0].e.form||r.e.getRootNode()!==entries[0].e.getRootNode())||
       new Set(entries.map(r=>ctx.FWPolicy.norm(r.label))).size!==entries.length)return [];
    return entries;
  }
  let generation=0,active=[];
  m.onInventory=(mode,fields)=>{
    if(mode==='scan'){
      generation++;
      active=group(fields);
    }else if(mode!=='lab')active=[];
  };
  m.open=async()=>{
    await m.run({mode:'scan'});
    if(active.length<2)return null;
    const rows=Object.freeze(active.map(({id,label})=>Object.freeze({id,label})));
    return new Draft({generation,rows});
  };
  function live(plan,done){
    return !doc.hidden&&order(plan)&&plan.every(item=>{
      const f=inspect(item.e,item.kind);
      if(!f||key(f)!==item.key)return false;
      const prior=done.get(item.id);
      return prior?!api.validate(prior)&&api.validPeers(f,f.options):api.read(f)==='';
    });
  }
  m.perform=async (first,token,batch,o)=>{
    const plan=active,done=new Map();
    active=[]; // Every attempt consumes the draft, including a failed preflight.
    const fail=()=>({fields:[],cancelled:true});
    if(o.generation!==generation||plan.length<2||!Array.isArray(o.items)||o.items.length!==plan.length||
       !o.items.every((item,i)=>item.id===plan[i].id&&['Yes','No','Skip'].includes(item.value)))return fail();
    const current=group(first);
    if(current.length!==plan.length||!plan.every((p,i)=>p.key===current[i].key))return fail();
    const requested=o.items.filter(x=>x.value!=='Skip');
    if(!requested.length)return fail();
    const guard=()=>!token.cancelled&&ctx.location.href===token.url&&live(plan,done);
    let stop=false;
    for(const {id,value} of requested){
      if(!guard()){stop=true;break}
      const f=first.find(x=>x.id===id);
      const match=api.choose(f.options,value,'');
      if(!match){stop=true;break}
      Object.assign(f,{decision:true,source:'confirmed',match,value:match.label,
        oldIndex:f.e.selectedIndex,labGuard:guard});
      const written=await api.write(f,token);
      delete f.labGuard;
      if(!written){stop=true;break}
      api.remember(f,batch);
      done.set(id,f);
      if(!guard()){stop=true;break}
      if(done.size!==requested.length)await pause(0);
    }
    if(done.size&&!token.cancelled)await pause(270);
    if(stop||!guard()||done.size!==requested.length)return fail();
    return {fields:[...done.values()].map(f=>api.info(f,'filled','Confirmed by you')),plan};
  };
  m.commit=async packet=>{
    const result=await m.run(packet);
    if(result.cancelled||result.interrupted||result.blockedSubmission||!result.fields.length)return false;
    m.between?.();
    const final=await m.run({mode:'scan'});
    if(doc.hidden||final.cancelled||final.blocked?.length)return false;
    const byId=new Map(result.fields.map(f=>[f.id,f]));
    return order(result.plan)&&result.plan.every(p=>{
      const f=inspect(p.e,p.kind);
      if(!f||p.key!==key(f))return false;
      const row=byId.get(p.id);
      if(!row)return api.read(f)==='';
      const same=final.fields.filter(x=>x.id===p.id);
      return same.length===1&&same[0].status==='preserved'&&same[0].label===p.label&&
        row.source==='confirmed'&&row.proof>0&&row.proof===same[0].proof&&
        packet.items.find(x=>x.id===p.id)?.value.toLowerCase()===row.value.toLowerCase();
    });
  };
  return m;
}
module.exports={attach};
