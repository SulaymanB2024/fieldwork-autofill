// Public controls only. Kept separate from extension code and injected by the observer.
() => {
  const trim = s=>String(s||'').replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi,'[email]').replace(/\s+/g,' ').trim();
  const text = e=>trim(e?.innerText || e?.textContent);
  const labelled = e=>trim((e?.getAttribute('aria-labelledby')||'').split(' ').map(id=>text(document.getElementById(id))).join(' '));
  const visible = e=>e && e.getClientRects().length && getComputedStyle(e).visibility==='visible';
  const manual = /enter manually|manual entry|saisir manuellement|entrer manuellement|renseigner manuellement|insérer manuellement|escribir manualmente|introducir manualmente|manuell eingeben|inserir manualmente/i;
  const fileKind = (id,label) => {
    const resume = /^(?:_systemfield_resume|resume|resume-upload-input)$/.test(id) || /\b(?:cv|curriculum vitae|resume)\b|résumé/i.test(label);
    const cover = id==='cover_letter' || /cover[\s-]*letters?|lettre de motivation|carta de presentación/i.test(label);
    const transcript = /transcript|relevé de notes/i.test(label);
    const portfolio = /portfolio/i.test(label);
    if ([resume,cover,transcript,portfolio].filter(Boolean).length>1) return 'combined';
    return resume?'resume':cover?'coverLetter':transcript?'transcript':portfolio?'portfolio':'other';
  };
  const rows=[], groups=new Map(),taken=new Map();
  const stable=(s)=>{const n=(taken.get(s)||0)+1;taken.set(s,n);return n===1?s:s+'#'+n};
  for (const e of document.querySelectorAll('input,textarea,select,button[data-option]')){
    if(e.matches('[type=hidden],[type=password],[type=submit],[type=button]:not([data-option]),[type=reset],[type=search]')||e.closest('nav,footer,header,[hidden],[inert]')||/captcha|honeypot|csrf|turnstile/i.test(e.name+' '+e.id))continue;
    const type=e.dataset.option?'toggle':e.type, file=type==='file',group=['radio','checkbox','toggle'].includes(type);
    const lever=e.closest('li.application-question'),ashby=e.closest('.ashby-application-form-field-entry'),gh=e.closest('.field-wrapper');
    const holder=lever||ashby||gh||e.closest('fieldset');
    if(file && !e.id&&!e.name&&!holder)continue;
    if(!visible(e)||e.getAttribute('aria-hidden')==='true'){
      if(!(file&&visible(holder)) && !(group&&visible(e.labels?.[0])))continue;
    }
    let prompt=lever?.querySelector('.application-label,.text')||ashby?.querySelector('.ashby-application-form-question-title, label')||gh?.querySelector('legend,.file-upload__label')||null;
    const direct=trim(e.labels?.[0]?.innerText||labelled(e)||e.getAttribute('aria-label'));
    let label=direct;
    if(lever)label=text(prompt)||direct;
    if(ashby)label=text(prompt)||direct;
    if(file||group)label=text(prompt)||label;
    if(e.name==='smsConsent'||e.name==='whatsAppConsent')label=e.name;
    if(file&&(!label||/^(attach|upload file|joindre|adjuntar|anexar|anhängen)/i.test(label))) {
      label=trim(holder?.innerText?.split('\n')[0])||e.id||e.name;
    }
    if(!label)label=trim(e.parentElement?.parentElement?.innerText?.split('\n')[0]||e.name||e.id);
    const requiredEvidence=[];
    if (e.required) requiredEvidence.push('native');
    if (e.getAttribute('aria-required')==='true') requiredEvidence.push('aria');
    if (e.closest('fieldset[aria-required="true"]')) requiredEvidence.push('fieldset');
    if (e.closest('.required-field') || prompt?.querySelector('[class*="required"]') ||
        /(^|\s)_?required(_|\s|$)/i.test(prompt?.className||'')) requiredEvidence.push('class');
    if (/[✱*]/.test(label) || /\((?:required|obligatoire|obligatorio)\)/i.test(label)) requiredEvidence.push('label');
    const req=requiredEvidence.length>0;
    const picked=type==='toggle'?e.ariaPressed==='true':e.checked;
    const option=trim(type==='toggle'?e.innerText:direct||e.value);
    const ownValue=group?(picked?[e.dataset.option||e.value]:[]):file?(e.files?.length?'<attached>':''):e.value;
    const groupKey=type==='toggle'?e.parentElement:group&&(ashby||lever)?(ashby||lever):e.name||e.id||e;
    const old=group?groups.get(groupKey):null;
    if(old){
      if(picked)old.value.push(...ownValue);
      old.options++;
      if(old.choices.length<12)old.choices.push(option.slice(0,110));
      old.required=old.required||req;
      old.requiredEvidence=[...new Set([...old.requiredEvidence,...requiredEvidence])];
      continue;
    }
    const id=e.id||e.name||'';
    const combo=e.getAttribute('role')==='combobox'||e.getAttribute('aria-autocomplete')==='list'||e.id==='location-input';
    // Normalized prompt + ordinal stays stable across react IDs and randomized option order.
    const uid=stable(type+'|'+(label||id).replace(/[✱*]/g,'').trim().slice(0,190));
    const r={uid,id,label:label.slice(0,280),type,value:ownValue,selected:'',required:req,requiredEvidence,valid:!e.validity?.badInput&&e.validity?.valid!==false&&e.getAttribute('aria-invalid')!=='true',combo,choices:[]};
    if(file){
      r.fileKind=fileKind(id,label);
      r.manualAlternative=!!holder && manual.test(holder.innerText||'');
    }
    if(ashby && direct && direct!==label) r.subLabel=direct.slice(0,160);
    if(group){groups.set(groupKey,r);r.choices=[option.slice(0,110)];r.options=1}
    if(e.id==='location-input')r.selected=document.getElementById('selected-location')?.value||'';
    if(combo&&e.closest('.select__control,.select__container')){
      const view=e.closest('.select__control,.select__container');
      r.selected=text(view?.querySelector('.select__single-value,.select__multi-value'));
      if(e.id==='country'){
        const group=e.closest('.select__value-container');
        r.selected=r.selected||text(group);
        const flag=group?.querySelector('.iti__flag');
        if(flag)r.flag=flag.className;
      }
    }
    if(e.tagName==='SELECT'){
      r.options=e.options.length;
      r.choices=Array.from(e.options).slice(0,12).map(o=>text(o).slice(0,110));
      if(e.value)r.selected=text(e.selectedOptions[0]);
    }
    if(e.getAttribute('aria-disabled')==='true'||e.disabled||e.readOnly)r.locked=true;
    rows.push(r);
  }
  return rows;
}
