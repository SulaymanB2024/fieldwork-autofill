// Inventory real questions independently of Fieldwork. Only public form controls,
// never passwords, metadata inputs, candidate credentials or anti-abuse widgets.
() => {
  const norm = s => String(s || '').replace(/\s+/g,' ').trim();
  let rows=[], groups=new Map();
  for(const e of document.querySelectorAll('input,textarea,select,button[data-option]')){
    if(!e.getClientRects().length || e.matches('[aria-hidden=true],[type=hidden],[type=password],[type=search],[type=submit],[type=button]:not([data-option])')) continue;
    const type=e.dataset.option?'toggle':e.type, elm=e.closest('.ashby-application-form-field-entry, .application-field, .select__container, fieldset, .application-question');
    if(type==='file' && !e.name && !e.id && !elm) continue; // site's own resume-import widget
    const group=['radio','checkbox','toggle'].includes(type);
    const code=type==='toggle'?e.parentElement:type==='checkbox'&&e.id.includes('-labeled-checkbox-')?e.id.replace(/-labeled-checkbox-\d+$/,''):e.name||e.id||e;
    if(group && groups.has(code)){
      const old=groups.get(code);
      if(type==='toggle'? e.ariaPressed==='true':e.checked)old.value.push(e.dataset.option||e.value);
      old.options++; continue;
    }
    let label=norm(e.labels?.[0]?.innerText||e.getAttribute('aria-label')||'');
    if(!label && (type==='toggle' || e.getAttribute('role')==='combobox'))label=norm(elm?.querySelector('label')?.innerText || e.parentElement?.parentElement?.innerText?.split('\n')[0]);
    if(!label)label=norm(e.closest('li')?.querySelector('.application-label, .text')?.innerText || e.parentElement?.parentElement?.innerText?.split('\n')[0]||e.name);
    if(e.name==='smsConsent'||e.name==='whatsAppConsent')label=e.name;
    else if(group)label=norm(e.closest('li')?.querySelector('.application-label,.text')?.innerText||elm?.querySelector('.application-label, legend, .ashby-application-form-question-title')?.innerText || label);
    if(type==='file')label=e.id||e.name||label;
    let value=group?((type==='toggle'?e.ariaPressed==='true':e.checked)?[e.dataset.option||e.value]:[]):e.value;
    const result={label:label.slice(0,170),type,value,required:e.required||e.getAttribute('aria-required')==='true'||/[*✱]/.test(label),valid:!e.validity?.badInput&&!(e.validity&&!e.validity.valid&&value)&&e.getAttribute('aria-invalid')!=='true'};
    if(group){groups.set(code,result); result.options=1}
    if(e.id==='location-input')result.selected=document.getElementById('selected-location')?.value||'';
    if(e.getAttribute('role')==='combobox'){
      result.selected=norm(e.closest('.select__control,.select__container')?.querySelector('.select__single-value,.select__multi-value')?.textContent || '');
      if(e.id==='country'){
        const view=e.closest('.select__value-container');
        result.selected=result.selected||norm(view?.innerText);
        const flag=view?.querySelector('.iti__flag');
        if(flag)result.flag=flag.className;
      }
    }
    if(e.tagName==='SELECT' && e.value)result.selected=norm(e.selectedOptions[0]?.textContent);
    if(e.id)result.id=e.id;
    else if(e.name)result.id=e.name;
    rows.push(result);
  }
  return rows;
}
