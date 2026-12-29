// Injected into the offline panel test page by the driver. All clock
// observations use the extension document timeline. No source edits.
(()=>{
  if(location.protocol!=='chrome-extension:'||location.pathname!=='/panel.html')return;
  const find=s=>document.querySelector(s);
  const trace=window.previewTrace={premature:false,busy:false,previewMs:null,firstFillMs:null,actionMs:null,clicks:0};
  const stamp=t=>Math.round(t*100)/100;
  const listener=new MutationObserver(()=>{
    const t=performance.now();
    const stop=find('#actions [data-action=cancel]');
    const fill=find('#actions [data-action=fill]:not(:disabled)');
    const scan=find('#actions [data-action=scan]:not(:disabled)');
    const ready=find('#rescan:not(:disabled)');
    if(stop){
      trace.busy=true;
      return;
    }
    if(!ready||!(fill||scan))return;
    if(fill&&trace.firstFillMs===null)trace.firstFillMs=stamp(t);
    if(!trace.busy){
      if(scan)trace.premature=true;
      return;
    }
    trace.previewMs=stamp(t);
    trace.button=fill?'fill':'scan';
    listener.disconnect();
    if(!fill)return;
    fill.addEventListener('click',()=>{
      const start=performance.now();
      trace.clicks++;
      const after=new MutationObserver(()=>{
        const finish=performance.now();
        if(fill.isConnected||find('#actions [data-action=cancel]')||!find('#rescan:not(:disabled)'))return;
        trace.actionMs=stamp(finish-start);
        after.disconnect();
      });
      after.observe(find('#actions'),{childList:true,subtree:true});
    },{capture:true});
  });
  listener.observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled']});
})();
