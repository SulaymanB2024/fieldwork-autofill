// No content scripts run until the user chooses a tab and an action.
chrome.sidePanel.setPanelBehavior({openPanelOnActionClick:true}).catch(console.error);
chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'}).catch(console.error);
const running = new Map();
let sequence=0;
const stopped=()=>({fields:[],errors:[],frames:0,timing:[],elapsedMs:0,
  blocked:[],blockedSubmission:false,undos:0,reverted:0,cancelled:true});
async function fieldworkRun(tabId, profile = {}, opts = {}) {
  const mode = opts.mode || 'scan';
  if (!Number.isInteger(tabId)) throw Error('Choose a web page first.');
  if (running.has(tabId) && mode !== 'cancel') throw Error('This tab is busy. Wait or cancel the current fill.');
  if(mode==='focus'){
    if(!opts.documentId||!opts.id)throw Error('This question changed. Scan again.');
    const {id,ids,documentId,targetURL,guideToken,skipAnswered}=opts;
    opts={mode,id,ids,documentId,targetURL,guideToken,skipAnswered};
    profile={};
  }
  const operation=mode==='cancel'?running.get(tabId):{id:++sequence,url:opts.targetURL,guideToken:opts.guideToken};
  // A delayed cancel between two document runs has no matching command.
  // It cannot cancel a later fill or install modules in unrelated frames.
  if(mode==='cancel'&&(!operation||opts.guideToken&&opts.guideToken!==operation.guideToken))return stopped();
  if(mode!=='cancel')running.set(tabId,operation);
  else if(operation){
    if(opts.targetURL&&operation.url&&opts.targetURL!==operation.url)throw Error('The page changed. Scan again.');
    operation.cancelled=true;
    // Stop also covers the interval before the first document is ready.
    if(!operation.frames)return stopped();
  }
  try {
    const tab = await chrome.tabs.get(tabId);
    if(mode==='focus'&&tab.active===false)return stopped();
    if (!tab.url || !/^https?:/.test(tab.url)) throw Error('Click the Fieldwork toolbar icon while viewing a job application to give access.');
    if (opts.targetURL && tab.url !== opts.targetURL) throw Error('The page changed. Scan again.');
    if(mode!=='cancel'&&operation.cancelled)return stopped();
    const start = Date.now();
    let frames;
    // A panel action bound to a scan can only use those exact isolated
    // documents. Ask Chrome to target them directly. Never reinject or retry
    // a write in a replacement frame. Unbound scans still enumerate all frames.
    if(mode==='cancel'&&operation)frames=operation.frames;
    else if(opts.documentId)frames=[{documentId:opts.documentId}];
    else if(mode==='fill'&&opts.preview)
      frames=[...new Set(opts.preview.map(x=>x.documentId))].map(documentId=>({documentId}));
    else {
      const inject = allFrames => chrome.scripting.executeScript({target:{tabId,allFrames},files:['policy.js','academic.js','student.js','learning.js','intelligence.js','workday.js','geo.js','education.js','engine.js']});
      try {frames = await inject(true)} catch {frames = await inject(false)}
    }
    if (!frames?.length) throw Error('Page unavailable. Open the application in its own tab and try again.');
    if(mode!=='cancel'){
      if(operation.cancelled)return stopped();
      operation.frames=frames.map(({documentId})=>({documentId}));
    }
    const results = await Promise.all(frames.map(async frame=>{
      if (opts.documentId && opts.documentId !== frame.documentId) return null;
      const options = {...opts};
      delete options.guideToken;
      if(operation)options.operation=operation.id;
      if(opts.preview) options.preview=opts.preview.filter(x=>x.documentId===frame.documentId).map(x=>x.id);
      if(options.preview && !options.preview.length) return null;
      try {
        const [r] = await chrome.scripting.executeScript({
          target:{tabId,documentIds:[frame.documentId]},
          func:async (p,o,url)=>{
            try {
              if (window===window.top && location.href!==url) throw Error('The page has changed. Scan again.');
              if (!globalThis.fieldwork) throw Error('Scan this document again.');
              return await globalThis.fieldwork.run(p,o);
            } catch (e) {return {error:e.message,fields:[]}}
          },
          args:[profile,options,tab.url]
        });
        if (!r?.result) throw Error('The document is no longer available.');
        return {...r.result,documentId:r.documentId,frameId:r.frameId};
      } catch(e){
        const error=/No document with id/i.test(e.message)?'This document has changed. Scan again.':e.message;
        return {fields:[],error};
      }
    }));
    const ok=results.filter(Boolean);
    if(mode==='focus'&&operation.cancelled)return stopped();
    if(!ok.length) throw Error('This document has changed. Scan it again.');
    if(ok.every(f=>f.error)) throw Error(ok[0].error);
    return {
      blockedSubmission:ok.some(f=>f.blockedSubmission),
      interrupted:ok.some(f=>f.interrupted),
      timing:ok.map(x=>x.timing).filter(Boolean),
      fields:ok.flatMap(f=>f.fields.map(x=>({...x,documentId:f.documentId,frameId:f.frameId}))),
      errors:ok.map(f=>f.error).filter(Boolean),frames:ok.length,elapsedMs:Date.now()-start,
      undos:ok.reduce((n,f)=>n+(f.undos||0),0),reverted:ok.reduce((n,f)=>n+(f.reverted||0),0),
      blocked:ok.flatMap(f=>f.blocked||[]),cancelled:ok.some(f=>f.cancelled)
    };
  } finally {if(mode!=='cancel')running.delete(tabId)}
}
globalThis.fieldworkRun=fieldworkRun;
chrome.runtime.onMessage.addListener((msg, sender, reply)=>{
  if(sender.id!==chrome.runtime.id || sender.url!==chrome.runtime.getURL('panel.html') || msg.op!=='run')return;
  fieldworkRun(msg.tabId,msg.profile,msg.options).then(reply,e=>reply({error:e.message}));
  return true;
});
