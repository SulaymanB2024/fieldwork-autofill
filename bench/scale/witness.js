// Observe the selected file in the page world, independent of the content script.
// Never send file bytes to the page until the network is off and the target bound.
({filename, digest, size, id}) => {
  if (navigator.onLine || window.testBlockedSubmissions !== 0) throw Error('File gate');
  const c = document.createElement('meta');
  c.httpEquiv = 'Content-Security-Policy';
  c.content = "default-src 'none'; connect-src 'none'; worker-src 'none'; form-action 'none'; frame-src 'none'; style-src 'unsafe-inline'; img-src data: blob:";
  document.head.append(c);
  const files = () => [...document.querySelectorAll('input[type=file]')];
  const holder = e => e?.closest('li.application-question,.ashby-application-form-field-entry,.field-wrapper,fieldset');
  const matches = files().filter(e => id && (e.id || e.name) === id && !e.disabled && !e.files.length);
  // An explicit id/name must map to a single live input already inventoried as a resume.
  const target = matches.length === 1 ? matches[0] : null;
  if (!target) return {bound:false};
  const parent = holder(target) || target.parentElement;
  const fileOK = async f => {
    if (!f || f.name !== filename || f.type !== 'application/pdf' || f.size !== size) return false;
    const hash = await crypto.subtle.digest('SHA-256', await f.arrayBuffer());
    return [...new Uint8Array(hash)].map(v => v.toString(16).padStart(2, '0')).join('') === digest;
  };
  const changes=[];
  window.addEventListener('change', e => {
    if (e.target?.type === 'file') {
      const el = e.target;
      changes.push((async () => ({
        target: el === target,
        exact: el.files.length === 1 && await fileOK(el.files[0])
      }))());
    }
  }, true);
  const visible = e => !!e?.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  Object.defineProperty(window, 'fileReadback', {value:async () => {
    if (navigator.onLine || window.testBlockedSubmissions !== 0) throw Error('File gate lost');
    const group = parent?.isConnected ? parent : null;
    const text = (group?.innerText || '').replace(/\s+/g, ' ');
    const anyVisible = selector => [...(group?.querySelectorAll(selector) || [])].some(visible);
    const events = await Promise.all(changes);
    return {
      events,
      connected: target.isConnected,
      targetExact: target.isConnected && target.files.length === 1 && await fileOK(target.files[0]),
      fileNamed: visible(group) && text.includes(filename),
      invalid: target.getAttribute('aria-invalid') === 'true' || (target.isConnected && !target.validity.valid) ||
        anyVisible('[aria-invalid="true"],[role="alert"]:not(:empty),.error-message:not(:empty),[class*=error]:not(:empty)') ||
        /(?:fail(?:ure|ed)?|retry|try again|error|unable to|could not|invalid|something went wrong|échec|erreur|fehler|erro ao|no se pudo|无法上传)/i.test(text),
      pending: anyVisible('progress,[role=progressbar],[aria-busy=true],[class*=spinner],[class*=loading]') ||
        /(?:uploading|sending|processing|parsing|chargement|hochladen|carregando|cargando|正在上传)/i.test(text),
      otherFile: files().some(e => e !== target && e.files.length),
      offline: !navigator.onLine
    };
  }});
  return {bound:true, index:files().indexOf(target)};
}
