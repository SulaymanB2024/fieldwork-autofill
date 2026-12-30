'use strict';
// Offline decision prototype. There is no storage, DOM, browser or network adapter.
// Snapshot and receipt fields are a contract for a hypothetical trusted adapter.
for (const source of ['policy','academic','student','learning','intelligence'])
  require('../../extension/' + source + '.js');
const {FWPolicy:P, FWAcademic:A, FWStudent:S, FWLearn:L, FWIntelligence:M}=globalThis;
const DAY=86400000, LIFE=30*DAY, TTL=60000;
const labels = ['showcase','gallery','work examples','professional profile',
  'networking profile','developer profile','code profile','personal page'];
const topics=new Map(labels.map((label,i)=>[label,i]));
const defaults=['portfolio','portfolio','portfolio','linkedin','linkedin','github','github','website'];
const keys=Object.freeze(['website','portfolio','linkedin','github']);
const positive=x=>Number.isSafeInteger(x)&&x>0;
const identifier=x=>typeof x==='string'&&/^[a-zA-Z0-9_-]{1,90}$/.test(x);
const closed=(x,list)=>x&&typeof x==='object'&&Object.keys(x).length===list.length&&
  list.every(k=>Object.hasOwn(x,k));
function topic(label) {
  if(typeof label!=='string'||label.length>90||!/^[A-Za-z ]+$/.test(label))return;
  const m=/^(?:(?:please )?(?:share|provide|enter) )?(?:(?:link|url) to )?(?:your )?([a-z ]+?)(?: link| url)?$/.exec(label.toLowerCase());
  if(m)return topics.get(m[1]);
}
function eligibleURL(raw) {
  if(typeof raw!=='string'||!/^https:\/\/[a-z0-9.-]+(?:\/[A-Za-z0-9._~/-]*)?$/.test(raw)||raw.length>180)return false;
  try {
    const u=new URL(raw);
    return u.hostname.includes('.') && !u.hostname.endsWith('.') &&
      (u.href===raw||u.href===raw+'/');
  }catch{return false}
}
// A verified per-tenant object and frozen profile revision are interned by the
// trusted caller. The site parser is a second check, never the tenant authority.
function scopeOK(owner,p){
  return closed(owner,['scope','token','confirmed'])&&Object.isFrozen(owner)&&
    owner.confirmed===true&&positive(owner.token)&&typeof owner.scope==='string'&&
    owner.scope.startsWith('https://')&&L.site(owner.scope)===owner.scope&&
    p&&Object.isFrozen(p)&&positive(p.revision);
}
const required=['active','complete','connected','visible','blank','untouched',
  'single','applicant','contextChecked','top','unique','native','sameOwner','enabled'];
const fields=['url','documentId','id','tab','frame','scan','draftToken','signature','label',
  'kind','section','group','hint','description','placeholder','autocomplete','policy',
  'status','source','before','value','options','maxLength','flags'];
