// Education and work history from PDF.js text positions. Pure and local: no network, no storage.
// Every value carries a confidence and the source line. A blank is always preferred to a guess.
(()=>{
'use strict';
const PREFILL=0.8;

// ---------- layout ----------
function fragments(page){
  return page.items.filter(i=>i.str&&i.str.trim()).map(i=>{
    const t=i.transform,h=Math.hypot(t[2],t[3])||i.height||10;
    return {s:i.str,x:t[4],y:t[5],x1:t[4]+i.width,h,font:i.fontName||''};
  });
}
function rows(frags){
  const out=[];
  for(const f of [...frags].sort((a,b)=>b.y-a.y||a.x-b.x)){
    const row=out.find(r=>Math.abs(r.y-f.y)<=Math.min(r.h,f.h)*0.45);
    if(row){row.f.push(f);row.h=Math.max(row.h,f.h)}else out.push({y:f.y,h:f.h,f:[f]});
  }
  return out.sort((a,b)=>b.y-a.y);
}
function segments(row){
  const out=[],spaced=row.f.length>5&&row.f.filter(f=>f.s.trim().length===1).length>row.f.length*0.7;
  for(const f of row.f.sort((a,b)=>a.x-b.x)){
    const last=out[out.length-1],gap=last?f.x-last.x1:0;
    if(last&&gap<Math.max(f.h,last.h)*(spaced?3:1.25)){
      last.text+=(gap>f.h*0.16&&!/\s$/.test(last.text)&&!/^\s/.test(f.s)?' ':'')+f.s;last.x1=Math.max(last.x1,f.x1);
    }else out.push({text:f.s,x:f.x,x1:f.x1,h:f.h,font:f.font});
  }
  for(const s of out)s.text=s.text.replace(/\s+/g,' ').trim();
  return out.filter(s=>s.text);
}

// ---------- headings ----------
const squash=s=>s.normalize('NFKD').toLowerCase().replace(/[^a-z]/g,'');
const OTHER_HEAD=/leader|volunteer|activit|project|extracurricular|involvement|skill|award|hono[u]?r|certif|licens|language|interest|summary|objective|profile|publication|coursework|affiliation|membership|organi[sz]ation|contact|reference|service|presentation|training|club|community|about|additional(info)|competenc|tools/;
const OTHER_ONLY=/^(my|and|technical|selected|relevant|community|campus|leadership|volunteer(ing)?|personal|professional|academic|core|key|other|related|additional|research|work|experiences?|activities|projects?|extracurriculars?|involvement|skills?|awards?|hono[u]?rs?|certifications?|licen[sc]es?|licensure|languages?|interests?|summary|objective|profile|publications?|coursework|affiliations?|memberships?|organi[sz]ations?|contact|references?|service|presentations?|training|clubs?|about(me)?|information|competencies|tools|distinctions?|accomplishments?|achievements?)+$/;
const EDU_HEAD=/^(my)?(education(al)?(background|history|and(training|honou?rs|certifications))?|academic(s|background|history|preparation|record|qualifications)?|schooling|school)$/;
const EXP_HEAD=/^((relevant|professional|work|research|clinical|teaching|industry|internships?|employment|related|selected|technical|engineering|business|military|legal|career|other|additional|prior|and)*)(experiences?|employment|internships?|workhistory|work|jobs|careerhistory|professionalhistory|professionaljourney|positions?(held)?|whereiveworked|whereihaveworked|history)(and(research|employment|internships?|leadership))?$/;
function headingKind(text,styled){
  if(text.length>48||/\d|[:@,.]\s|,/.test(text))return null;
  const k=squash(text);
  if(!k||k==='history')return null;
  if(EDU_HEAD.test(k))return 'education';
  const gloss=squash((text.match(/\(([^)]+)\)/)||[])[1]||'');
  if((EXP_HEAD.test(k)||EXP_HEAD.test(gloss)||styled&&/(experiences?|appointments|internships)$/.test(k))&&!/leader|volunteer|project|activit|extracurric|campus|community|service|life|abroad/.test(k))return 'experience';
  if(OTHER_ONLY.test(k)||styled&&OTHER_HEAD.test(k)&&(text.split(/\s+/).length<=5||/^(\S )+/.test(text)))return 'other';
  return null;
}

// Split a page into reading streams. Two columns only when both sides carry their own section heading.
function streams(page,body){
  const rs=rows(fragments(page));
  const all=rs.map(r=>({y:r.y,h:r.h,segs:segments({f:[...r.f]}),f:r.f}));
  const starts=[];
  for(const r of rs){
    const f=[...r.f].sort((a,b)=>a.x-b.x);let end=-1e9;
    for(const g of f){if(g.x-end>7&&g.x>page.width*0.18&&g.x<page.width*0.8)starts.push({x:g.x,y:r.y});end=Math.max(end,g.x1)}
  }
  let best=null;
  for(const c of starts){
    const X=c.x-1;
    if(starts.filter(s=>Math.abs(s.x-c.x)<2).length<3)continue;
    const crosses=r=>r.f.some(g=>g.x<X-5&&g.x1>X-5);
    // Body = longest run of rows that do not cross the gutter; the header above may.
    let run=[],longest=[];
    for(const r of rs){if(crosses(r)){run=[]}else{run.push(r);if(run.length>longest.length)longest=[...run]}}
    const side=left=>longest.map(r=>({y:r.y,h:r.h,segs:segments({f:r.f.filter(g=>left?g.x<X:g.x>=X)})})).filter(r=>r.segs.length);
    const L=side(true),R=side(false);
    const kindOf=r=>{const g=r.segs[0],styled=g.text===g.text.toUpperCase()||g.h>body*1.05;return r.segs.length===1&&styled?headingKind(g.text,true):null};
    const heads=list=>list.filter(kindOf).length;
    const main=list=>list.filter(r=>/^(education|experience)$/.test(kindOf(r))).length;
    if(heads(L)&&heads(R)&&(main(L)||main(R))){
      // A column of side headings and dates is not a second column of content.
      const prose=list=>list.filter(r=>!headingKind(r.segs[0].text)&&!DATE_ONLY(r.segs.map(s=>s.text).join(' '))).length;
      if(prose(L)<2||prose(R)<2)continue;
      if(!best||longest.length>best.n)best={n:longest.length,L,R,top:longest[0].y,bottom:longest[longest.length-1].y,wide:page.width-X>X?'R':'L'};
    }
  }
  if(!best)return [{key:'M',rows:all}];
  return [{key:'M',rows:all.filter(r=>r.y>best.top||r.y<best.bottom)},{key:'L',rows:best.L},{key:'R',rows:best.R}];
}

// ---------- tokens ----------
const MON='(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\b\\.?';
const ONE=`(?:${MON}\\s*['’]\\d\\d(?!\\d)|${MON},?\\s*(?:\\d{1,2},\\s*)?(?:19|20)\\d\\d|(?:0?[1-9]|1[0-2])/(?:19|20)\\d\\d|(?:19|20)\\d\\d[./-](?:0[1-9]|1[0-2])(?!\\d)|(?:Spring|Summer|Fall|Autumn|Winter)\\s+(?:19|20)\\d\\d|(?:19|20)\\d\\d)`;
const NOW='(?:Present|Current|Now|Ongoing|Today)';
const DASH='\\s*(?:-|–|—|‒|to|until)\\s*';
const RANGE=new RegExp(`(?<![\\w/.])(?:(?:Expected|Anticipated|Graduating|Graduation|Class of)(?:\\s+(?:Graduation|in))?\\s*:?\\s*)?(?:(?:${ONE}|${MON}|(?:Spring|Summer|Fall|Winter))${DASH}(?:${ONE}|${NOW}(?!\\w))|${ONE})(?:\\s*\\((?:expected|anticipated)\\))?(?![\\w/])`,'i');
const DATE_ONLY=t=>new RegExp('^'+RANGE.source+'$','i').test(t.trim());
const MONTHS=['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'];
const iso=(y,m)=>`${y}-${String(m).padStart(2,'0')}`;
function ym(s){
  let m;
  if(m=s.match(new RegExp(`(${MON})\\s*['’](\\d\\d)(?!\\d)`,'i')))return iso('20'+m[2],MONTHS.indexOf(m[1].slice(0,3).toLowerCase())+1);
  if(m=s.match(new RegExp(`(${MON}),?\\s*(?:\\d{1,2},\\s*)?((?:19|20)\\d\\d)`,'i')))return iso(m[2],MONTHS.indexOf(m[1].slice(0,3).toLowerCase())+1);
  if(m=s.match(/(?<!\d)(0?[1-9]|1[0-2])\/((?:19|20)\d\d)/))return iso(m[2],+m[1]);
  if(m=s.match(/((?:19|20)\d\d)[./-](0[1-9]|1[0-2])(?!\d)/))return iso(m[1],+m[2]);
  return '';
}
function parseDate(raw){
  const body=raw.replace(/^(Expected|Anticipated|Graduating|Graduation|Class of)(\s+(Graduation|in))?\s*:?\s*/i,'').replace(/\s*\((expected|anticipated)\)/i,'');
  const full=body.match(new RegExp(`^(.*?${ONE}|${MON}|Spring|Summer|Fall|Winter)${DASH}(${ONE}|${NOW})$`,'i'));
  if(!full)return {range:false,end:/^class of/i.test(raw)?'':ym(body),start:'',current:false};
  let [,a,b]=full;
  const year=b.match(/(19|20)\d\d|['’]\d\d/);
  if(!/\d{4}|['’]\d\d/.test(a)&&year)a=`${a} ${year[0]}`;
  const current=new RegExp(`^${NOW}$`,'i').test(b);
  return {range:true,start:ym(a),end:current?'':ym(b),current};
}

const US='AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(' ');
const PLACES='Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah Vermont Virginia Washington Wisconsin Wyoming UK USA Canada Mexico Brazil Chile Argentina Colombia Peru England Scotland Ireland France Germany Spain Italy Portugal Netherlands Belgium Switzerland Austria Sweden Norway Denmark Poland Greece Turkey Israel Egypt Kenya Ghana Nigeria India China Japan Korea Singapore Taiwan Vietnam Thailand Philippines Indonesia Australia'.split(' ').concat(['New York','New Jersey','New Hampshire','New Mexico','North Carolina','South Carolina','North Dakota','South Dakota','West Virginia','Rhode Island','New Zealand','South Africa','United Kingdom','United States','United Arab Emirates','Hong Kong','South Korea','Costa Rica','Czech Republic','D.C.']);
const REGION=new Set([...US,...PLACES]);
const REGION_RE=[...US,...PLACES].sort((a,b)=>b.length-a.length).map(s=>s.replace(/\./g,'\\.')).join('|');
const LOC_TAIL=new RegExp(`(?:^|(?<=[|•·—–,(]\\s?)|(?<=\\s[-]\\s))((?:[A-Z][\\p{L}.'’]*)(?:[ -][A-Z][\\p{L}.'’]*){0,3},\\s*(?:${REGION_RE}))(?![\\p{L}])`,'u');
const REMOTE=/(?<![\p{L}])(Remote|Hybrid)(?![\p{L}])/u;

const TITLE=/\b(intern|internship|engineer|analyst|assistant|associate|manager|developer|researcher|consultant|tutor|fellow|lead|leader|director|coordinator|specialist|designer|scientist|representative|cashier|barista|server|instructor|president|technician|advisor|adviser|clerk|aide|member|grader|teacher|writer|editor|bookseller|officer|administrator|supervisor|trainee|apprentice|nurse|extern|externship|counselor|mentor|lifeguard|host|hostess|founder|co-founder|owner|strategist|architect|programmer|accountant|auditor|preparer|paralegal|recruiter|ambassador|attendant|driver|cook|operator|worker|producer|photographer|planner|chemist|investigator|resident|crew|shadow|co-?op|helper|contributor|TA|volunteer|captain|head|chair|therapist|pharmacist|economist|statistician|marketer|salesperson|seller|runner|teller|guide|interpreter|translator|proctor|nanny|babysitter|receptionist|secretary|treasurer|coach|referee|model|artist|chef|baker|bartender|janitor|custodian|mechanic|electrician|installer|surveyor|drafter|inspector|buyer|trader|broker|agent|scribe|phlebotomist|curator|archivist|librarian|reporter|correspondent|copywriter)s?\b/i;
const ORG=/\b(university|college|institute|laboratory|lab|labs|inc|llc|llp|ltd|co|corp|corporation|company|group|center|centre|clinic|bank|office|department|society|partners|capital|ventures|agency|hospital|school|library|studio|systems|analytics|foundation|project|alliance|association|council|services|solutions|technologies|works|home|media|review|books|club|union|institution|museum|county|advisors|associates|consultants|partners|cooperative|city of|ministry|firm|industries|logistics|robotics|health|networks|software|consulting|policy|trust|fund|market|store|restaurant|cafe|café|coffee|roasters|outfitters)\b/i;
const titleScore=t=>{
  const m=t.match(new RegExp(TITLE.source,'gi'));if(!m)return 0;
  if(/^(the )?(office|department|center|institute|university|college|school|city|county) of\b/i.test(t))return 0;
  const head=t.replace(/\s*(\(.*\)|,.*|\bof\b.*|\bfor\b.*|\b(I|II|III)$)/i,'').trim().split(/\s+/).pop()||'';
  if(/(?<!s)s$/i.test(head))return 0;
  return TITLE.test(head)?2:(ORG.test(t)?0:1);
};

// Text of one line, without dates and location, cut into candidate names.
function dissect(segs,keepAt){
  const res={parts:[],date:null,location:''};
  for(const seg of segs){
    let text=seg.text;
    let m=text.match(RANGE);
    if(m){if(!res.date)res.date={...parseDate(m[0].trim()),raw:m[0].trim()};else res.extraDate=true;text=(text.slice(0,m.index)+' | '+text.slice(m.index+m[0].length))}
    text=text.replace(/\(\s*[|]?\s*\)/g,' | ').replace(/\(([a-z0-9][^)\s]*(?:\s+[^)\s]+){2,})\)/g,' ').replace(/^[\s|,;·•—–-]+|[\s|,;·•—–-]+$/g,'').trim();
    const chunks=text.split(keepAt?/\s*[|•·;]\s*|\s+[—–-]\s+|\s*—\s*|\t/:/\s*[|•·]\s*|\s+[—–-]\s+|\s*—\s*|\t/).filter(Boolean);
    for(let chunk of chunks){
      chunk=chunk.replace(/^[\s,;:]+|[\s,;:]+$/g,'').replace(/^\(([^()]*)\)$/,'$1').trim();
      if(!chunk)continue;
      const rm=chunk.match(REMOTE);
      if(rm&&chunk.length===rm[0].length){res.location=res.location||chunk;continue}
      const lm=chunk.match(LOC_TAIL);
      if(lm){
        res.location=res.location||lm[1];
        chunk=(chunk.slice(0,lm.index)+', '+chunk.slice(lm.index+lm[0].length)).replace(/^[\s,;()]+|[\s,;()]+$/g,'').trim();
        if(!chunk)continue;
      }
      let pieces=chunk.split(/\s*,\s+/);
      for(let i=pieces.length-1;i>0;i--)if(/^(Inc|LLC|LLP|Ltd|L\.P|LP|PLLC|P\.C|Jr|Sr)\.?$/i.test(pieces[i])||/University of/.test(pieces[i-1])&&/^(Berkeley|Los Angeles|San Diego|Davis|Irvine|Santa Barbara|Santa Cruz|Riverside|Merced|Austin|Dallas|Arlington|Madison|Seattle|Boulder|Amherst|Chicago)$/.test(pieces[i])){pieces[i-1]+=', '+pieces[i];pieces.splice(i,1)}
      if(!keepAt)pieces=pieces.flatMap(p=>{const at=p.split(/\s+(?:at|@)\s+/);return at.length===2&&titleScore(at[0])?at:[p]});
      for(const p of pieces)if(p.trim())res.parts.push({text:p.trim(),line:seg.text,chunk,x:seg.x,h:seg.h});
    }
  }
  return res;
}

const field=(value,confidence,line)=>({value,confidence:Math.round(confidence*100)/100,source:{page:line.page,text:line.text}});
const BULLET=/^\s*([•▪◦●■‣⁃∙○▸➢✓*]|-\s|–\s|o\s)/;

// ---------- education ----------
const SCHOOL=/\b(University|College|Institute|School|Academy|Polytechnic|Universidad|Universidade|Université|Universität|Conservatory|Seminary)\b|\b(MIT|UCLA|Caltech|Georgia Tech|Virginia Tech|Texas A&M|UT Austin|UC [A-Z][a-z]+|SUNY [A-Z][a-z]+|LSE|NYU)\b/i;
const DEGREE=new RegExp("(?<![\\w.])(Bachelor(?:'s|’s)?(?: (?:of|in) (?:Business Administration|Applied Science|Fine Arts|Science|Arts|Engineering|Journalism|Public Health|Music|Architecture|Social Work|Commerce|Laws)(?![\\w]))?|Master(?:'s|’s)?(?: of (?:Business Administration|Public (?:Policy|Health|Administration|Affairs)|Professional Accounting|Fine Arts|Science|Arts|Engineering|Laws|Education|Accounting|Finance|Social Work|Architecture)(?![\\w]))?|Associate(?:'s|’s)? (?:(?:of|in) (?:Applied Science|Science|Arts)|[Dd]egree)|Doctor of (?:Philosophy|Medicine|Education|Pharmacy|Nursing Practice)|Juris Doctor|High School Diploma|B\\.?S\\.?B\\.?A\\.?|B\\.B\\.A\\.|BBA|B\\.?S\\.?E\\.?E?\\.?|BSN|B\\.S\\.N\\.|BFA|B\\.F\\.A\\.|B\\.?Sc\\.?|M\\.?Sc\\.?|MBA|M\\.B\\.A\\.|M\\.?Eng\\.?|B\\.?Eng\\.?|MPP|MPA|MPH|MSW|MFA|Ph\\.?\\s?D\\.?|J\\.D\\.|JD|B\\.S\\.|B\\.A\\.|M\\.S\\.|M\\.A\\.|A\\.A\\.S\\.|A\\.A\\.|A\\.S\\.|BS|BA|MS|MA|AA|AS)(?![\\w])");
const FIELD=/\b(science|sciences|engineering|economics|business|finance|accounting|accountancy|marketing|management|mathematics|statistics|physics|chemistry|biology|biochemistry|psychology|sociology|history|english|government|politics|philosophy|computer|nursing|kinesiology|journalism|communication|communications|art|arts|design|studies|education|policy|anthropology|linguistics|neuroscience|informatics|analytics|cybersecurity|technology|literature|architecture|music|theatre|theater|geography|geology|health|learning|systems|relations|advertising|epidemiology|biostatistics|justice|criminology|public health|administration|operations|research|strategy|nutrition|physiology|microbiology|genetics|ecology|forestry|agriculture|aviation|hospitality|leadership|planning|therapy|pharmacy|dentistry|law)\b/i;
const GPA=/(?:(Major|Departmental|Concentration|In-major)\s+)?(?:(?:Cumulative|Overall)\s+)?(?:G\.?P\.?A\.?)(?:\s+of)?\s*[:=\-–]?\s*([0-5]\.\d{1,3})(?:\s*(?:\/|out of)\s*([0-9]{1,2}(?:\.\d{1,2})?))?/gi;
const GPA_AFTER=/([0-5]\.\d{1,3})\s*(?:\/\s*(\d(?:\.\d{1,2})?))?\s+(Major\s+)?GPA/i;

const SUB_UNIT=s=>/\b(School|College) of\b|\bSchool$|\bProgram$|\bAcademy$/i.test(s)&&!/High School/i.test(s);
function gpas(text){
  const found=[];
  for(const m of text.matchAll(GPA))if(!m[1])found.push([m[2],m[3]||'']);
  if(!found.length&&!GPA.test(text)){const a=text.match(GPA_AFTER);if(a&&!a[3])found.push([a[1],a[2]||''])}
  GPA.lastIndex=0;return found;
}
function majorAfter(rest){
  rest=rest.replace(/^\s*\([A-Za-z.]{2,8}\)/,'');
  let s=rest.replace(/^\s*(degree\b)?\s*(in\b|,|:|—|–|-)?\s*/i,'');
  const comma=/^\s*(degree)?\s*[,:—–-]/i.test(rest),inWord=/^\s*(degree)?\s*in\b/i.test(rest);
  s=s.split(/[|•·;([]|\s[—–-]\s|\bG\.?P\.?A\b|,?\s*\b(?:Minor|Concentration|Certificate|Specialization|Track|Emphasis|with|Expected|Anticipated|Graduat\w*|Class of|Candidate|Student|summa|magna|cum laude)\b/i)[0];
  const d=s.match(RANGE);if(d)s=s.slice(0,d.index);
  s=s.split(/\.\s/)[0].replace(/[\s,.:–—-]+$/,'').trim();
  let conf=inWord||comma?0.93:0.88;
  if(s.includes(',')){
    if(/^[^,]+(, [^,]+)*,? (and|&) [^,]+$/.test(s))conf=0.6;else{if(inWord&&!/,\s*(minor|with)\b/i.test(s))return {value:s.split(',')[0].trim(),conf:0.5,split:true};s=s.split(',')[0].trim()}
  }
  if(!s||s.length>60||SCHOOL.test(s)||LOC_TAIL.test(s)||/\d/.test(s)||!/^[A-Z]/.test(s))return null;
  if(!inWord&&!FIELD.test(s))conf=comma?0.82:0.6;
  if(/hono[u]?rs|dean|scholar|distinction/i.test(s))return null;
  return {value:s,conf};
}

// The country is taken only from a place written in the entry, never from a school's name.
const PROVINCE=/\p{L},\s*(ON|BC|QC|AB|MB|SK|NS|NB|NL|PE|Ontario|British Columbia|Quebec|Alberta|Manitoba|Saskatchewan|Nova Scotia|New Brunswick)(?![\p{L}.])/u;
const US_NAMES=new Set([...US,...PLACES.slice(0,PLACES.indexOf('Wyoming')+1),'New York','New Jersey','New Hampshire','New Mexico','North Carolina','South Carolina','North Dakota','South Dakota','West Virginia','Rhode Island','D.C.','USA','United States']);
function countryOf(text){
  const plain=DEGREE.test(text),province=text.match(PROVINCE);
  if(province&&!(plain&&province[1].length===2))return 'Canada';
  const found=text.match(new RegExp(LOC_TAIL.source,'u'));
  if(!found)return '';
  const [city,region]=[found[1].slice(0,found[1].lastIndexOf(',')),found[1].slice(found[1].lastIndexOf(',')+1).trim()];
  if(DEGREE.test(city))return '';
  if(US_NAMES.has(region))return 'United States';
  return /^(UK|England|Scotland)$/.test(region)?'United Kingdom':region;
}
const TERM=/(Spring|Summer|Fall|Autumn|Winter)\s+(20\d\d)(\s*\((expected|anticipated)\))?$/i;
function education(lines,penalty){
  const entries=[];let cur=null;
  const start=()=>{cur={schools:[],degrees:[],dates:[],gpa:[],major:null,bare:[],lines:[],countries:[]};entries.push(cur)};
  for(const line of lines){
    const text=line.text,bullet=BULLET.test(text)||/^(relevant\s+)?(coursework|courses|activities|awards|thesis|hono[u]?rs|leadership|minor|concentration|societies|involvement|dean)/i.test(text);
    const d=dissect(line.segs,true);
    const schools=bullet?[]:d.parts.filter(p=>SCHOOL.test(p.text)&&!DEGREE.test(p.text.replace(/High School/,''))&&!/High School Diploma/i.test(p.text)&&p.text.length<80&&!/^(member|study|studied)\b/i.test(p.text)&&!/\b(who|the best|seeking|student at)\b/i.test(p.text));
    let degree=null;
    if(!bullet)for(const seg of line.segs){
      // Remove the place first so "Boston, MA" is never read as a Master of Arts.
      let t=seg.text.replace(new RegExp(LOC_TAIL.source,'gu'),' ');
      const m=t.match(DEGREE);
      if(!m)continue;
      const short=/^(BS|BA|MS|MA|AA|AS)$/.test(m[1]);
      if(short&&!(/^\s*(in\b|,|$)/.test(t.slice(m.index+m[1].length))||/^\s+[A-Z][a-z]/.test(t.slice(m.index+m[1].length))&&m.index<3))continue;
      let rest=t.slice(m.index+m[1].length),end=seg.x1;
      for(const next of line.segs.slice(line.segs.indexOf(seg)+1)){if(next.x-end>seg.h*2||RANGE.test(next.text))break;rest+=' '+next.text;end=next.x1}
      let value=m[1].trim();
      const named=/^(Bachelor|Master|Associate)('s|’s)?$/.test(value)&&rest.match(/^ of( [A-Z][A-Za-z]+| and| &)+/);
      if(named){value+=named[0];rest=rest.slice(named[0].length)}
      degree={value,rest};break;
    }
    const schoolHere=schools.length>0;
    if(!cur||schoolHere&&cur.schools.length&&!(schools.every(s=>SUB_UNIT(s.text))&&!d.location&&!cur.degrees.length&&!(d.date&&cur.dates.length))||degree&&cur.degrees.length)start();
    cur.lines.push(line);
    for(const s of schools)cur.schools.push({text:s.text,line});
    if(degree){
      cur.degrees.push({value:degree.value,line});
      const major=majorAfter(degree.rest);
      if(major)cur.major={...major,line};
      if(major?.split&&!/ in /.test(degree.value))cur.degrees[cur.degrees.length-1].unsure=true;
    }
    if(d.date&&!bullet)cur.dates.push({...d.date,line});
    if(!bullet)for(const seg of line.segs){const c=countryOf(seg.text);if(c)cur.countries.push({value:c,line})}
    for(const g of gpas(text))cur.gpa.push({value:g[0],scale:g[1],line});
    const tagged=text.match(/\bMajor\s*(?:in|:)\s*([A-Z][^|;,•·(]+)/)||text.match(/^([A-Z][A-Za-z& ]+?)\s+[Mm]ajor\b/);
    if(tagged&&!cur.major)cur.major={value:tagged[1].trim(),conf:0.9,line};
    else if(!bullet&&!degree&&!schoolHere&&!d.date&&line.segs.length===1&&FIELD.test(text)&&/^[A-Z][A-Za-z&]*( (and |of |& )?[A-Z&][A-Za-z]*){0,4}$/.test(text))cur.bare.push({value:text,line});
  }
  let previous=null;
  return entries.map(e=>{
    const main=e.schools.filter(s=>!SUB_UNIT(s.text));
    const named=main.filter(s=>/University|College|Institute|Universi/i.test(s.text));
    const pool=named.length?named:main.length?main:e.schools;
    let school=pool.length?field(pool[0].text,penalty*(pool.length>1?0.5:0.95),pool[0].line):null;
    if(!school&&e.degrees.length&&previous)school={...previous,confidence:Math.min(previous.confidence,0.8*penalty)};
    if(!school&&!e.degrees.length)return null;
    previous=school||previous;
    const r={};
    if(school)r.school=school;
    if(new Set(e.countries.map(c=>c.value)).size===1)r.schoolCountry=field(e.countries[0].value,penalty*0.85,e.countries[0].line);
    if(e.degrees.length)r.degree=field(e.degrees[0].value,penalty*(e.degrees[0].unsure?0.6:0.95),e.degrees[0].line);
    if(e.major)r.major=field(e.major.value,penalty*e.major.conf,e.major.line);
    else if(e.degrees.length&&e.bare.length===1&&!/ of (Public|Business)/.test(e.degrees[0].value))r.major=field(e.bare[0].value,penalty*0.8,e.bare[0].line);
    const ranges=e.dates.filter(d=>d.range),singles=e.dates.filter(d=>!d.range);
    const date=ranges[0]||singles[0],sure=penalty*(e.dates.length>1?0.5:0.95);
    if(date){
      if(date.start)r.startDate=field(date.start,sure,date.line);
      if(date.end)r.endDate=field(date.end,sure,date.line);
      const term=date.raw.match(TERM);
      if(term)r.graduationTerm=field(term[1][0].toUpperCase()+term[1].slice(1).toLowerCase()+' '+term[2],sure,date.line);
    }
    const values=new Set(e.gpa.map(g=>+g.value));
    if(values.size===1){const g=e.gpa[0];r.gpa=field(g.value,penalty*0.97,g.line);if(g.scale)r.gpaScale=field(g.scale,penalty*0.97,g.line)}
    return r;
  }).filter(Boolean);
}

// ---------- experience ----------
function isHeader(line,d){
  const t=line.text;
  if(BULLET.test(t))return false;
  if(d.date)return t.length<170;
  if(d.location&&t.length<130)return true;
  if(t.length>95||/[.!?]$/.test(t)&&!/\b(Inc|Co|Corp|Ltd)\.$/.test(t))return false;
  if(/^[a-z]/.test(t))return false;
  const words=t.split(/\s+/),caps=words.filter(w=>/^[\p{Lu}\d(&]/u.test(w)).length;
  return words.length<=12&&caps/words.length>=0.5||line.segs.length>1;
}
const COLUMN_WORD=/^(employer|organi[sz]ation|company|laboratory|group|institution|position( and work)?|role|title|degree|dates?|period|location|gpa|work|description)$/i;
const isSentence=t=>/\.$/.test(t)&&t.split(/\s+/).length>2&&!/\b(Inc|Co|Corp|Ltd|L\.P|P\.C|Jr|Sr)\.$/i.test(t);
function experience(lines,penalty){
  const blocks=[],edge=Math.max(0,...lines.flatMap(l=>l.segs.map(g=>g.x1)));let block=null,prev=null,bulletX=null,headerX=null;
  const open=()=>{block={parts:[],date:null,location:'',lines:[],dateLine:null,locLine:null};blocks.push(block)};
  for(const line of lines){
    if(line.segs.length>1&&line.segs.every(g=>COLUMN_WORD.test(g.text)))continue;
    const d=dissect(line.segs),gap=prev&&prev.page===line.page?prev.y-line.y:0;
    const bulletLike=BULLET.test(line.text);
    if(bulletLike){bulletX=line.segs[0].x;block=null;prev=line;continue}
    // Wrapped bullet text is indented past the glyph.
    if(bulletX!==null&&line.segs[0].x>bulletX+3&&!d.date){prev=line;continue}
    if(!isHeader(line,d)){block=null;prev=line;continue}
    const contentX=(line.segs.find(g=>!DATE_ONLY(g.text))||line.segs[0]).x;
    if(headerX!==null&&!d.date&&!d.location&&line.segs.length===1&&contentX>headerX+6){block=null;prev=line;continue}
    bulletX=null;headerX=contentX;
    const title=b=>b.parts.some(p=>titleScore(p.text));
    if(!block||gap>line.h*2.6||d.date&&block.date||block.date&&title(block)&&block.parts.some(p=>!titleScore(p.text)&&!block.parts.some(t=>titleScore(t.text)&&t.chunk===p.chunk))&&d.parts.length)open();
    block.lines.push(line);
    for(const p of d.parts.filter(p=>!isSentence(p.text)))block.parts.push({...p,src:line,flush:p.x>line.segs[0].x+150&&line.segs.some(g=>g.x===p.x&&g.x1>edge-6)});
    if(d.date&&!block.date){block.date=d.date;block.dateLine=line}
    if(d.location&&!block.location){block.location=d.location;block.locLine=line}
    else if(d.location&&d.location!==block.location)block.places=true;
    prev=line;
  }
  // A header line pair split by wide spacing belongs together: merge an undated block into the next one.
  for(let i=blocks.length-2;i>=0;i--){
    const a=blocks[i],b=blocks[i+1],between=lines.indexOf(b.lines[0])-lines.indexOf(a.lines[a.lines.length-1]);
    const tail=a.lines[a.lines.length-1],head=b.lines[0],tight=tail.page!==head.page||tail.y-head.y<=head.h*1.7;
    if(!a.date&&between===1&&tight&&a.parts.length+b.parts.length<=3){
      b.parts=[...a.parts,...b.parts];b.lines=[...a.lines,...b.lines];
      if(!b.location){b.location=a.location;b.locLine=a.locLine}blocks.splice(i,1);
    }
  }
  const out=[];let previous=null,titleFirst=null,employer=null;
  const role=b=>b&&b.date&&b.parts.length===1&&titleScore(b.parts[0].text)===2;
  for(const [at,b] of blocks.entries()){
    if(b.date&&b.parts.length&&!b.parts.some(p=>titleScore(p.text))&&role(blocks[at+1])){
      const p=b.parts.find(p=>ORG.test(p.text))||b.parts[0];
      employer={company:field(p.text,0.85*penalty,p.src)};
      if(b.location)employer.location=field(b.location,0.85*penalty,b.locLine);
      previous=employer;continue;
    }
    if(!b.date&&!(b.parts.some(p=>titleScore(p.text)===2)&&b.parts.length>=2))continue;
    const scored=b.parts.map((p,i)=>({...p,i,t:titleScore(p.text),o:ORG.test(p.text)?1:0}));
    if(!scored.length)continue;
    let title=null,company=null,tc=0,cc=0;
    const strong=scored.filter(p=>p.t===2&&!p.o),titles=strong.length?strong:scored.filter(p=>p.t);
    if(titles.length===1){title=titles[0];tc=0.93}
    else if(titles.length>1){
      const ranked=[...titles].sort((a,b)=>(b.t-b.o)-(a.t-a.o));
      title=ranked[0];tc=ranked[0].t-ranked[0].o>ranked[1].t-ranked[1].o?0.82:0.5;
    }
    const rest=scored.filter(p=>p!==title),orgs=rest.filter(p=>p.o);
    if(title){
      if(orgs.length===1){company=orgs[0];cc=0.92}
      else if(rest.length===1){company=rest[0];cc=0.85}
      else if(rest.length){
        const near=rest.filter(p=>!p.flush),one=near.length&&near.every(p=>p.chunk===near[0].chunk);
        company=orgs[0]||near[0]||rest[0];cc=one?0.82:0.5;
      }
      if(rest.length)titleFirst=titleFirst??title.i<rest[0].i;
    }else if(scored.length===2&&orgs.length===1){
      company=orgs[0];cc=0.82;title=scored.find(p=>p!==company);tc=0.6;
    }else if(scored.length===2&&titleFirst!==null){
      title=scored[titleFirst?0:1];company=scored[titleFirst?1:0];tc=cc=0.6;
    }else if(scored.length===1&&scored[0].o){company=scored[0];cc=0.8}
    if(title&&company){
      const tail=scored.filter(p=>p.chunk===title.chunk&&p.i>title.i),first=b.lines.indexOf(company.src);
      if(tail.length&&company.chunk!==title.chunk&&!company.flush&&(company.o||first<b.lines.indexOf(title.src))&&title.chunk.startsWith(title.text+',')){title={...title,text:title.chunk};cc=Math.max(cc,0.85)}
    }
    let inherited=false;
    if(!company&&title&&previous?.company&&scored.length===1&&b.date){company={text:previous.company.value,src:null};cc=0.8;inherited=true}
    if(!title&&!company)continue;
    const line=b.lines[0],k=penalty*(b.date?1:0.8);
    const r={};
    if(company)r.company=inherited?{...previous.company,confidence:0.8*penalty}:field(company.text,cc*k,company.src);
    if(title)r.jobTitle=field(title.text,tc*k,title.src);
    if(b.location&&!b.places)r.location=field(b.location,0.92*k,b.locLine);
    else if(inherited&&previous.location)r.location={...previous.location,confidence:0.8*penalty};
    if(b.date){
      if(b.date.start)r.startDate=field(b.date.start,0.95*penalty,b.dateLine);
      if(b.date.end)r.endDate=field(b.date.end,0.95*penalty,b.dateLine);
      if(b.date.current)r.current=field(true,0.95*penalty,b.dateLine);
    }
    previous=r;out.push(r);
  }
  return out;
}

// ---------- document ----------
function parse(pages){
  const result={education:[],experience:[],warnings:[]};
  const collected=[];const state={M:null,L:null,R:null};let chars=0;
  const heights=[];
  for(const p of pages)for(const f of fragments(p)){chars+=f.s.length;for(let i=0;i<f.s.length;i+=8)heights.push(f.h)}
  if(chars<40){result.warnings.push('No selectable text. This looks like a scanned or image-only PDF.');return result}
  const body=heights.sort((a,b)=>a-b)[heights.length>>1];
  const weight=new Map();for(const p of pages)for(const f of fragments(p))weight.set(f.font,(weight.get(f.font)||0)+f.s.length);
  const bodyFont=[...weight].sort((a,b)=>b[1]-a[1])[0][0];
  let headStyle=null;
  pages.forEach((page,index)=>{
    for(const stream of streams(page,body)){
      let key=stream.key;
      for(const row of stream.rows){
        let segs=row.segs;if(!segs.length)continue;
        const first=segs[0],caps=first.text===first.text.toUpperCase();
        const kind=headingKind(first.text,caps||first.h>body*1.05);
        if(kind&&(segs.length===1||caps||first.h>body*1.05||kind!=='other'&&segs[1].x-first.x1>20)){
          state[key]={kind,id:collected.length};
          if(kind!=='other')collected.push({kind,lines:[],penalty:1});
          state[key].group=kind==='other'?null:collected[collected.length-1];
          if(first.h>body*1.05||first.font!==bodyFont)headStyle={h:first.h,x:first.x,caps,font:first.font};
          segs=segs.slice(1);
        }else if(headStyle&&segs.length===1&&first.font===headStyle.font&&Math.abs(first.h-headStyle.h)<0.3&&Math.abs(first.x-headStyle.x)<3&&caps===headStyle.caps&&first.text.split(/\s+/).length<=6&&!/[\d,|@]/.test(first.text)&&!SCHOOL.test(first.text)&&!TITLE.test(first.text)&&(first.h>body*1.05||!ORG.test(first.text))){
          const group={kind:'unknown',lines:[],penalty:0.5};collected.push(group);state[key]={kind:'unknown',group};continue;
        }
        if(!segs.length)continue;
        // A page without the split continues the last main section.
        const at=state[key]?.group;
        if(at)at.lines.push({segs,text:segs.map(s=>s.text).join('  '),y:row.y,h:row.h,page:index+1});
      }
    }
  });
  for(const g of collected){
    if(g.kind==='education')result.education.push(...education(g.lines,g.penalty));
    else if(g.kind==='experience')result.experience.push(...experience(g.lines,g.penalty));
    else{
      const found=experience(g.lines,g.penalty).filter(r=>r.company&&r.jobTitle&&(r.startDate||r.endDate));
      result.experience.push(...found);
    }
  }
  if(!collected.length)result.warnings.push('No education or experience headings were recognised.');
  return result;
}
// Read a PDF.js document into the plain shape parse() takes. Annotations and links are never followed.
async function read(doc,limit=5){
  const pages=[];
  for(let n=1;n<=Math.min(doc.numPages,limit);n++){
    const page=await doc.getPage(n),view=page.getViewport({scale:1}),content=await page.getTextContent();
    pages.push({width:view.width,height:view.height,items:content.items.slice(0,6000).map(i=>({str:i.str,transform:i.transform,width:i.width,height:i.height,fontName:i.fontName}))});
    page.cleanup();
  }
  return pages;
}
// Profile rows in the extension's shape, keeping only values at or above the threshold.
const SHAPE={education:'school schoolCountry degree major startDate endDate graduationTerm gpa gpaScale',experience:'company jobTitle location startDate endDate current description'};
function toProfile(result,threshold=PREFILL){
  const rows=(list,shape)=>list.map(r=>Object.fromEntries(shape.split(' ').map(k=>[k,r[k]?.confidence>=threshold?r[k].value:k==='current'?false:'']))).filter(r=>r.school||r.company);
  const latest=list=>list.map((r,i)=>[r,i]).sort((a,b)=>(b[0].current?'9999':b[0].endDate||'').localeCompare(a[0].current?'9999':a[0].endDate||'')||a[1]-b[1]).map(x=>x[0]);
  return {education:latest(rows(result.education,SHAPE.education)),experience:latest(rows(result.experience,SHAPE.experience))};
}
const api={parse,read,toProfile,PREFILL};
globalThis.FWResumeSections=api;
if(typeof module!=='undefined')module.exports=api;
})();
