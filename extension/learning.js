// Local, bounded supervised associations. Only human-confirmed profile references earn votes.
(()=>{
'use strict';
if(globalThis.FWLearn)return;
const keys=['firstName','lastName','preferredName','middleName','email','schoolEmail','phone','website','portfolio','linkedin','github','jobTitle','company','city','state','country','postalCode'];
const norm=s=>String(s??'').normalize('NFKC').trim().toLowerCase().replace(/\s+/g,' ');
const days=30*86400000;
function eligible(f){
  return f.policy==='unknown'&&['text','url','email','tel'].includes(f.kind)&&
    f.label.length>=3&&f.label.length<=100&&f.semantic&&f.memoryId.length<1400&&
    !/\b(work permit|name of|sponsor\w*|hiring|manager|who|other|whose|permission|spouse|relationship|referred|referrer|colleague|reference|authorization|eligible|status|signature|passport|birth|payment|bank|salary|number of|date|ssn|person|emergency|disclose|agree|parent|relative|friend|leave|why|applying|recommend|attest|dependent|previous|third|supervisor|recruiter|not|never|if|consent|gender|expire|visa|security|legal|employers)\b/i.test(f.semantic+' '+f.group+' '+(f.section||''));
}
function candidates(f,p){
  if(!eligible(f))return [];
  return keys.filter(k=>typeof p[k]==='string'&&p[k].trim()&&p[k].length<301&&
    (f.kind==='text'||f.kind==='email'&&['email','schoolEmail'].includes(k)||f.kind==='tel'&&k==='phone'||
     f.kind==='url'&&['website','portfolio','github','linkedin'].includes(k)));
}
function plan(f,p,memory,now=Date.now()){
  const opts=candidates(f,p);
  const item=memory.find(x=>x.id===f.memoryId&&x.expires>now);
  if(!item)return {opts};
  if(!item.link)return {opts,suggestion:item.value};
  const key=item.link;
  if(!opts.includes(key)||item.label!==f.label||item.section!==(f.section||''))return {opts};
  const value=String(p[key]);
  const verified=item.votes>=2&&item.auto&&item.value===value&&item.conflicts===0;
  return {opts,link:key,suggestion:value,verified,votes:item.votes};
}
function vote(f,value,link,auto,prior,now=Date.now()){
  const base={id:f.memoryId,scope:f.scope,label:f.label,section:f.section||'',value,expires:now+days};
  if(!link||!f.learnable?.includes(link))return base;
  const same=prior?.link===link&&prior.value===value&&prior.expires>now;
  const conflicts=prior?.link&&!same?1:0;
  const stamps=same?prior.confirmedOn||[]:[];
  // Multiple clicks/undo cycles on one document do not count as independent evidence.
  const confirmedOn=[...new Set([...stamps,f.documentId])].slice(-6);
  return {...base,link,auto:!!auto,confirmedOn,votes:confirmedOn.length,conflicts};
}
function revoke(memory,ids){
  return memory.map(m=>{
    if(!ids.has(m.id)||!m.link)return m;
    const {ml,...item}=m;
    return {...item,auto:false,votes:0,confirmedOn:[],conflicts:1};
  });
}
globalThis.FWLearn={plan,vote,revoke,eligible,norm};
})();
