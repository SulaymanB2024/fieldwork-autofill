() => {
  if (!navigator.onLine || typeof window.testBlockedSubmissions!=='number') throw Error('Guard missing');
  if (window.navigation) navigation.addEventListener('navigate', e=>{if(e.cancelable)e.preventDefault()});
  const c = document.createElement('meta');
  c.httpEquiv='Content-Security-Policy';
  c.content="connect-src ORIGINS;form-action 'none';img-src data: blob:;frame-src 'none';worker-src 'none';object-src 'none';media-src 'none';script-src 'none';font-src 'none'";
  document.head.append(c);
  const events=[];
  for (const name of ['mousedown','click']) document.addEventListener(name,e=>{
    const o=e.target.closest?.('[role=option],.dropdown-results > *,.dropdown-location');
    if(!o || !o.getClientRects().length)return;
    const text=(o.innerText||'').replace(/\s+/g,' ').trim();
    if(/\bboston\b/i.test(text))events.push([e.type,text.slice(0,120)]);
  },true);
  Object.defineProperty(window,'witnessedLocations',{get:()=>events.slice()});
  Object.defineProperty(window,'reviewState',{value:()=>{
    const visible = e=>e.getClientRects().length && getComputedStyle(e).visibility!=='hidden';
    const count = sel=>[...document.querySelectorAll(sel)].filter(visible).length;
    return {
      invalid:count('input[aria-invalid=true],textarea[aria-invalid=true],select[aria-invalid=true],[role=combobox][aria-invalid=true]'),
      errors:count('.input-error:not(:empty),.field-error:not(:empty),.error-message:not(:empty),.application-error:not(:empty),[role=alert]:not(:empty)'),
      submitEvents:window.testBlockedSubmissions,
      online:navigator.onLine
    };
  }});
  return window.testBlockedSubmissions;
}
