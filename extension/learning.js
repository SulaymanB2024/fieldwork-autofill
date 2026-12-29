// Local, bounded supervised associations. Only human-confirmed profile references earn votes.
(()=>{
'use strict';
if(globalThis.FWLearn)return;
const keys=['firstName','lastName','preferredName','middleName','email','schoolEmail','phone','website','portfolio','linkedin','github','jobTitle','company','city','state','country','postalCode'];
const norm=s=>String(s??'').normalize('NFKC').trim().toLowerCase().replace(/\s+/g,' ');
const days=30*86400000;
// Shared application hosts can put an employer in a parameter instead of
// the path. Never include free text, posting tokens or tracking parameters.
// Missing or ambiguous tenants on a shared endpoint disable local reuse.
function site(url){
  let u;
  try{u=new URL(url)}catch{return ''}
  if(!['http:','https:'].includes(u.protocol))return '';
  const parts=u.pathname.split('/').filter(Boolean);
  const green=/(^|\.)greenhouse\.io$/.test(u.hostname),adp=/(^|\.)adp\.com$/.test(u.hostname);
  const sharedGreen=green&&(!parts.length||/^(?:embed|jobs?|application)$/i.test(parts[0]));
  const tenant=new Map();
  for(const [name,value] of u.searchParams){
    const k=name.toLowerCase();
    if(!/^(?:for|cid|ccid|client|clientid|partnerid|siteid|company|companyid|companycode|org|orgid|tenant|tenantid)$/.test(k))continue;
    if(tenant.has(k)||!/^[a-z0-9.~-][a-z0-9._~-]{0,119}$/i.test(value))return '';
    tenant.set(k,value);
  }
  if(sharedGreen&&!tenant.has('for'))return '';
  if(adp&&!['cid','ccid','client','clientid'].some(k=>tenant.has(k)))return '';
  const named=green||/(^|\.)(ashbyhq\.com|lever\.co|myworkdayjobs\.com)$/.test(u.hostname);
  let path=u.pathname;
  if(named&&parts[0]&&!/^(?:jobs?|embed|application)$/i.test(parts[0]))
    path='/'+parts.slice(0,/myworkdayjobs/.test(u.hostname)?2:1).join('/');
  return u.origin+path+(tenant.size?'?'+new URLSearchParams([...tenant].sort()):'');
}
function identity(item,f){
  return item&&item.id===f.memoryId&&item.scope===f.scope&&item.label===f.label&&item.section===(f.section||'');
}
// Guard the exact-site model as well as the optional cross-site suggestions.
// Inspect nearby context afresh, without adding it to the saved answer.
function contextOK(f,evidence){
  const e=f.e,attr=k=>e?.getAttribute?.(k);
  const tokens=[f.semantic,f.group,f.section,f.label,e?.id,e?.name,
    attr('aria-label'),attr('autocomplete'),attr('placeholder'),attr('aria-description'),attr('title')];
  for(const name of ['aria-labelledby','aria-describedby']){
    const ids=attr(name);
    if(!ids)continue;
    if(ids.length>220)return false;
    for(const id of ids.split(/\s+/).filter(Boolean)){
      const el=e.getRootNode?.().getElementById?.(id);
      if(!el||el.textContent.length>300)return false;
      tokens.push(el.textContent);
    }
  }
  for(let box=e?.parentElement,i=0;box&&box!==e.form&&i<5;i++,box=box.parentElement){
    const label=box.querySelector?.(':scope > legend,:scope > [role=heading],:scope > h2,:scope > h3,:scope > h4');
    if(label)tokens.push(label.textContent.slice(0,240));
    if(box.matches?.('fieldset,[role=group]'))tokens.push(box.getAttribute('aria-label'));
  }
  if(evidence)evidence.push(...tokens);
  const words=norm(tokens.filter(Boolean).join(' ').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/[_.:-]/g,' '));
  return !/\b(passphrase|password|verification code|otp|pin code|authentication|recovery|account number|credit card|cvv|confirmation code|attest\w*|signature|authorization|authorisation|sponsor\w*|citizenship|consent|visa|security|eligib\w*|disability|demographic|veteran|reference\w*|referrer|recruiter|supervisor|emergency|relative|manager|recommender|guarantor|colleague|guardian|third party|someone else|spouse|family member|do not|never|unavailable|availability|start date|end date|work permit|your employer|previous employer|passport|social security|tax id)\b/.test(words);
}
function eligible(f,evidence){
  return f.policy==='unknown'&&contextOK(f,evidence)&&['text','url','email','tel'].includes(f.kind)&&
    f.label.length>=3&&f.label.length<=100&&f.semantic&&f.memoryId.length<1400&&
    !/\b(work permit|name of|sponsor\w*|hiring|manager|who|other|whose|permission|spouse|relationship|referred|referrer|colleague|reference|authorization|eligible|status|signature|passport|birth|payment|bank|salary|number of|date|ssn|person|emergency|disclose|agree|parent|relative|friend|leave|why|applying|recommend|attest|dependent|previous|third|supervisor|recruiter|not|never|if|consent|gender|expire|visa|security|legal|employers)\b/i.test(f.semantic+' '+f.group+' '+(f.section||''));
}
function candidates(f,p){
  if(!eligible(f))return [];
  return keys.filter(k=>typeof p[k]==='string'&&p[k].trim()&&p[k].length<301&&
    (f.kind==='text'||f.kind==='email'&&['email','schoolEmail'].includes(k)||f.kind==='tel'&&k==='phone'||
     f.kind==='url'&&['website','portfolio','github','linkedin'].includes(k)));
}
function evidence(item,now){
  if(!item||!Array.isArray(item.confirmedOn)||item.confirmedOn.length>6||item.expires<=now)return [];
  const until=item.confirmedUntil||item.confirmedOn.map(()=>item.expires);
  if(!Array.isArray(until)||until.length!==item.confirmedOn.length)return [];
  const unique=new Map();
  item.confirmedOn.forEach((id,i)=>{
    if(typeof id==='string'&&id&&Number.isFinite(until[i])&&until[i]>now&&until[i]<=item.expires)unique.set(id,until[i]);
  });
  return [...unique];
}
function plan(f,p,memory,now=Date.now()){
  const opts=candidates(f,p);
  const item=memory.find(x=>x.id===f.memoryId&&x.expires>now);
  if(!identity(item,f)||!contextOK(f))return {opts};
  if(!item.link)return {opts,suggestion:item.value};
  const key=item.link;
  if(!opts.includes(key))return {opts};
  const value=String(p[key]);
  const votes=evidence(item,now).length;
  const verified=votes>=2&&item.auto===true&&item.value===value&&item.conflicts===0;
  return {opts,link:key,suggestion:value,verified,votes};
}
function vote(f,value,link,auto,prior,now=Date.now()){
  const base={id:f.memoryId,scope:f.scope,label:f.label,section:f.section||'',value,expires:now+days};
  if(!link||!f.learnable?.includes(link))return base;
  const same=identity(prior,f)&&prior.link===link&&prior.value===value&&prior.expires>now;
  const conflicts=prior?.link&&!same?1:0;
  // Each confirmation expires on its own schedule. A recent vote cannot
  // silently extend the life of earlier evidence.
  const active=new Map(same?evidence(prior,now):[]);
  active.delete(f.documentId);
  if(f.documentId)active.set(f.documentId,now+days);
  const confirmedOn=[...active.keys()].slice(-6);
  const confirmedUntil=confirmedOn.map(id=>active.get(id));
  return {...base,link,auto:!!auto,confirmedOn,confirmedUntil,votes:confirmedOn.length,conflicts};
}
function revoke(memory,ids){
  return memory.map(m=>{
    if(!ids.has(m.id)||!m.link)return m;
    const {ml,...item}=m;
    return {...item,auto:false,votes:0,confirmedOn:[],confirmedUntil:[],conflicts:1};
  });
}
function prune(memory,now=Date.now()){
  return memory.filter(m=>m.expires>now).map(m=>{
    if(!m.link)return m;
    const pairs=evidence(m,now);
    if(pairs.length===m.votes&&pairs.length===m.confirmedOn?.length)return m;
    const confirmedOn=pairs.map(p=>p[0]);
    const next={...m,confirmedOn,confirmedUntil:pairs.map(p=>p[1]),votes:confirmedOn.length};
    if(m.ml)next.ml={...m.ml,until:confirmedOn.map(id=>m.ml.until?.[m.confirmedOn.indexOf(id)]||0)};
    return next;
  });
}
globalThis.FWLearn={plan,vote,revoke,eligible,norm,prune,contextOK,site};
})();
