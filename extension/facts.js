// Questions the profile already settles, however the employer words them: school, graduation, GPA bands,
// enrolment, home, the job's own location and what to be called. Every answer comes from a saved fact.
(()=>{
'use strict';
if(globalThis.FWFacts)return;
const {norm,clean,matches,aliases,school:schoolHit}=FWPolicy,{core,nationsIn,kindOf}=FWBank;
const months='january february march april may june july august september october november december'.split(' ');
const title=s=>s[0].toUpperCase()+s.slice(1);
const seasons={spring:[1,6],summer:[6,8],fall:[9,12],autumn:[9,12],winter:[12,12]};
// "December 2027 - June 2028", "Spring/Summer 2028", "2029 or later" as months counted from year 0.
function span(raw){
  const s=norm(String(raw).replace(/\b(\d\d?)\/(20\d\d)\b/g,(m,a,y)=>+a>0&&+a<13?months[a-1]+' '+y:m).replace(/\+/g,' or later ')),found=[];
  let open=[];
  for(const t of s.split(' ')){
    const m=t.length>2?months.findIndex(x=>x===t||t.length<5&&x.startsWith(t.slice(0,3))&&(x.startsWith(t)||t==='sept')):-1;
    if(m>=0)open.push([m+1,m+1]);
    else if(seasons[t])open.push(seasons[t]);
    else if(/^20\d\d$/.test(t)){
      const y=+t*12;
      for(const [a,b] of open.length?open:[[1,12]])found.push([y+a,y+b]);
      open=[];
    }
  }
  if(!found.length||open.length)return null;
  let lo=Math.min(...found.map(x=>x[0])),hi=Math.max(...found.map(x=>x[1]));
  if(/\b(?:before|prior to|earlier than)\b/.test(s)){hi=lo-1;lo=-Infinity}
  else if(/\b(?:or|and) (?:earlier|before|prior)\b/.test(s))lo=-Infinity;
  else if(/\b(?:or|and) (?:later|after|beyond|onwards?)\b|\bonwards?\b/.test(s))hi=Infinity;
  else if(/\b(?:after|later than|beyond)\b/.test(s)){lo=hi+1;hi=Infinity}
  return [lo,hi];
}
const code=v=>{const m=/^(20\d\d)-(\d\d)/.exec(v||'');return m?+m[1]*12+ +m[2]:null};
function study(p,now=new Date()){
  const rows=Array.isArray(p.education)?p.education:[],end=code(p.expectedGraduation)||code(rows.length===1?rows[0]?.endDate:'');
  const on=(p.student===true||p.student==='Yes')&&end&&end>=now.getFullYear()*12+now.getMonth()+1;
  const row=rows.length===1?rows[0]:rows.find(r=>code(r?.endDate)===end)||null;
  return on&&row?{...row,end,level:level(row.degree)||level(p.degreeLevel)}:null;
}
const levels={high:/\bhigh school\b|\bsecondary (?:school|education)\b|\bged\b|\bhs diploma\b/,associate:/\bassociates?\b/,bachelor:/\bbachelors?\b|\bundergraduate\b|\bundergrad\b|\bb ?(?:a|s|sc|eng)\b/,
  master:/\bmasters?\b|\bmba\b|\bm ?(?:s|sc|eng)\b|(?<!under)(?<!under )(?<!post )\bgraduate (?:degree|program|student|school)\b/,doctor:/\bph ?d\b|\bdoctora\w*\b|\bdoctor of\b/};
const said=t=>Object.keys(levels).filter(k=>levels[k].test(norm(t)));
const level=t=>{const l=said(t||'');return l.length===1?l[0]:''};
const numbers=s=>(String(s).replace(/(?:out of|on an?|\/)\s*\d(?:\.\d+)?(?:\s*scale)?/gi,' ').match(/\d(?:\.\d+)?/g)||[]).map(Number);
function band(label){
  const n=numbers(label),s=norm(label);
  if(!n.length||n.length>2||n.some(x=>x>5))return null;
  if(n.length===2)return [Math.min(...n),Math.max(...n)];
  if(/\b(?:below|under|less|lower)\b/.test(s)||/<|≤/.test(label))return [-1,/\bor (?:below|less|lower|under)\b|≤/.test(s+label)?n[0]:n[0]-1e-9];
  if(/\b(?:above|over|higher|greater|more|least)\b/.test(s)||/[+>≥]/.test(label))return [/\b(?:above|over|greater than|more than)\b/.test(s)&&!/\bor (?:above|over|more)\b/.test(s)||/>/.test(label)?n[0]+1e-9:n[0],9];
  return [n[0],n[0]];
}
const usStates=FWPolicy.stateNames;
const metros={'new york':'NY',nyc:'NY',brooklyn:'NY',manhattan:'NY','san francisco':'CA','bay area':'CA','los angeles':'CA','san diego':'CA','san jose':'CA','palo alto':'CA','menlo park':'CA','mountain view':'CA',sunnyvale:'CA',
  chicago:'IL',boston:'MA',austin:'TX',dallas:'TX',houston:'TX',seattle:'WA',bellevue:'WA',denver:'CO',boulder:'CO',atlanta:'GA',miami:'FL',philadelphia:'PA',pittsburgh:'PA','washington dc':'DC',phoenix:'AZ',portland:'OR','salt lake city':'UT',nashville:'TN',minneapolis:'MN',detroit:'MI'};
const word=(s,w)=>(' '+s+' ').includes(' '+w+' ');
// Is the student there? null when the place isn't one Fieldwork recognizes.
function here(place,p){
  if(/\b(?:north america|americas)\b/i.test(place)&&['us','ca','mx'].includes(nationsIn(String(p.country||'').replace(/^us$/i,'USA'))[0]))return true;
  const s=norm(place),home=(aliases(p.state,'state')[0]||'').toUpperCase(),city=norm(p.city);
  if(!home||!city)return null;
  if(word(s,city))return true;
  const named=usStates.filter(([a,b])=>word(s,norm(b))||new RegExp('(?:,\\s*|\\()'+a+'\\b').test(place)).map(x=>x[0]);
  const towns=Object.keys(metros).filter(m=>word(s,m)).map(m=>metros[m]);
  if(named.includes(home)&&!towns.length&&!/\b(?:area|metro|city)\b/.test(s))return true;
  if(towns.includes(home)||named.includes(home))return null;
  if(towns.length||named.length)return false;
  const n=nationsIn(place),mine=nationsIn(String(p.country||'').replace(/^us$/i,'USA'))[0];
  return n.length&&mine?n.includes(mine):null;
}
const others=/\b(?:spouse|partner|parents?|guardian|relative|family|reference|recommend\w*|advis[eo]r|supervisor|manager|emergency|employees? name|recruiter|professor|colleague|friend|referr\w*)\b/;
function read(raw,ctx){
  const q=norm(core(raw)),all=norm(raw),opts=(ctx.options||[]).map(o=>clean(o.label)),yn=['yes','no'].every(k=>opts.some(o=>kindOf(o)===k));
  if(!q||q.length>420||others.test(q)||ctx.record||/^if\b.{0,70}\b(?:other|others|not listed|different|not (?:in|on) the list)\b/.test(q))return '';
  const asks=/\?|^(?:please |what|which|when|where|select|provide|enter|list|indicate|expected|anticipated|your|current|preferred)/i.test(raw)||q.length<70;
  if(!asks)return '';
  // What to be called.
  if(q.length<130&&/\b(?:preferred|chosen|nickname|go by|goes by|call you|be called)\b/.test(q)&&/\bname\b|\bcall|\bgo by\b/.test(q)&&!/\bpronunciation|\bpronounce/.test(q))return /\blast\b|\bsurname\b/.test(q)?'calledLast':/\bfull\b/.test(q)?'calledFull':'calledFirst';
  if(q.length<90&&/^(?:(?:what is |please (?:enter|provide|type) )?(?:your )?)(?:full )?(?:legal )?(?:first and last |full )?name(?: as it appears on .{3,40})?$/.test(q)&&/\bfull|\blegal|\bfirst and last/.test(q))return 'legalName';
  if(yn){
    if(/\b(?:gpa|grade point)\b/.test(q)&&numbers(core(raw)).length===1&&/\b(?:above|higher|least|minimum|greater|over|more)\b|\+/.test(q+raw))return 'gpaAtLeast';
    if(/\b(?:enrolled|pursuing|student|studying|graduat\w*|working towards?|degree seeking)\b/.test(q)&&/\b(?:are|do|will|is|have) (?:you|your)\b/.test(q)&&!/\b(?:high school|abroad|recent(?:ly)?|already|willing|interested|clubs?|organi[sz]ations?|visa|sponsor\w*|experience|gpa)\b/.test(q))return 'studying';
    if(/\b(?:are|do) you\b.{0,30}\b(?:based|located|living|live|reside|residing)\b/.test(q))return 'livesIn';
    return '';
  }
  if(/\b(?:c?gpa|grade point average)\b/.test(q)&&!/\b(?:high school|minimum|major gpa|not|why|explain|scale)\b/.test(q)&&q.length<150)return 'gpa';
  if(/\bgraduat\w*\b/.test(q)&&!/\b(?:after|since|upon|before|following|post) (?:your )?graduat\w*|\bhigh school\b|\b(?:in|about|toward) .{0,60}\bafter\b|\bgraduate (?:school|program|degree|studies|student)\b|\bdid you\b|\binterest|\bwhy\b|\bfull ?time (?:offer|role)\b/.test(q)&&
     /\b(?:when|date|expected?|anticipated|month|year|term|semester|quarter|class of|expect)\b/.test(q)&&q.length<260)
    return /\byear\b/.test(q)&&!/\bmonth\b|\bdate\b|\bterm\b|\bsemester\b/.test(q)?'gradYear':/\bmonth\b/.test(q)&&!/\byear\b|\bdate\b/.test(q)?'gradMonth':'gradDate';
  if(/\b(?:highest|most advanced)\b/.test(q)&&/\b(?:degree|education\w*|qualification|study)\b/.test(q))return /\b(?:completed?|achieved?|obtained?|earned|attained?|received|hold)\b/.test(q)&&!/\b(?:pursuing|progress|expected|current\w*|or are)\b/.test(q)?'degreeDone':'';
  if(/\b(?:degree|level of (?:study|education)|education level|academic level|type of program)\b/.test(q)&&/\b(?:pursuing|currently|enrolled|working towards?|seeking|studying|in progress|current|obtaining)\b/.test(q)&&!/\b(?:when|graduat\w*|major|field|minimum|why|how|year of)\b/.test(q)&&q.length<170)return 'degreeNow';
  if(/\b(?:year|class standing|academic standing|school year)\b/.test(q)&&/\b(?:in school|study|studies|university|college|standing|academic)\b/.test(q)&&opts.some(o=>/\b(?:junior|sophomore|third year)\b/i.test(o)))return 'standing';
  if(/\b(?:majors?|majoring|fields? of study|area of study|course of study|discipline)\b/.test(q)&&!/\b(?:minor|second(?:ary)?|double|gpa|why|how|experience|graduat\w*|when|master|phd|other than)\b/.test(q)&&q.length<130)return 'major';
  if(/\b(?:university|college|school|institution)\b/.test(q)&&/\b(?:attend\w*|name|which|what|enrolled|current|studying)\b|^(?:your )?(?:university|college|school)\b/.test(q)&&!/\b(?:high school|city|location|located|major|degree|gpa|when|graduat\w*|email|address|year|clubs?|organi[sz]ations?|state|country|career|agreement|course\w*)\b/.test(q)&&q.length<130)return 'school';
  if(q.length<150&&/\b(?:which|what|select|where)\b|^(?:job )?location/.test(q)&&/\b(?:locations?|office|city|hub|site|country)\b/.test(q)&&/\bappl(?:y|ying|ied)\b/.test(q)&&opts.length)return 'jobSite';
  if(q.length<170&&!/\b(?:office|job|role|position|relocat\w*|willing|prefer\w*|work(?:ing)? from|plan\w*|apply\w*|company|birth|born|citizen\w*|passport|able|remote\w*)\b/.test(q)&&
    (/\b(?:where|what|which|select|provide|indicate|enter|list)\b.{0,60}\b(?:located|based|live|living|reside|residing|residence|current (?:location|city|state|country))\b/.test(q)||/^(?:current|your|home) (?:location|city|state|country)(?: \w+){0,6}$/.test(q)||/^(?:city|state|country)(?: (?:and|or) (?:city|state|country|region))* (?:of residence|you (?:live|reside) in)$/.test(q)))
    return /\bcountry\b/.test(q)&&!/\b(?:city|state)\b/.test(q)?'homeCountry':/\bstate\b|\bprovince\b/.test(q)&&!/\bcity\b/.test(q)?'homeState':'home';
  if(q.length<120&&!yn&&/\b(?:current|most recent|present|latest|most recently)\b/.test(q)&&!/\b(?:why|how|address|phone|salary|when|start|end|years?|describe|responsib\w*|manager|interview\w*)\b/.test(q)){
    if(/\b(?:job )?title\b|\bposition\b|\brole\b/.test(q)&&!/\bcompany\b|\bemployer\b/.test(q))return 'lastTitle';
    if(/\b(?:company|employer|organi[sz]ation|worked)\b/.test(q)&&!/\btitle\b|\brole\b/.test(q))return 'lastEmployer';
  }
  return '';
}
const show=(end,part)=>{const y=Math.floor((end-1)/12),m=(end-1)%12;return part==='year'?String(y):part==='month'?title(months[m]):title(months[m])+' '+y};
// "Website or GitHub", "Portfolio / LinkedIn": any one of the named links answers it. First named, first used.
function links(raw,p){
  const q=norm(raw).replace(/\b(?:url|urls|link|links|profile|page|personal|your|professional|please|share|provide|a|the|to|optional|etc)\b/g,' ').replace(/\s+/g,' ').trim();
  if(!/^(?:(?:web ?site|git ?hub|portfolio|linked ?in|blog|or|and|other)(?: |$)){1,8}$/.test(q))return '';
  const named=[...q.matchAll(/web ?site|git ?hub|portfolio|linked ?in/g)].map(m=>m[0].replace(' ',''));
  if(named.length<2)return /^other web ?site$/.test(q)&&p.portfolio!==p.website?p.portfolio||'':'';
  return named.map(k=>p[k]).find(Boolean)||'';
}
function resolve(raw,p,ctx={}){
  if(!p?.answers?.confirmed)return null;
  const link=['text','url',''].includes(ctx.kind||'')&&links(raw,p);
  if(link)return {concept:'link',value:link,basis:'One of the links you saved',check:false};
  const c=read(raw,ctx),kind=ctx.kind||'',s=study(p);
  if(!c)return null;
  const yes=(v,basis)=>v==null?null:{concept:c,value:v?'Yes':'No',basis,check:true};
  const give=(value,basis,check=true)=>value?{concept:c,value:String(value),basis,check}:null;
  const last=(Array.isArray(p.experience)?p.experience:[]).find(r=>r?.current)||(p.experience?.length===1?p.experience[0]:null);
  switch(c){
    case 'calledFirst':return give(p.preferredName||p.firstName,p.preferredName?'Your preferred name':'Your first name');
    case 'calledLast':return give(p.lastName,'Your last name');
    case 'calledFull':return give(clean((p.preferredName||p.firstName||'')+' '+(p.lastName||'')),'Your name');
    case 'legalName':return give(p.fullName||p.firstName&&p.lastName&&p.firstName+' '+p.lastName,'Your name');
    case 'lastEmployer':return give(last?.company||p.company,'Your latest job');
    case 'lastTitle':return give(last?.jobTitle||p.jobTitle,'Your latest job');
    case 'home':case 'homeState':case 'homeCountry':{
      if(!p.city||!p.state||(n=>n.length&&!n.includes(nationsIn(String(p.country||'').replace(/^us$/i,'USA'))[0]))(nationsIn(core(raw))))return null;
      const st=usStates.find(x=>aliases(p.state,'state').includes(norm(x[1])));
      if(ctx.options?.length||kind==='combo')return give([p.city,p.state,p.country].map(clean).join(', '),'Your address');
      return give(c==='homeCountry'?p.country:c==='homeState'?st?.[1]||p.state:p.city+', '+p.state,'Your address');
    }
    case 'livesIn':{
      const q=norm(raw);
      if(/\b(?:or|and|if not)\b.{0,50}\b(?:relocat\w*|willing|open to|plan\w*|able|prepared)\b|\bplan (?:on|to)\b/.test(q)){
        if(here(core(raw),p)===true)return yes(true,'From your address');
        return p.answers.relocate==='Yes'?{...yes(true,'You will relocate'),value:'Relocate'}:null;
      }
      if(/\bjob s? ?location\b|\bcommut\w*|\bmiles\b/.test(q)&&here(core(raw),p)===null)return null;
      return yes(here(core(raw).replace(/\bEastern time.*$/i,''),p),'From your address');
    }
    case 'jobSite':return give(clean(ctx.place),'This job’s own location');
  }
  if(!s)return null;
  switch(c){
    case 'school':return give(s.school,'Your school');
    case 'major':return give(s.major,'Your major');
    case 'degreeNow':return give(ctx.options?.length||kind==='combo'?s.level:clean(s.degree)+(s.major&&!norm(s.degree).includes(norm(s.major))?' in '+s.major:''),'The degree you are studying for');
    case 'degreeDone':return p.education.length===1&&s.level==='bachelor'?give(kind==='text'?'High school diploma':'high','Your degree is not finished yet'):null;
    case 'gpa':return give(s.gpa&&(!s.gpaScale||+s.gpaScale===4)?s.gpa:'','Your GPA');
    case 'gpaAtLeast':{const n=numbers(core(raw))[0];return s.gpa&&(!s.gpaScale||+s.gpaScale===4)&&n<=4?yes(+s.gpa>=n,'From your GPA'):null}
    case 'gradYear':return give(ctx.options?.length||kind==='combo'?p.expectedGraduation||s.endDate:show(s.end,'year'),'Your graduation date',false);
    case 'gradMonth':return give(show(s.end,'month'),'Your graduation date',false);
    case 'gradDate':{
      const iso=p.expectedGraduation||s.endDate;
      // A calendar wants a day. The last of the month is always true for that month.
      if(kind==='date')return give(iso.slice(0,7)+'-'+new Date(+iso.slice(0,4),+iso.slice(5,7),0).getDate(),'Your graduation month, last day');
      if(kind==='number')return null;
      return give(kind==='month'||kind==='combo'||ctx.options?.length?iso.slice(0,7):show(s.end),'Your graduation date',false);
    }
    case 'standing':return s.level==='bachelor'?give(s.end,'From your graduation date'):null;
    case 'studying':{
      const text=core(raw),q=norm(text),want=said(text).filter(l=>l!=='high'),dates=span(text),in4=!dates||s.end>=dates[0]&&s.end<=dates[1];
      if(want.length&&!want.includes(s.level))return yes(false,'From your degree');
      if(/\b(?:20\d\d)\b/.test(q)&&!dates)return null;
      if(!in4)return yes(false,'From your graduation date');
      const field=/\b(?:degree|program\w*|major|bachelors?|masters?|phd|student|studying|majoring)\b.{0,60}?\b(?:in|studying|majoring in)\b (?!the\b|a\b|an\b|good\b|20|spring\b|summer\b|fall\b|winter\b|january\b|may\b|june\b|december\b|(?:your|college|university)\b)(.{4,})/.exec(q)?.[1]||
        (/\b(?:computer science|engineering|mathematics|statistics|finance|economics|accounting|marketing|design|stem|business)\b/.test(q)?q:'');
      if(field&&!(s.major&&word(field,norm(s.major))))return null;
      if(/\breturn\w*\b/.test(q)){
        const year=/\b20\d\d\b/.exec(ctx.job||'')?.[0]||new Date().getFullYear()+(new Date().getMonth()>7?1:0);
        return s.end>year*12+8?yes(true,'You graduate after the internship'):null;
      }
      return yes(true,'From your enrolment');
    }
  }
  return null;
}
const only=l=>l.length===1?l[0]:null;
const narrow=(list,want)=>{
  const hit=list.filter(x=>x.b&&want>=x.b[0]&&want<=x.b[1]).sort((a,b)=>a.b[1]-a.b[0]-(b.b[1]-b.b[0]));
  return hit.length&&(hit.length===1||hit[0].b[1]-hit[0].b[0]<hit[1].b[1]-hit[1].b[0])?hit[0].o:null;
};
function pick(options,c,value){
  const opts=options.map(o=>({o,l:clean(o.label||o.value),n:norm(o.label||o.value)})).filter(x=>x.n&&!/^(?:other|select|choose|please select|none|n a|not applicable)\b/.test(x.n));
  const exact=()=>only(opts.filter(x=>x.n===norm(value)))?.o||null;
  switch(c){
    case 'gradDate':case 'gradYear':{
      const want=code(value);
      if(!want)return null;
      const list=opts.map(x=>({...x,b:span(x.l)})),hit=narrow(list,want);
      if(hit||list.some(x=>x.b&&want>=x.b[0]&&want<=x.b[1]))return hit;
      // Lists of graduation rounds (June, December) mean the round that follows.
      const next=list.filter(x=>x.b&&x.b[0]===x.b[1]);
      return next.length>2?only(next.filter(x=>x.b[0]>want&&x.b[0]-want<=2))?.o||null:null;
    }
    case 'gradMonth':return only(opts.filter(x=>matches(x.l,value,'month')))?.o||null;
    case 'gpa':return narrow(opts.map(x=>({...x,b:band(x.l)})),+value);
    case 'degreeNow':{
      const hit=opts.filter(x=>said(x.l).includes(value)&&!/\b(?:completed|obtained|graduated)\b/.test(x.n));
      return (only(hit)||only(hit.filter(x=>said(x.l).length===1))||only(hit.filter(x=>/\b(?:pursuing|current\w*|progress|enrolled)\b/.test(x.n))))?.o||null;
    }
    case 'degreeDone':return (only(opts.filter(x=>/\bsome (?:college|university)\b/.test(x.n)))||only(opts.filter(x=>levels.high.test(x.n)&&!/\bno high|\bless than|\bsome high|\bwithout\b/.test(x.n))))?.o||null;
    case 'standing':{
      const now=new Date(),left=Math.ceil((+value-(now.getFullYear()*12+now.getMonth()+1))/12);
      const name=[null,/\bsenior\b|\b(?:fourth|4th|final) year\b/,/\bjunior\b|\b(?:third|3rd) year\b/,/\bsophomore\b|\b(?:second|2nd) year\b/,/\bfreshman\b|\b(?:first|1st) year\b/][left];
      return name?only(opts.filter(x=>name.test(x.n)&&!/\bmaster|\bph ?d|\bmba|(?<!under)(?<!under )graduate\b/.test(x.n)))?.o||null:null;
    }
    case 'school':{const i=schoolHit(opts.map(x=>x.l),value);return i<0?null:opts[i].o}
    case 'major':return exact()||only(opts.filter(x=>word(x.n,norm(value))))?.o||null;
    case 'home':case 'homeState':case 'homeCountry':{
      const [city,state,country]=value.split(', '),bare=x=>x.l.replace(/^\(?(?:US|USA|U\.S\.|United States)\)?\s*[-–:,]?\s+/,''),st=opts.filter(x=>matches(bare(x),state,'state'));
      return (only(opts.filter(x=>word(x.n,norm(city))&&(x.n===norm(city)||aliases(state,'state').some(a=>word(x.n,a)))))||only(st)||only(opts.filter(x=>matches(x.l,country,'country')))||(st.length?null:only(opts.filter(x=>bare(x)!==x.l&&norm(bare(x))==='other'))))?.o||null;
    }
    case 'jobSite':{
      const place=norm(value);
      if(!place)return null;
      const hit=opts.filter(x=>{const town=norm(x.l.split(/,| - | – |\(/)[0]).replace(/ (?:hq|office|headquarters)$/,'');return town.length>2&&word(place,town)});
      return only(hit)?.o||(hit.length?null:only(opts.filter(x=>{const n=nationsIn(x.l),m=FWBank.jobNations(value);return n.length===1&&m.length===1&&n[0]===m[0]}))?.o)||null;
    }
    case 'livesIn':if(value==='Relocate'){
      const move=opts.filter(x=>/\b(?:relocat\w*|willing|move)\b/.test(x.n)&&!/\b(?:not|unable|cannot|unwilling)\b.{0,20}\b(?:relocat\w*|willing|able|move)\b/.test(x.n));
      return only(move)?.o||(options.length<4&&!move.length?only(opts.filter(x=>x.n==='yes'))?.o:null)||null;
    }
    default:{
      const side=options.filter(o=>kindOf(o.label||o.value)===(value==='Yes'?'yes':value==='No'?'no':'-'));
      return only(side)||only(side.filter(o=>/^(?:yes|no)$/.test(norm(o.label))))||exact();
    }
  }
}
const owned=new Set('calledFirst calledLast calledFull legalName gpaAtLeast studying livesIn gpa gradYear gradMonth gradDate degreeDone degreeNow standing major school jobSite home homeState homeCountry lastTitle lastEmployer'.split(' '));
globalThis.FWFacts={resolve,pick,owns:c=>owned.has(c),span,band};
})();
