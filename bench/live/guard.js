// Installed before the ATS runs. Never allow submit, including during navigation.
(() => {
  let forbidden = 0, events = [], submit = (e, kind) => {
    events.push(kind || e?.type || "unknown"); forbidden++; if(e){e.preventDefault();e.stopImmediatePropagation()}
  };
  window.addEventListener('submit',submit,true);
  window.addEventListener('click',e=>{
    const b=e.target.closest?.('input[type=submit],button,[role=button]');
    if(b && (b.type==='submit'&&b.form || /submit (your )?application/i.test(b.innerText)))submit(e);
  },true);
  for(const name of ['submit','requestSubmit']) Object.defineProperty(HTMLFormElement.prototype,name,{value:()=>submit(null,name)});
  Object.defineProperty(window,'testGuardInitial',{get:()=>events.slice()});
  Object.defineProperty(window,'testBlockedSubmissions',{get:()=>forbidden});
  document.addEventListener('DOMContentLoaded',()=>{
    const meta=document.createElement('meta');
    meta.httpEquiv='Content-Security-Policy';
    meta.content="form-action 'none'";
    document.head?.append(meta);
  },{once:true});
})();
