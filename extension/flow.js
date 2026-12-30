// Runs the whole application from the popup: answers, then résumé, then cover letter.
// The popup never sees the saved profile. It gets the text it shows and nothing else.
const shown=f=>String(f.value??'').replace(/\s+/g,' ').trim().slice(0,160);
const brief=f=>({id:f.id,documentId:f.documentId,label:String(f.label||'Question').replace(/\s+/g,' ').trim().slice(0,160),value:shown(f),required:!!f.required});
const boxFor=(result,key)=>{
  const hits=result.fields.filter(f=>f.kind==='file'&&f.key===key&&f.status==='file'&&f.documentId);
  return hits.length===1?hits[0]:null;
};
// A form drawn by React throws away anything typed before React takes it over.
async function settled(tabId){
  try{
    await chrome.scripting.executeScript({target:{tabId},world:'MAIN',func:async()=>{
      const end=performance.now()+9000;let since=performance.now(),size=0;
      while(performance.now()<end){
        const e=document.querySelector('form input:not([type=hidden]),input[type=email],input[type=text],input[type=file]');
        if(e&&document.readyState==='complete'&&Object.keys(e).some(k=>k.startsWith('__react')))return;
        const now=document.getElementsByTagName('*').length;
        if(now!==size||document.readyState!=='complete'){size=now;since=performance.now()}
        if(e&&!window.__remixContext&&performance.now()-since>900)return;
        await new Promise(r=>setTimeout(r,80));
      }
    }});
  }catch{/* The scan reports a page that cannot be read. */}
}
// The job's title, employer and description, read from the open page.
async function jobOn(tabId){
  try{
    const [r]=await chrome.scripting.executeScript({target:{tabId},world:'MAIN',func:()=>{
      const plain=h=>{const d=new DOMParser().parseFromString(String(h||''),'text/html');const once=d.body.textContent||'';return /<\w+/.test(once)?new DOMParser().parseFromString(once,'text/html').body.textContent:once};
      const cut=(s,n)=>String(s||'').replace(/\s+/g,' ').trim().slice(0,n);
      const post=Object.values(window.__remixContext?.state?.loaderData||{}).find(x=>x?.jobPost)?.jobPost;
      if(post)return {title:cut(post.title,120),company:cut(post.company_name,80),text:cut(plain(post.content),20000)};
      for(const s of document.querySelectorAll('script[type="application/ld+json"]'))try{
        const j=[JSON.parse(s.textContent)].flat().flatMap(x=>x['@graph']||x).find(x=>x['@type']==='JobPosting');
        if(j)return {title:cut(j.title,120),company:cut(j.hiringOrganization?.name||j.hiringOrganization,80),text:cut(plain(j.description),20000)};
      }catch{}
      const t=document.title,at=/^(?:Job Application for )?(.{3,100}?) (?:@|at) (.{2,60}?)(?: \||$)/.exec(t),lever=/jobs\.(?:eu\.)?lever\.co$/.test(location.hostname)&&/^(.{2,60}?) - (.{3,100})$/.exec(t);
      return {title:cut(at?.[1]||lever?.[2]||document.querySelector('h1,h2[data-automation-id],.posting-headline h2')?.textContent,120),company:cut(at?.[2]||lever?.[1],80),text:cut(document.querySelector('main,.posting,.content,#content')?.innerText||document.body.innerText,20000)};
    }});
    return r?.result||{};
  }catch{return {}}
}
const stopping=new Set();
const saved=()=>chrome.storage.local.get(['profile','memory','resume','resumeName','resumeRevision','resumeText']);
async function popupLook(tabId){
  const s=await saved();
  if(!Object.keys(s.profile||{}).length)return {setup:true};
  const [job]=await Promise.all([jobOn(tabId),settled(tabId)]);
  const tab=await chrome.tabs.get(tabId),scan=await fieldworkRun(tabId,s.profile,{mode:'scan',targetURL:tab.url,memory:s.memory||[]});
  const n=st=>scan.fields.filter(f=>f.status===st).length;
  return {name:[s.profile.firstName,s.profile.lastName].filter(Boolean).join(' '),resume:s.resume?s.resumeName:'',job:{title:job.title||'',company:job.company||''},
    ready:n('ready'),total:scan.fields.length,wantsResume:scan.fields.some(f=>f.kind==='file'&&f.key==='resume'),wantsLetter:!!boxFor(scan,'coverLetter'),
    letter:FWLetter.draft({profile:s.profile,resumeText:s.resumeText,job})};
}
async function popupGo(tabId,letter,tell){
  stopping.delete(tabId);
  const began=Date.now(),s=await saved();
  if(!Object.keys(s.profile||{}).length)return {setup:true};
  await settled(tabId);
  const url=(await chrome.tabs.get(tabId)).url,base={targetURL:url,memory:s.memory||[]},halted=()=>stopping.has(tabId);
  const scan=await fieldworkRun(tabId,s.profile,{...base,mode:'scan'});
  if(halted())return {stopped:true};
  const fill=await fieldworkRun(tabId,s.profile,{...base,mode:'fill',preview:scan.fields.map(({documentId,id})=>({documentId,id}))});
  if(fill.blockedSubmission)return {error:'This page tried to send the form, so Fieldwork stopped. Check it before you go on.'};
  if(fill.interrupted)return {error:'Paused because you started typing. Press Fill again when you are done.'};
  const files=[];
  for(const [key,name,file] of [['resume','Résumé',s.resume],['coverLetter','Cover letter',()=>{
    const data=letter&&FWLetter.pdf(letter);
    return data?{name:[s.profile.firstName,s.profile.lastName,'Cover Letter.pdf'].filter(Boolean).join(' ').replace(/[^\p{L}\p{N}. -]/gu,'').replace(/ /g,'_'),data}:null;
  }]]){
    const box=boxFor(fill,key),pack=typeof file==='function'?box&&file():file;
    if(!box||!pack||halted()||fill.cancelled)continue;
    tell(name);
    try{
      const got=(await fieldworkRun(tabId,s.profile,{...base,mode:'attach',documentId:box.documentId,id:box.id,file:pack})).fields[0];
      if(got?.id===box.id)Object.assign(box,got);
      if(got?.status==='filled')files.push(name);
    }catch(e){box.reason=e.message}
  }
  const usual=!!s.profile.answers?.confirmed,open=fill.fields.filter(f=>['review','suggested','essay','file'].includes(f.status));
  const must=open.filter(f=>f.required||f.status==='suggested');
  return {seconds:Math.max(1,Math.round((Date.now()-began)/1000)),stopped:halted()||!!fill.cancelled,files,usual,
    filled:fill.fields.filter(f=>f.status==='filled').length,total:fill.fields.length,
    check:fill.fields.filter(f=>f.status==='filled'&&f.check).map(brief),left:must.map(brief),optional:open.length-must.length};
}
// Only this extension's own popup, in the top page of a named job site, may ask.
const jobSites=()=>chrome.runtime.getManifest().content_scripts?.[0]?.matches||[];
function onJobSite(url){
  try{
    const u=new URL(url);
    return jobSites().some(m=>{
      const [,scheme,host,path]=/^(\w+):\/\/([^/]+)(\/.*)$/.exec(m)||[];
      return u.protocol===scheme+':'&&(host.startsWith('*.')?('.'+u.hostname).endsWith(host.slice(1)):u.hostname===host)&&
        RegExp('^'+path.split('*').map(x=>x.replace(/[.+?^${}()|[\]\\]/g,'\\$&')).join('.*')+'$').test(u.pathname);
    });
  }catch{return false}
}
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
  const tabId=sender.tab?.id;
  if(sender.id!==chrome.runtime.id||!tabId||sender.frameId!==0||!String(msg.op).startsWith('popup:')||!onJobSite(sender.url))return;
  const op=msg.op.slice(6);
  // Chrome opens the side panel only while the click is still fresh.
  if(op==='panel'){chrome.sidePanel.open({tabId}).then(()=>reply({}),e=>reply({error:e.message}));return true}
  const work={
    look:()=>popupLook(tabId),
    go:()=>popupGo(tabId,typeof msg.letter==='string'?msg.letter.slice(0,6000):'',name=>chrome.tabs.sendMessage(tabId,{op:'popup:file',name},{frameId:0}).catch(()=>{})),
    stop:async()=>{stopping.add(tabId);return fieldworkRun(tabId,{},{mode:'cancel'}).then(()=>({}))},
    show:()=>fieldworkRun(tabId,{},{mode:'focus',documentId:String(msg.documentId),id:msg.id}).then(()=>({}))
  }[op];
  if(!work)return;
  work().then(reply,e=>reply({error:e.message}));
  return true;
});
