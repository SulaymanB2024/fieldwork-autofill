// Narrow deductions from a student's own education and enrollment information.
// No broad eligibility, citizenship, visa, consent or employer-specific defaults.
(()=>{
'use strict';
if(globalThis.FWStudent)return;
const {norm,clean}=FWPolicy;
const yes='Yes',no='No';
const display={associate:"Associate’s",bachelor:"Bachelor’s",master:"Master’s",doctorate:'Doctoral'};
const programWords=/^(?:an? |the )?(?:associate(?:s)?|bachelors?|masters?|ph ?d|doctorate|doctoral|graduate|undergraduate)(?: degree)?(?: program| programme)?$/;
const safeKinds=new Set(['radio','select','toggle','radiogroup','combo','text']);
const restricted=/\b(attest\w*|certif\w*|acknowledge|agree|eligib\w*|visas?|sponsor\w*|authorization|citizen\w*|passport|nationality|residency|immigration|disabilit\w*|veteran|gender|demographic|reference\w*|supervisor|other person|colleague|relative|family member|spouse|parent|guardian|advisor|emergency|employer|attorney|declaration|clearance|payroll|salary|disclos\w*|consent|legal)\b/;
function level(x){
  const s=norm(x);
  if(/^(?:bachelors?(?: degree| of (?:engineering|technology|arts|science|business administration))?|b ?s|b ?a|b ?sc|b ?eng|b ?tech)$/.test(s))return 'bachelor';
  if(/^(?:masters?(?: degree| of (?:engineering|technology|arts|science|business administration))?|m ?a|m ?s|m ?sc|mba)$/.test(s))return 'master';
  if(/^(?:associate[s]?(?: degree| of (?:arts|science))?|a ?a|a ?s)$/.test(s))return 'associate';
  if(/^(?:ph ?d|doctorate|doctoral degree|doctor of philosophy)$/.test(s))return 'doctorate';
  return '';
}
function program(x){
  const s=norm(x);
  if(!programWords.test(s))return '';
  if(/\bundergraduate\b/.test(s))return 'undergrad';
  if(/\bgraduate\b/.test(s))return 'grad';
  if(/\b(?:ph ?d|doctoral|doctorate)\b/.test(s))return 'doctorate';
  return level(s.replace(/^(?:an?|the) /,'').replace(/ (program|programme)$/,''));
}
const monthCode=x=>/^\d{4}-(?:0[1-9]|1[0-2])$/.test(x||'')?12*Number(x.slice(0,4))+Number(x.slice(5))-1:null;
function enrollment(p,now=new Date()){
  // Use the current date, never the posting's cycle or an inferred semester.
  const today=now.getFullYear()*12+now.getMonth();
  const rows=Array.isArray(p.education)?p.education.filter(e=>e&&typeof e==='object'):[];
  const explicit=p.student===true||p.student===yes;
  if(p.student===false||p.student===no)return {active:false,why:'Your profile says you are not currently a student'};
  const possible=rows.filter(e=>{
    const start=monthCode(e.startDate),end=monthCode(e.endDate);
    return !(start!==null&&start>today||end!==null&&end<today);
  });
  if(possible.length!==1)return null;
  const r=possible[0],start=monthCode(r.startDate),finish=monthCode(r.endDate),direct=monthCode(p.expectedGraduation);
  if((r.startDate&&start===null)||(r.endDate&&finish===null)||(p.expectedGraduation&&direct===null))return null;
  if(direct!==null&&finish!==null&&direct!==finish)return null;
  const end=finish??direct;
  if(end!==null&&(end<today||(start!==null&&start>=end)))return null;
  if(!explicit&&!(start!==null&&start<=today&&end!==null&&end>today&&r.school&&r.degree))return null;
  const primary=level(p.degreeLevel),named=level(r.degree);
  if(primary&&named&&primary!==named)return null;
  // A named certificate or an unfamiliar credential is evidence about this
  // record. A general degree-level preference cannot silently replace it.
  const degree=named||(clean(r.degree)?'':primary);
  const why=[explicit?'Current student':'Current study dates',display[degree],r.endDate||p.expectedGraduation].filter(Boolean).join(' · ');
  return {active:true,degree,end,major:clean(r.major),country:norm(r.schoolCountry),school:clean(r.school),
    index:p.education.indexOf(r),why};
}
function matchesLevel(degree,wanted){
  if(wanted==='undergrad')return ['bachelor','associate'].includes(degree);
  if(wanted==='grad')return ['master','doctorate'].includes(degree);
  return degree===wanted;
}
function inspect({label,hint='',kind,group='',section=''}){
  if(!safeKinds.has(kind)||!label||label.length>200)return null;
  const q=norm(label).replace(/ (required|optional)$/,'');
  const other=norm([group,section,hint].join(' '));
  if(restricted.test(q+' '+other))return null;
  // A group heading may add meaning absent from an otherwise simple prompt.
  if(group&&norm(group)!==q&&!/^(?:education|personal information|academic information|student information)$/.test(norm(group)))return null;
  const binary=(type,extra={})=>({key:'studentCheck',policy:'fact',derivation:{type,...extra}});
  if(/^(?:are you (?:currently )?(?:a student|enrolled in (?:higher education|college|university|college or university|a degree program|a degree programme))|currently enrolled in higher education)$/.test(q))return binary('enrollment');
  const when=q.match(/^(?:will you (?:be graduating|graduate)|do you (?:expect|plan) to graduate|is your (?:expected |anticipated )?graduation (?:date|year)) (?:in )?(20\d{2})$/);
  if(when)return binary('year',{year:Number(when[1]),expected:/^(?:do you expect|is your (?:anticipated|expected)) /.test(q)});
  const study=q.match(/^are you (?:currently )?(?:pursuing|enrolled in|studying for) (.+?)(?: in (the (?:us|u s|united states)|canada))?$/);
  if(study){
    const degree=program(study[1]);
    if(degree)return binary('program',{degree,region:study[2]?'canada'===study[2]?'CA':'US':''});
  }
  // An exact named major establishes a positive answer. A nonmatch cannot
  // rule out a related discipline.
  const major=clean(label).match(/^are you (?:currently )?(?:pursuing (?:a )?degree in|majoring in|studying) ([a-zA-Z &,'+.-]+?)\s*[?*✱]*$/i);
  if(major){
    const subjects=major[1].split(/\s*,\s*(?:or\s+)?|\s+or\s+/i).map(norm);
    if(subjects.length<=10&&subjects.every(s=>s.length>1&&!/\b(and|but|before|after|including|with|from|at|by|must|not|excluding|without|if|equivalent|experience)\b/.test(s)))return binary('major',{subjects});
  }
  if(/^(?:are you (?:currently )?(?:attending|enrolled in) (?:a )?(?:college or university|university or college) in (?:the )?(?:united states|us|u s) or canada)$/.test(q))return binary('country');
  if(/^(?:degree status )?(?:please )?(?:select|identify|indicate) your highest degree (?:received|completed) or (?:the )?highest degree currently in progress$/.test(q))
    return {key:'currentHighestLevel',policy:'fact',derivation:{type:'level'}};
  if(/^(?:graduation semester|expected graduation semester|graduation term|expected graduation term)$/.test(q))
    return {key:'studyTerm',policy:'fact',derivation:{type:'term'}};
  return null;
}
function answer(f,p,now=new Date()){
  if(!f.derivation)return null;
  const {type,degree,year,region,subjects}=f.derivation;
  const missing={value:'',reason:'Confirm enrollment details in your profile'};
  // An explicit expectation can be compared directly. Do not infer that
  // this person is enrolled, will graduate, or will meet a deadline.
  if(type==='year'&&f.derivation.expected&&p.student!==false&&p.student!==no&&
      (p.education==null||Array.isArray(p.education)&&!p.education.length)&&
      typeof p.expectedGraduation==='string'&&/^20\d{2}-(0[1-9]|1[0-2])$/.test(p.expectedGraduation)){
    const end=monthCode(p.expectedGraduation);
    if(end>=now.getFullYear()*12+now.getMonth())
      return {value:Math.floor(end/12)===year?yes:no,reason:'Expected graduation · '+p.expectedGraduation};
  }
  const s=enrollment(p,now);
  if(!s)return missing;
  const answerFor=(x,reason=s.why)=>({value:x,reason});
  if(type==='enrollment')return answerFor(s.active?yes:no);
  if(!s.active)return missing;
  if(type==='year')return s.end===null?missing:answerFor(Math.floor(s.end/12)===year?yes:no);
  if(type==='term'){
    // Derive a named term only for a campus year that the student specified.
    const term=p.education?.find(e=>e?.graduationTerm&&monthCode(e.endDate)===s.end)?.graduationTerm;
    return term&&/^(Spring|Summer|Fall|Autumn|Winter) 20\d\d$/i.test(term)&&Number(term.slice(-4))===Math.floor(s.end/12)?
      answerFor(term,'Graduation term in your education record'):{value:'',reason:'A month alone does not establish your school term'};
  }
  if(type==='major'){
    if(s.major&&subjects.includes(norm(s.major)))return answerFor(yes,'Your current field of study · '+s.major);
    return {value:'',reason:'Check whether your program is considered related'};
  }
  const country=/^(us|u s|usa|u s a|united states|united states of america)$/.test(s.country)?'US':s.country==='canada'?'CA':'';
  if(type==='country')return country&&s.school?answerFor(yes,'School country · '+s.country):{value:'',reason:'Confirm your school country'};
  if(!s.degree)return missing;
  if(type==='program'){
    if(!matchesLevel(s.degree,degree))return answerFor(no);
    if(region&&region!==country)return {value:'',reason:'Confirm your school country'};
    return answerFor(yes);
  }
  if(type==='level'){
    const order=['associate','bachelor','master','doctorate'];
    const levels=(p.education||[]).map(e=>level(e.degree));
    if(levels.length!==1||levels.some(l=>!order.includes(l))||level(p.degreeLevel)!==s.degree)return missing;
    return answerFor(p.degreeLevel,s.why);
  }
  return missing;
}
globalThis.FWStudent=Object.freeze({inspect,answer,enrollment});
})();