function screen(s,p,owner) {
  if(!scopeOK(owner,p)||!closed(s,fields)||!closed(s.flags,required)||
    !required.every(k=>s.flags[k]===true)||!identifier(s.documentId)||!identifier(s.id)||
    !identifier(s.signature)||![s.tab,s.scan,s.draftToken].every(positive)||s.frame!==0||
    typeof s.url!=='string'||s.url.length>500||L.site(s.url)!==owner.scope||
    s.kind!=='url'||s.policy!=='unknown'||s.status!=='review'||s.source!=='profile'||
    s.before!==''||s.value!==''||!Array.isArray(s.options)||s.options.length||
    !['Your links','Online profiles','Links'].includes(s.section)||
    !['','Your links','Links'].includes(s.group)||s.hint!==''||s.description!==''||
    !['','https://'].includes(s.placeholder)||!['','url'].includes(s.autocomplete)||
    !(s.maxLength===-1||positive(s.maxLength)))return null;
  const code=topic(s.label);
  if(code===undefined)return null;
  const f={...s,scope:owner.scope,semantic:P.norm(s.label)};
  f.memoryId=JSON.stringify([f.scope,f.semantic,f.group,f.kind,[]]);
  const base=P.classify(f);
  const policy=base.differentOwner?base:S.inspect(f)||A.classify(f,base)||base;
  if(policy.policy!=='unknown'||policy.key||!L.contextOK(f))return null;
  f.learnable=L.plan(f,p,[],0).opts;
  f.features=M.features(f);
  if(!f.features)return null;
  const opts=keys.filter(k=>Object.hasOwn(p,k)&&eligibleURL(p[k])&&
    f.learnable.includes(k)&&(s.maxLength<0||s.maxLength>=p[k].length));
  if(opts.length<2||!opts.includes(defaults[code])||
    new Set(opts.map(k=>new URL(p[k]).href)).size!==opts.length)return null;
  return {code,base:defaults[code],opts,f};
}
function verified(proof,s,key,p) {
  if(!proof||proof.complete!==true||proof.frames!==1||proof.unique!==true||
    proof.settled!==true||proof.valid!==true||proof.unchanged!==true)return false;
  const {confirmed:x,preserved:y}=proof;
  return x?.source==='confirmed'&&x.status==='filled'&&y?.status==='preserved'&&
    positive(x.proof)&&x.proof===y.proof&&x.value===p[key]&&y.value===p[key]&&
    [x,y].every(row=>['documentId','id','frame','tab','draftToken','label','signature','url'].every(k=>row[k]===s[k]));
}
const first=(opts,key)=>[key,...opts.filter(k=>k!==key)];
// At most eight records. No raw prompts, URLs, typed answers or page IDs in
// learned state. The single preview below is transient and never serialised.
function create(owner,p,{neutral=false}={}) {
  if(!scopeOK(owner,p))throw Error('Missing trusted scope or frozen profile revision');
  const entries=new Map();
  let active=true, clock=0, preview=null, pending=null;
  function clear(){preview=pending=null}
  function destroy(){entries.clear();clear();active=false}
  function tick(now){
    if(!Number.isSafeInteger(now)||now<clock){destroy();return false}
    clock=now;
    for(const [code,x] of entries)if(x.until<=now){entries.delete(code);clear()}
    if((preview&&now-preview.at>TTL)||(pending&&now-pending.at>TTL))clear();
    return active;
  }
  function read(ctx,now){
    if(!tick(now))return null;
    if(ctx?.owner!==owner||ctx?.profile!==p){destroy();return null}
    return screen(ctx.snapshot,p,owner);
  }
  function inspect(ctx,now){
    clear();
    const q=read(ctx,now);
    if(!q)return null;
    const old=entries.get(q.code);
    const blocked=old?.blocked||!!(old&&!q.opts.includes(old.key));
    const top=blocked?null:old?.key||(neutral?null:q.base);
    const view=Object.freeze({keys:Object.freeze(top?first(q.opts,top):q.opts),
      top,source:!top?'unranked':old?'approved':'rule',canTeach:!old});
    preview={view,at:now,snapshot:structuredClone(ctx.snapshot)};
    return view;
  }
  function select(view,ctx,now,key,click,approve=false){
    const q=read(ctx,now),ticket=preview;
    clear();
    if(!q||!ticket||ticket.view!==view||click!==true||!view.keys.includes(key)||
      JSON.stringify(ctx.snapshot)!==JSON.stringify(ticket.snapshot))return null;
    // Reject the old recommendation as soon as the user chooses another
    // answer. Even failed readback must never revive a contradicted hint.
    if(view.source==='approved'&&view.top!==key)entries.set(q.code,{blocked:true,until:now+LIFE});
    // Only an explicit alternative can teach. A click on a proposal never
    // reinforces it. Return a profile key, never an answer or page operation.
    const action=Object.freeze({key});
    pending={action,at:now,snapshot:ticket.snapshot,code:q.code,
      teach:approve===true&&view.canTeach&&key!==view.top};
    return action;
  }
  function settle(action,ctx,now,proof){
    const q=read(ctx,now),t=pending;
    clear();
    if(!t||!q||t.action!==action||JSON.stringify(ctx.snapshot)!==JSON.stringify(t.snapshot)||
      !verified(proof,t.snapshot,action.key,p))return false;
    if(t.teach)entries.set(t.code,{key:action.key,until:now+LIFE});
    return true;
  }
  // Adapter must call on undo, edit or explicit dismissal. Disabling
  // or replacing a profile destroys the whole instance, including previews.
  function veto(label,now){
    clear();
    if(!tick(now))return;
    const code=topic(label);
    if(code===undefined){destroy();return}
    entries.set(code,{blocked:true,until:now+LIFE});
  }
  function forget(label,now){
    clear();
    if(!tick(now))return;
    const code=topic(label);
    if(code===undefined){destroy();return}
    entries.delete(code);
  }
  function learned(now){
    return tick(now)?Array.from(entries,([code,row])=>({code,...row})):[];
  }
  return Object.freeze({inspect,select,settle,clear,destroy,veto,forget,learned});
}
module.exports={screen,create,keys,DAY,LIFE,TTL};
