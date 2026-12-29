async ({url, profile, selection, file}) => {
  const tab = (await chrome.tabs.query({active:true, currentWindow:true}))[0];
  if (!tab || tab.url !== url) throw Error('Inactive tab');
  const start = performance.now();
  const opts = selection
    ? {mode:'attach', targetURL:url, id:selection.id, documentId:selection.documentId, file}
    : {mode:'fill', targetURL:url};
  const r = await globalThis.fieldworkRun(tab.id, profile, opts);
  return {
    engineMs: Math.round(performance.now() - start), stages:r.timing || [],
    errors:r.errors?.length || 0, cancelled:!!r.cancelled,
    blockedSubmission:!!r.blockedSubmission,
    claims:r.fields.map(f=>[f.label.slice(0,150), f.key, f.status, f.reason]),
    attachments:r.fields.filter(f=>f.status==='file' && f.key==='resume' && f.frameId===0)
      .map(({id,documentId})=>({id,documentId}))
  };
}
