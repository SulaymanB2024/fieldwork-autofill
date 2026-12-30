// Drafts a cover letter on this device from the student's own résumé and profile and the job page.
// Every claim is a line the student already wrote. Nothing is sent anywhere.
(()=>{
'use strict';
const clean=s=>String(s??'').replace(/\s+/g,' ').trim();
const irregular=new Set('built led wrote ran made grew won taught cut began drove gave held kept met oversaw set sold spoke spent took'.split(' '));
const stop=new Set('about above across after again also among and any are been being both but can could each for from had has have her here his how into its just like more most must not off one only other our out over own role same she should some such team than that the their them then there these they this those through under until very was way were what when where which while who will with work working would year years you your job including within strong ability experience'.split(' '));
const tools='SQL,Python,R,Java,JavaScript,TypeScript,C++,C#,Go,Rust,Swift,Kotlin,Ruby,PHP,MATLAB,SAS,Stata,SPSS,HTML,CSS,React,Node.js,Django,Flask,Tableau,Power BI,Looker,Excel,PowerPoint,Google Analytics,Salesforce,HubSpot,QuickBooks,Figma,Photoshop,Illustrator,InDesign,Canva,AutoCAD,SolidWorks,Git,Docker,Kubernetes,AWS,Azure,GCP,Linux,Spark,Airflow,dbt,Snowflake,BigQuery,PostgreSQL,MongoDB,pandas,NumPy,PyTorch,TensorFlow,scikit-learn,A/B testing,machine learning,financial modeling,market research,copywriting,SEO,Spanish,French,Mandarin,German'.split(',');
const has=(text,t)=>RegExp('(?:^|[^\\w+#])'+t.replace(/[.*+?^${}()|[\]\\/]/g,'\\$&')+'(?![\\w+#])',/^(?:R|Go|Excel|Swift|Spark|Rust|Git|React|Looker)$/.test(t)?'':'i').test(text);
const list=a=>a.length<2?a.join(''):a.length===2?a.join(' and '):a.slice(0,-1).join(', ')+' and '+a.at(-1);
const count=['','','both','all three','all four'];
const terms=s=>new Set((clean(s).toLowerCase().match(/[a-z][a-z+#]{2,}/g)||[]).filter(w=>!stop.has(w)).map(w=>w.replace(/(?:ing|ed|es|s)$/,'')));
// "Built six dashboards." can follow "I". "Responsible for…" cannot, so it is left out.
const told=s=>{
  s=clean(s).replace(/^[^\p{L}]+/u,'').replace(/[.;]$/,'');
  const first=(s.match(/^[A-Za-z]+/)||[''])[0].toLowerCase();
  return s.length>24&&s.length<260&&(irregular.has(first)||/[a-z]{2}ed$/.test(first))?first+s.slice(first.length):'';
};
const sentences=s=>String(s||'').split(/\n+|(?<=[a-z0-9)%][.;])\s+(?=[A-Z])/).map(told).filter(Boolean);
function month(v){const m=/^(\d{4})-(\d{2})/.exec(v||'');return m?['January','February','March','April','May','June','July','August','September','October','November','December'][m[2]-1]+' '+m[1]:''}
function draft({profile:p={},resumeText='',job={}}){
  const title=clean(job.title).slice(0,120),company=clean(job.company).slice(0,80),name=clean([p.firstName,p.lastName].join(' '));
  if(!name||!title)return '';
  const wanted=terms(title+' '+clean(job.text).slice(0,20000)),rows=(p.experience||[]).filter(x=>x&&x.description);
  const facts=rows.flatMap((x,i)=>sentences(x.description).map(line=>({line,i,x})));
  if(!facts.length)for(const line of sentences(resumeText).slice(0,40))facts.push({line,i:-1});
  if(!facts.length)return '';
  for(const f of facts){f.score=[...terms(f.line)].filter(w=>wanted.has(w)).length+(/\d/.test(f.line)?1:0)-Math.max(0,f.i)*.4}
  facts.sort((a,b)=>b.score-a.score);
  const lead=facts[0],same=facts.find(f=>f!==lead&&f.i===lead.i),elsewhere=facts.find(f=>f.i!==lead.i);
  const where=x=>x?.jobTitle&&x?.company?`As ${/^[aeiou]/i.test(x.jobTitle)?'an':'a'} ${clean(x.jobTitle)} at ${clean(x.company)}, I `:'I ';
  const story=[where(lead.x)+lead.line+'.'+(same?' I also '+same.line+'.':'')];
  if(elsewhere)story.push(where(elsewhere.x)+elsewhere.line+'.');
  const e=(p.education||[])[0]||{},done=month(p.expectedGraduation||e.endDate);
  const study=p.student!==false&&e.school&&e.major?`I study ${clean(e.major)} at ${clean(e.school).replace(/^The /,'the ')}${done?' and graduate in '+done:''}.`:'';
  const own=resumeText+' '+rows.map(x=>x.description).join(' '),shared=tools.filter(t=>has(own,t)&&has(clean(job.text),t)).slice(0,4);
  const skill=shared.length>1?`The posting asks for ${list(shared)}, and I have used ${count[shared.length]}.`:shared.length?`The posting asks for ${shared[0]}, which I have used.`:'';
  return [`Dear ${company?company+' hiring team':'hiring team'},`,
    clean(`I am applying for the ${title} role${company?' at '+company:''}, which I found on Internships.com. ${study}`),
    story.join('\n\n'),
    clean(`${skill} My résumé is attached, and I would be glad to talk through any of this work.`),
    'Thank you for your time,\n'+name+(p.email||p.phone?'\n'+[p.email,p.phone].map(clean).filter(Boolean).join(' · '):'')].join('\n\n');
}
// Helvetica's published character widths for codes 32 to 126.
const wide=[278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584];
const extra={'‘':0x91,'’':0x92,'“':0x93,'”':0x94,'•':0x95,'–':0x96,'—':0x97,'…':0x85,'€':0x80,'™':0x99,'Š':0x8a,'š':0x9a,'Ž':0x8e,'ž':0x9e};
const code=c=>{const n=c.charCodeAt(0);return extra[c]||(n>=32&&n<127||n>=160&&n<256?n:0)};
const width=s=>[...s].reduce((n,c)=>n+(wide[(c.normalize('NFD')).charCodeAt(0)-32]||556),0)*.011;
// Returns base64 PDF bytes, or an empty string when a letter needs characters this simple font cannot draw.
function pdf(text){
  text=String(text||'').normalize('NFC').replace(/\r/g,'').replace(/\t/g,' ').trim();
  if(!text||[...text].some(c=>c!=='\n'&&!code(c)))return '';
  const lines=[];
  for(const para of text.split('\n')){
    let line='';
    for(let w of para.split(' ')){
      while(width(w)>468){let k=w.length;while(width(w.slice(0,k))>468)k--;if(line){lines.push(line);line=''}lines.push(w.slice(0,k));w=w.slice(k)}
      if(line&&width(line+' '+w)>468){lines.push(line);line=w}else line=line?line+' '+w:w;
    }
    lines.push(line);
  }
  const pages=[];for(let i=0;i<lines.length;i+=40)pages.push(lines.slice(i,i+40));
  const esc=s=>[...s].map(c=>{const n=code(c);return n>126?'\\'+n.toString(8).padStart(3,'0'):/[()\\]/.test(c)?'\\'+c:c}).join('');
  const obj=['<</Type/Catalog/Pages 2 0 R>>',`<</Type/Pages/Count ${pages.length}/Kids[${pages.map((_,i)=>4+i*2+' 0 R').join(' ')}]>>`,'<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>'];
  pages.forEach((l,i)=>{
    const body='BT /F1 11 Tf 16 TL 72 708 Td '+l.map(x=>`(${esc(x)}) Tj T*`).join(' ')+' ET';
    obj.push(`<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 3 0 R>>>>/Contents ${5+i*2} 0 R>>`,`<</Length ${body.length}>>stream\n${body}\nendstream`);
  });
  let out='%PDF-1.4\n';const at=[];
  obj.forEach((o,i)=>{at.push(out.length);out+=`${i+1} 0 obj\n${o}\nendobj\n`});
  const xref=out.length;
  out+=`xref\n0 ${obj.length+1}\n0000000000 65535 f \n${at.map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')}trailer<</Size ${obj.length+1}/Root 1 0 R>>\nstartxref\n${xref}\n%%EOF`;
  return btoa(out);
}
globalThis.FWLetter={draft,pdf};
})();
