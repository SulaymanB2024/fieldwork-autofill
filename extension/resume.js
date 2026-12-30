// Only the chosen PDF is persisted. Text extraction is lazy, local and never follows embedded links.
(()=>{
'use strict';
const pick=(pattern,s)=>[...new Set([...s.matchAll(pattern)].map(m=>m[0].replace(/[.,;)]$/,'')))];
function infer(text){
  const out={};
  const email=pick(/[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}/g,text);
  if(email.length===1)out.email=email[0];
  const links=pick(/https?:\/\/[^\s<>()]+/gi,text);
  for(const [k,host] of [['linkedin',/^https?:\/\/(?:www\.)?linkedin\.com\/in\/[\w%-]+\/?$/i],['github',/^https?:\/\/(?:www\.)?github\.com\/[\w-]+\/?$/i]]){
    const found=links.filter(v=>host.test(v));if(found.length===1)out[k]=found[0];
  }
  const numbers=pick(/(?:\+1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}\b/g,text);
  if(numbers.length===1)out.phone=numbers[0];
  return out;
}
async function extract(file){
  const bytes=new Uint8Array(await file.arrayBuffer());
  if(new TextDecoder().decode(bytes.slice(0,5))!=='%PDF-')throw Error('Choose a valid PDF.');
  const pdf=await import('./vendor/pdf.min.mjs');
  pdf.GlobalWorkerOptions.workerSrc=chrome.runtime.getURL('vendor/pdf.worker.min.mjs');
  const task=pdf.getDocument({data:bytes,isEvalSupported:false,useWorkerFetch:false,disableFontFace:true,disableAutoFetch:true,useSystemFonts:false,disableRange:true,disableStream:true});
  const timer=setTimeout(()=>task.destroy(),12000);
  try{
    const doc=await task.promise,parts=[],lines=[];
    for(let n=1;n<=Math.min(doc.numPages,10);n++){
      const page=await doc.getPage(n);
      const words=await page.getTextContent();
      parts.push(words.items.map(x=>x.str||'').join(' '));lines.push(words.items.map(x=>(x.str||'')+(x.hasEOL?'\n':' ')).join(''));page.cleanup();
    }
    const facts=infer(parts.join('\n').slice(0,120000));
    Object.defineProperty(facts,'text',{value:lines.join('\n').replace(/[ \t]+/g,' ').slice(0,20000)}); // Not a profile fact, so it stays out of loops.
    return facts;
  }finally{clearTimeout(timer);await task.destroy()}
}
async function pack(file){
  if(!file||file.size>5*1024*1024||!file.name.toLowerCase().endsWith('.pdf'))throw Error('Use a PDF up to 5 MB.');
  if(await file.slice(0,5).text()!=='%PDF-')throw Error('Invalid PDF header.');
  const url=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file)});
  return {name:file.name,data:url.split(',')[1]};
}
globalThis.FWResume={extract,pack,infer};
})();
