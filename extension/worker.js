// No content scripts run until the user chooses a tab and an action.
chrome.sidePanel.setPanelBehavior({openPanelOnActionClick:true}).catch(console.error);
chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'}).catch(console.error);
const running = new Set();
async function fieldworkRun(tabId, profile = {}, opts = {}) {
  const mode = opts.mode || 'scan';
  if (!Number.isInteger(tabId)) throw Error('Choose a web page first.');
  if (running.has(tabId) && mode !== 'cancel') throw Error('This tab is busy. Wait or cancel the current fill.');
  if (mode !== 'cancel') running.add(tabId);
  try {
    const tab = await chrome.tabs.get(tabId);
    if (!tab.url || !/^https?:/.test(tab.url)) throw Error('Click the Fieldwork toolbar icon while viewing a job application to give access.');
    if (opts.targetURL && tab.url !== opts.targetURL) throw Error('The page changed. Scan again.');
    const start = Date.now();
    let frames;
    const inject = allFrames => chrome.scripting.executeScript({target:{tabId,allFrames},files:['policy.js','academic.js','learning.js','intelligence.js','workday.js','geo.js','education.js','engine.js']});
    try {frames = await inject(true)} catch {frames = await inject(false)}
    if (!frames?.length) throw Error('Page unavailable. Open the application in its own tab and try again.');
    const results = await Promise.all(frames.map(async frame=>{
      if (opts.documentId && opts.documentId !== frame.documentId) return null;
      const options = {...opts};
      if(opts.preview) options.preview=opts.preview.filter(x=>x.documentId===frame.documentId).map(x=>x.id);
      if(options.preview && !options.preview.length) return null;
      try {
        const [r] = await chrome.scripting.executeScript({
          target:{tabId,documentIds:[frame.documentId]},
          func:async (p,o,url)=>{
            try {
              if (window===window.top && location.href!==url) throw Error('The page has changed. Scan again.');
              return await globalThis.fieldwork.run(p,o);
            } catch (e) {return {error:e.message,fields:[]}}
          },
          args:[profile,options,tab.url]
        });
        if (!r?.result) throw Error('The document is no longer available.');
        return {...r.result,documentId:r.documentId,frameId:r.frameId};
      } catch(e){return {fields:[],error:e.message}}
    }));
    const ok=results.filter(Boolean);
    if(!ok.length) throw Error('This document has changed. Scan it again.');
    if(ok.every(f=>f.error)) throw Error(ok[0].error);
    return {
      blockedSubmission:ok.some(f=>f.blockedSubmission),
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
