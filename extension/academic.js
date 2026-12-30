// Academic facts and option identity only. The engine owns discovery, writing,
// revalidation, and the separate adapter for Greenhouse's indexed education rows.
(() => {
'use strict';
if (globalThis.FWAcademic) return;
const {norm,clean,choose:ordinary,classify:baseline} = globalThis.FWPolicy;
const review = reason => ({key:'',policy:'manual',reason});
const academic = (key,metadata = {}) => ({key,policy:'fact',academic:{key,...metadata}});
const generic = 'Check the academic question and its scope';
const supported = ['text','textarea','number','month','select','radio','toggle','combo','radiogroup'];
const subject = /\b(grade point|gpa|cgpa|graduat\w*|grad date|degree|major(?:ing)?|field of study|discipline|school|university|college|institution|student|enrollment|enrolled|complete your studies)\b/;
const protectedContext = /\b(parent|guardian|family|spouse|partner|relative|referr?\w*|reference\w*|emergency|supervisor|manager|colleague|employee|friend|other person|consent|signature|attest\w*|certif\w*|eligib\w*|visa|sponsor\w*|authori[sz]\w*|passport|nationality|citizen\w*|tax|password|username|ssn|social security|veteran|disability|gender|ethnic\w*|demographic\w*|legal|permission|background check|criminal|scholarship|phd|ph d|doctoral|doctorate|advisor|dissertation|employer|work history|work experience)\b/;
const genericContext = /^(?:your |current )?(?:education(?:al)?(?: (?:information|background|details|and training|history))?|undergraduate education|academic (?:information|history|background|details|profile)|student information|graduation details|school|university|college|degree|application questions|additional questions|personal (?:information|details)|candidate information|application|basic information|additional information|custom questions)(?: \d+)?$/;
const majorName = /^(?:(?:current|primary|academic|college|university) )?(?:major(?: (?:or )?field of study)?|discipline|field of study(?: (?:or )?major)?|course of study|subject studied|academic discipline)(?: name)?$/;
const schoolName = /^(?:(?:current|most recent|current or most recent) )?(?:school|university|college|(?:college|school) (?:or )?university|university (?:or )?(?:college|school)|institution|educational institution|educational establishment|alma mater)(?: name)?$/;
const attending = /^(?:(?:what|which) (?:school|university|college|college university|university college) (?:do you (?:currently )?attend|are you (?:currently )?(?:attending|studying at)(?: (?:or )?(?:did you graduate from|have most recently graduated from))?)|please re confirm the (?:school|university|college) you currently attend)$/;
const graduationName = /^(?:(?:anticipated|expected|estimated|projected|planned) )?(?:(?:graduation|grad) (?:date|year|month|month year|month and year|year and month)|(?:year|month|date|month and year) of graduation)$|^(?:anticipated|expected|projected) graduation$/;
const graduationQuestion = /^(?:when (?:do|will|did) you (?:expect to |plan to )?graduate|when are you graduating|when is your (?:expected |anticipated )?graduation(?: date)?|what (?:month|year|month and year) (?:do|will|did) you (?:expect to |plan to )?graduate|what year are you expected to graduate|what year did you graduate or are expected to graduate|year you graduated)$/;
const enrollment = /^(?:are you (?:currently |presently )?(?:a (?:current |registered |college |university )?student|enrolled (?:at|in) (?:an? )?(?:academic institution|college|university|college or university|university or college))|currently enrolled|current student|student status|enrollment status)$/;
const scoreNumber = '(?:0|[1-9]\\d?)(?:\\.\\d{1,4})?';
const decimal = new RegExp('^'+scoreNumber+'$');

// Headings and instructions can rule a match out, even when the input itself
// has an otherwise exact label. Machine names never establish a positive match.
const otherScope=/\b(?:spouses?|partners?|depend[ea]nts?|family|siblings?|parents?|guardians?|children|childs?|relatives?|recommenders?|emergency|referr?\w*|references?|advis[oe]rs?|supervisors?|teachers?|instructors?|someone else|another person|on behalf|high school|secondary school|graduate (?:school|program|studies)|second (?:major|degree|school)|(?:previous|prior|former|other) (?:institution|education|school|college|university|program|degree)|highest completed degree)\b/;
const otherRequest=/\b(?:minors?|campus (?:location|city|address)|class rank|availability|earliest start|starting date|denominator|both score and scale|include (?:all|the|your)|if yes|if no|if applicable|complete on behalf|do not|only if)\b/;
const isStudy = q => !!(q.academic||q.derivation||q.key==='enrollmentAndField'||
  /^(?:school|degree|degreeLevel|major|gpa|student)$/.test(q.key));
function constrain(q,input,labels,help) {
  if(!isStudy(q)||q.policy!=='fact')return q;
  const {kind,label,group,section,hint}=input;
  const context=norm([hint,section,group].join(' '));
  const rejected=()=>review(generic);
  if(otherScope.test(context)||help.some(n=>n==null||n.length>350))return rejected();
  const notes=help.filter(Boolean);
  const heading=norm(label);
  for(const n of notes){
    const s=norm(n);
    if(!s||s===heading)continue;
    if(otherScope.test(s)||otherRequest.test(s)||protectedContext.test(s))return rejected();
  }
  // Independent accessible and visible question text must agree. A radio
  // label describes its option, not the group question.
  if(!['toggle','radio','radiogroup'].includes(kind)) {
    const comparable = n=>norm(n).replace(/^(?:(?:please )?(?:select|choose|enter) (?:your )?)?/,'')
      .replace(/ (?:optional|required)$/,'');
    for(const name of labels.filter(Boolean)) {
      const alternate=norm(name);
      if(!alternate||name===label||/^(?:choose|select|type here|search|start typing|optional|required)$/.test(alternate))continue;
      if(otherScope.test(alternate)||comparable(name)!==comparable(label))return rejected();
      // GPA decimal points and date separators carry meaning lost by norm().
      if(/[0-9]|\b(?:mm|yyyy)\b/i.test(name)&&clean(name.replace(/[*✱]/g,''))!==clean(label.replace(/[*✱]/g,'')))return rejected();
    }
  }
  if(q.key==='gpa'&&/\b(?:weighted|unweighted|major|department\w*|percentage|percent)\b/.test(context))return rejected();
  if(q.derivation&&section&&/\b(?:prior|previous|former|highest|doctoral|secondary|completed)\b/.test(norm(section)))return rejected();
  // Keep local to the isolated world. A changed scope requires another scan.
  return {...q,academicContext:JSON.stringify([label,labels,notes,hint]),academicNotes:notes};
}

const bare = s=>s.replace(/^(?:optional|required) /,'').replace(/ (?:optional|required)$/,'');
const digits = s=>({one:1,two:2,three:3,four:4})[s] ?? Number(s);
function gradeQuestion(label) {
  // Never parse a number after normalizing punctuation to spaces.
  const s = bare(clean(label.normalize('NFKC').toLowerCase().replace(/['’]/g,'')
    .replace(/[•—*✱?(),:]/g,' ').replace(/\.$/,'').replace(/grade-point/g,'grade point')
    .replace(/-point/g,' point').replace(/\//g,' / ')))
    .replace(/^(?:(?:please )?(?:select|enter|indicate|provide|list)|what is|whats) /,'')
    .replace(/^your /,'').replace(/^grade point average gpa\b/,'gpa')
    .replace(/\bgrade point average gpa\b/,'grade point average');
  const m = /^(current |current overall |current cumulative |overall |cumulative |undergraduate |undergraduate cumulative |overall undergraduate |cumulative undergraduate )?(?:cgpa|gpa|grade point average)( undergraduate)?(?: (?:(?:on )?(?:a |the )?(?:scale of )?|out of |\/ |0(?:\.0+)?\s*[-–]\s*)(\d{1,2}(?:\.\d{1,2})?)(?: point)?(?: scale)?)?(?: (one|two|three|four|[1-4]) decimal places?)?$/.exec(s);
  if (!m || (m[3] && (+m[3] < 1 || +m[3] > 10))) return null;
  return {scale:m[3] ? +m[3] : null,current:!!m[1]?.startsWith('current'),undergrad:/\bundergraduate\b/.test(s),
    ...(m[4]?{places:digits(m[4])}:{})};
}

// Extract masks from the original text. A period, slash, or a blank are
// different when a site validates the literal text entered by an applicant.
const monthYearMask=/\b(?:mm(?:\s*[./-]\s*| )?yyyy|yyyy(?:\s*[./-]\s*| )?mm)\b/gi;
function graduationQuestionInfo(q,label) {
  const text = q.replace(/^when do you expect to complete your current degree program please provide your /,'')
    .replace(/^graduation month year or expected$/,'graduation month year')
    .replace(/^when (?:are you expected to|do you expect to|will you) complete your (?:studies|degree)(?= |$)/,'expected graduation date')
    .replace(/\bcompletion (date|month|year) of your degree\b/,'graduation $1')
    .replace(/^when is your (expected |anticipated )?date of graduation$/,'when is your $1graduation date')
    .replace(/\bdegree completion (date|month|year)\b/,'graduation $1');
  const yearMask = / yyyy$/.test(text) && !/ mm yyyy$/.test(text);
  const monthMask = / mm$/.test(text)&& !/ yyyy mm$/.test(text);
  const unformatted = text.replace(/ (?:mm ?yyyy|yyyy ?mm|yyyy|mm)$/,'');
  const core = unformatted
    .replace(/ (?:please (?:list|enter|provide) (?:the )?)?(?:full )?month (?:and )?year(?: e g [a-z]+ 20\d{2})?$/,'');
  if (![unformatted,core].some(s => graduationName.test(s) || graduationQuestion.test(s))) return null;
  const year = /\byear\b/.test(text), month = /\bmonth\b/.test(text);
  if (yearMask && month || monthMask && (!month||year)) return null;
  const part = yearMask || year && !month ? 'year' : month && !year ? 'month' : 'date';
  const masks=clean(label).match(monthYearMask)||[];
  if(masks.length>1||/\b(?:mm|yyyy) (?:mm|yyyy)$/.test(text)&&!masks.length)return null;
  const format = masks[0]?.toLowerCase() ||
    (/\bfull month and year\b/.test(text) ? 'month yyyy' : '');
  if (format && part!=='date') return null;
  const past = /\b(did|graduated)\b/.test(text) && !text.includes('or are expected');
  const future=!past&&!text.includes('or are expected')&&/\b(?:expected|estimated|anticipated|projected|planned|plan to|expect to|will you|are you graduating)\b/.test(text);
  return academic('endDate',{part,both:(month && year) || !!format,past,future,format});
}

function classify(input,base = baseline(input)) {
  const {label='',hint='',group='',kind='',section=''} = input;
  const t = bare(norm(label)), g = bare(norm(group)), s = bare(norm(section));
  const watched = ['school','major','degree','degreeLevel','student','gpa','enrollmentAndField'].includes(base.key);
  if (!watched && !subject.test(t)) return null;
  if (base.key === 'schoolEmail' || ['essay','file','suggest'].includes(base.policy)) return null;
  // Never relax a protected-policy veto. Only the legacy untyped question
  // fallback and the explicit scale check can be refined here.
  if (base.policy === 'manual' && !['Review manually','Check the grading scale'].includes(base.reason)) return null;
  if (label.length > 240 || protectedContext.test([t,g,s,norm(hint)].join(' '))) return review(generic);
  if (base.key === 'enrollmentAndField') {
    return /^are you (currently )?enrolled in (a |an )?(college or university|university or college) if yes (please )?(provide|list|state|indicate|include) (the |your )?(name of (the |your )?)?(school|university|college|institution) (name )?and (your )?(major|field of study)$/.test(t) ? null : review(generic);
  }
  // A nonacademic key cannot cover a second fact in a combined prompt.
  if (base.key && !watched && base.key !== 'endDate') {
    return /\b(and|or|major|gpa|cgpa|grade point|graduat\w*|degree)\b/.test(t) || /[&+\/]/.test(label) ? review(generic) : null;
  }
  if (base.key === 'endDate' && !/\b(grad|graduat\w*)\b/.test(t)) return null;
  const q = t.replace(/^(?:(?:please )?(?:select|indicate|enter|provide|list|choose)|what is|what s|whats) /,'')
    .replace(/^your /,'');
  const current = /\b(currently|current|pursuing|attend|attending|enrolled|studying|majoring)\b/.test(q) &&
    !/\b(most recent|graduate from|graduated from)\b/.test(q);
  let result;
  if (/\b(grad|graduat\w*|degree completion|completion (?:date|year|month) of your degree|complete your (?:studies|degree))\b/.test(q)) {
    // A single month identifies a date band only if the page actually
    // supplies the bands. A free-text timeline may ask for an explanation.
    const band = /^(?:when is your )?(?:(?:expected|anticipated|estimated) )?graduation (?:timeline|date range|date (?:please )?select (?:a |your )?graduation date range)$/.test(q);
    const structured = ['combo','select','radio','radiogroup'].includes(kind);
    result = graduationQuestionInfo(band && structured ? 'expected graduation date' : q,label);
  }
  if (!result && /\b(gpa|cgpa|grade point average)\b/.test(q)) {
    const descriptor = gradeQuestion(label);
    if (descriptor) result = academic('gpa',descriptor);
  } else if (enrollment.test(q)) result = academic('student');
  else if (/^(?:(?:current|expected) )?(?:degree type|degree level|level of degree|level of study|level of education|degree currently pursuing|degree are you pursuing)(?: you are pursuing)?$/.test(q) ||
      /^(?:what|which) (?:type of )?degree(?: level)? are you (?:currently )?pursuing$/.test(q)) result = academic('degreeLevel',{current});
  else if (/^(?:degree|degree name|name of degree|academic degree)$/.test(q)) result = academic('degree');
  else if (majorName.test(q) || /^(?:what|which) (?:course|subject) (?:are you|did you are you) (?:currently )?studying (?:at|in) (?:college|university)$/.test(q) ||
      /^(?:major area of study|what are you (?:currently )?majoring in)$/.test(q)) result = academic('major',{current});
  else if (schoolName.test(q) || attending.test(q) ||
      /^(?:(?:the )?name of (?:the |your )?)?(?:current )?(?:college|school|university|institution|college or university|school or university)(?: you (?:currently )?attend)?$/.test(q) ||
      /^(?:what|which) (?:college or university|university or college) do you (?:currently )?attend$/.test(q) ||
      ['select','combo','radio','radiogroup'].includes(kind)&&/^where do you (?:currently )?attend (?:college|university|school)$/.test(q)) {
    result = academic('school',{current});
  }
  if (!result) return watched || base.key==='endDate' || base.policy==='unknown' ? review(generic) : null;
  if (!supported.includes(kind) || (kind==='number' && !['endDate','gpa'].includes(result.key)) ||
      (kind==='month' && result.key!=='endDate')) return review(generic);
  if ((g && g!==t && !genericContext.test(g)) || (s && s!==t && !genericContext.test(s))) return review(generic);
  if (base.policy==='manual' && result.key!=='student' && result.key!=='gpa') return null;
  if(s==='undergraduate education'||g==='undergraduate education')result.academic.undergrad=true;
  return result;
}

const broadDegrees = [
  ['associate',/^(?:associates?|associate of (?:arts|science)|a [as])$/],
  ['bachelor',/^(?:bachelors?|bachelor of (?:science|arts|engineering|technology|business administration)|b ?(?:a|s|sc|eng|tech))$/],
  ['master',/^(?:masters?|master of (?:science|arts|engineering|technology|business administration)|m ?(?:a|s|sc|eng|tech|ba))$/],
  ['doctoral',/^(?:doctor of philosophy|ph ?d|doctorate|doctoral)$/]
];
function degreeLevel(value) {
  const t = norm(value).replace(/ degree$/,'');
  return broadDegrees.find(([,test]) => test.test(t))?.[0] || '';
}
const unknown = /^(?:unknown|not applicable|n a|none|other|other not listed|not listed|school not listed|degree unknown|discipline unknown|not specified)$/;
function fact(value) {
  if (!['number','string'].includes(typeof value)) return '';
  const s = clean(value);
  return s.length <= 250 && !unknown.test(norm(s)) ? s : '';
}
const yes = student => student===true || student==='Yes';
const no = student => student===false || student==='No';
const denied = (a,reason) => ({...a,value:'',reason});
const given = (a,value) => value ? {...a,value} : denied(a,'Missing reviewed academic value');
const ambiguity = 'Choose the correct education record';
const scaleWarning = 'Confirm the GPA and grading scale';

function grade(a,r,f) {
  const s = fact(r.gpa).split(/\s*\/\s*/);
  const supplied = fact(r.gpaScale);
  if (s.length>2 || !s.every(x => decimal.test(x)) || (supplied && !decimal.test(supplied)) ||
      (s[1] && supplied && +s[1]!==+supplied)) return denied(a,scaleWarning);
  const max = +(s[1] || supplied) || null;
  if ((s[1] || supplied) && (!max || max<1 || max>10)) return denied(a,scaleWarning);
  let scale = a.scale;
  const places=(s[0].split('.')[1]||'').length;
  if(a.places&&places!==a.places)return denied(a,scaleWarning);
  const hints = new Set([f.placeholder,f.e?.placeholder,f.e?.title,f.e?.getAttribute?.('aria-description'),
    ...f.academicNotes||[]]);
  for (const hint of hints) {
    if (!hint) continue;
    const raw=lower(hint);
    if (/\b(?:weighted|unweighted|major|department\w*|percent\w*|convert\w*|equivalent|semester|denominator|letter grade|rank|and scale|or|round\w*|truncate\w*)\b|%/i.test(raw)) return denied(a,scaleWarning);
    const decimalCount=/\b(one|two|three|four|\d+) decimal (?:places?|digits?)\b/.exec(raw);
    if(decimalCount){
      const n=digits(decimalCount[1]);
      if(/\b(maximum|up to|at most)\b/.test(raw)?places>n:places!==n)return denied(a,scaleWarning);
    }else if(/\bdecimal\w*\b/.test(raw))return denied(a,scaleWarning);
    const markers=raw.matchAll(/(?:\bout of\s+|\/\s*|\bon a\s+|\bscale of\s+|\bmax(?:imum)?(?: of)?\s+|\b0(?:\.0+)?\s*(?:to|[-–])\s*)(\d+(?:\.\d+)?)\b|(\d+(?:\.\d+)?)[ -](?:point|scale|max(?:imum)?)\b/g);
    let found=false;
    for (const marker of markers) {
      const implied = Number(marker[1] || marker[2]);
      if (implied<1||implied>10||(scale && implied!==scale)) return denied(a,scaleWarning);
      scale = implied;
      found=true;
    }
    if(!found&&/\b(?:scale|out of|points?)\b/.test(raw.replace('grade point average','')))return denied(a,scaleWarning);
  }
  if (f.kind==='number' && f.e?.max) {
    if (!decimal.test(f.e.max) || (scale && +f.e.max!==scale)) return denied(a,scaleWarning);
    scale = +f.e.max;
  }
  if ((scale!=null && max!==scale) || +s[0]>(max || 10)) return denied(a,scaleWarning);
  if (a.undergrad && !['associate','bachelor'].includes(degreeLevel(r.degree))) return denied(a,ambiguity);
  if (!validNativeValue(f,s[0]))return denied(a,scaleWarning);
  return given({...a,profileScale:max,scale},s[0]);
}

const months = 'January February March April May June July August September October November December'.split(' ');
// A YYYY-MM fact is a calendar month, never a local instant. Some text
// inputs silently add a day (or roll back a month) on blur. Inspect the
// input and its single-field wrapper before focus and again before writing.
const dayMask = /\b(?:dd?|days?|mmddyyyy|ddmmyyyy|yyyymmdd|mmddyy|ddmmyy|yymmdd|today|tomorrow|full date)\b|\b\d{1,4}\s*[./-]\s*\d{1,2}\s*[./-]\s*\d{1,4}\b|\b[a-z]{3,9} \d{1,2},? \d{4}\b/;
const picker = /\b(?:date ?(?:picker|input|field|mask)|calendar|flatpickr|day ?picker|pikaday)\b/;
const yearHint = /^(?:(?:select|enter|choose)(?: a| the| your| graduation)? )?(?:yyyy|year|year only|4 digit year)$/;
const monthHint = /^(?:mm(?:\s*[./-]\s*| )?yyyy|yyyy(?:\s*[./-]\s*| )?mm|month yyyy)$/;
const lower = v => clean(v).normalize('NFKC').toLowerCase();
function dateHint(f) {
  const e = f.e;
  if (f.academic?.key!=='endDate') return '';
  const attr = (node,key) => node?.getAttribute?.(key) || '';
  if ([e?.type,attr(e,'type'),f.kind].some(s=>/^(date|time|week|datetime(?:-local)?)$/.test(lower(s)))) return null;
  const notes = [e?.placeholder ?? f.placeholder,e?.title,attr(e,'aria-description'),attr(e,'aria-label')];
  const root = e?.getRootNode?.();
  for (const key of ['aria-describedby','aria-labelledby']) {
    for (const id of attr(e,key).split(/\s+/).filter(Boolean)) {
      const note = root?.getElementById?.(id)?.textContent;
      // Sites reserve an empty description for future inline instructions.
      // A missing node or missing label is different. Re-read it on focus.
      if (note==null || note.length>350 || (key==='aria-labelledby'&&!note.trim())) return null;
      notes.push(note);
    }
  }
  const hints = notes.map(lower);
  if (hints.some(s=>dayMask.test(s)||/\b(?:exact (?:calendar )?date|calendar day|specific date|date on (?:your|the) diploma|yy)\b/.test(s))) return null;
  const formats = new Set();
  for(const s of hints){
    if(!s)continue;
    const matches=s.match(monthYearMask)||[];
    if(matches.length>1)return null;
    if(matches.length){
      if(/\b(?:or|instead|yy|yyyy|mm)\b/.test(s.replace(matches[0],'')))return null;
      formats.add(matches[0]);
    }else if(yearHint.test(s)||/\byear only\b/.test(s))formats.add('year');
    else if(s==='month yyyy'||/\bfull month and year\b/.test(s))formats.add('month yyyy');
    else if(/\b(?:full month name|month in words)\b/.test(s))formats.add('month name');
    else if(/\b(?:mm|yyyy)\b/.test(s)&&!(s==='mm'&&f.academic.part==='month')&&
        !(f.academic.part==='year'&&/\byyyy\b/.test(s)&&!/\bmm\b/.test(s)))return null;
  }
  if (formats.size>1) return null;
  const format = [...formats][0] || '';
  if (format==='year' && hints.some(s=>/\b(?:month|mm)\b/.test(s))) return null;
  if (['select','radio','radiogroup','toggle','month'].includes(f.kind)) return format;
  if (e?.type==='month'||e?.list||e?.hasAttribute?.('list')||e?.pattern||
      !/^(?:false|listbox)?$/.test(lower(attr(e,'aria-haspopup')))) return null;
  for (const key of ['aria-controls','aria-owns']) {
    for (const id of attr(e,key).split(/\s+/).filter(Boolean)) {
      const owner = root?.getElementById?.(id);
      if (owner ? attr(owner,'role')!=='listbox' : f.kind!=='combo') return null;
    }
  }
  for (let el=e,level=0; el && el!==e.form && level<4; el=el.parentElement,level++) {
    if (level && el.querySelectorAll('input:not([type=hidden]),select,textarea').length>1) break;
    const structure = [el.className,el.id,attr(el,'data-automation-id')].join(' ')
      .replace(/([a-z])([A-Z])/g,'$1 $2').replace(/[^a-zA-Z]+/g,' ').toLowerCase();
    if (picker.test(structure) || el.matches?.('[data-mask],[data-date-format],[data-date-picker],[data-datepicker]') ||
        level && el.querySelector('[role=grid],[role=dialog],button[aria-label*="calendar" i],button[aria-label*="choose date" i]')) return null;
  }
  if (hints.some(s=>/\b(?:pick|choose|select|open|enter)(?: a| an| the| your| graduation| expected)* date\b/.test(s))) return null;
  if (hints[0] && !yearHint.test(hints[0]) && !monthHint.test(hints[0]) && /[0-9]/.test(hints[0])) return null;
  return format;
}

function validNativeValue(f,value) {
  if (!f.e?.cloneNode || !['month','number','text','textarea'].includes(f.kind)) return true;
  if (f.e.maxLength>=0 && value.length>f.e.maxLength || f.e.minLength>value.length) return false;
  const copy=f.e.cloneNode(false);
  copy.value=value;
  return copy.value===value && copy.validity.valid;
}

function graduation(a,f,raw) {
  const m = /^((?:19|20|21)\d{2})(?:-(0[1-9]|1[0-2]))?$/.exec(raw);
  const placeholder = lower(f.e?.placeholder ?? f.placeholder);
  const hint = dateHint(f);
  const unsure = () => denied(a,'Confirm the graduation date and format');
  if (hint===null) return denied(a,'Check the calendar. A graduation month does not specify a day');
  if (hint==='year') {
    if (a.part==='month'||a.both||a.format||f.kind==='month') return unsure();
    a={...a,part:'year'};
  } else if (hint==='month name') {
    if (a.part!=='month'||!['text','textarea'].includes(f.kind))return unsure();
  } else if (hint) {
    if (a.part!=='date'||a.format && a.format!==hint) return unsure();
    a={...a,both:true};
  }
  a={...a,hint};
  const format = a.format || hint || placeholder;
  const answer = (target,value) => validNativeValue(f,value) ? given({...a,target},value) : unsure();
  if (!m || (a.part!=='year' && !m[2]) || (f.kind==='month' && a.part!=='date') ||
      (f.kind==='number' && a.part==='date')) return unsure();
  const [,yyyy,mm] = m;
  if (a.part==='year' && /\b(?:mm|dd|month|day)\b/.test(placeholder)) return unsure();
  if (a.part==='month' && /\b(?:yy|yyyy|dd|year|day)\b/.test(placeholder)) return unsure();
  if (a.part==='year') return answer(+yyyy,yyyy);
  if (a.part==='month') return answer(+mm,hint==='month name'?months[+mm-1]:mm);
  let value = raw;
  if (f.kind==='text' || f.kind==='textarea') {
    if (a.format && /\b(?:mm|yy|yyyy|dd|month|year|day)\b/.test(placeholder) && a.format!==placeholder) return unsure();
    if (format==='month yyyy') value = months[+mm-1]+' '+yyyy;
    else if (monthHint.test(format)) value = format.replace('mm',mm).replace('yyyy',yyyy);
    else if (format && /\b(?:mm|yy|yyyy|dd|month|year|day)\b/.test(format)) return unsure();
  }
  return answer(12*Number(yyyy)+Number(mm)-1,value);
}

function monthBoundary(now){
  return String(now.getFullYear()).padStart(4,'0')+'-'+String(now.getMonth()+1).padStart(2,'0');
}
const dateKey=value=>/^\d{4}-(?:0[1-9]|1[0-2])$/.test(fact(value))?fact(value):'';
function conflictsWithCurrent(p,record,now=new Date()){
  const today=monthBoundary(now),end=dateKey(p.expectedGraduation);
  if(end&&end<today)return true;
  const rows=record?[record]:Array.isArray(p.education)?p.education:[];
  return rows.length>0&&rows.every(r=>{
    const start=dateKey(r?.startDate),finish=dateKey(r?.endDate);
    return start&&start>today||finish&&finish<today;
  });
}
function resolve(f,p,now=new Date()) {
  const a = f.academic;
  if (!a || f.policy!=='fact' || a.key!==f.key) return null;
  if(yes(p.student)&&(a.key==='student'||a.current)&&conflictsWithCurrent(p,a.current?f.record:null,now))
    return denied(a,'Your dates conflict with enrollment. Confirm the current program');
  if (a.key==='student') return given(a,yes(p.student) ? 'Yes' : no(p.student) ? 'No' : '');
  if (a.current && !yes(p.student)) return denied(a,'Confirm current enrollment first');
  const rows = Array.isArray(p.education) ? p.education : [];
  if (f.collection && f.collection!=='education') return denied(a,ambiguity);
  const indexed = /^(?:school|degree|discipline|(?:end|start)-(?:year|month))--\d+$/.test(f.e?.id || '') ||
    /\beducation \d+\b/.test(norm(f.section)) || f.academicRow===true;
  const active=f.activeStudy&&a.current&&f.record&&f.record===rows[f.row];
  if (f.row === -1 || (rows.length>1 && !indexed && !active && !['endDate','degreeLevel'].includes(a.key))) return denied(a,ambiguity);
  const r = rows.length>1 && !indexed && !active ? {} : f.record || (rows.length===1 ? rows[0] : null) || {};
  if (a.undergrad&&!['associate','bachelor'].includes(degreeLevel(r.degree)))return denied(a,ambiguity);
  if (a.key==='endDate') {
    const direct = !a.past && !indexed ? fact(p.expectedGraduation) : '';
    const recorded = fact(r.endDate);
    if (direct && recorded && direct!==recorded) return denied(a,ambiguity);
    if(a.future){
      const end=direct||recorded;
      if(end && end<(end.length===4?String(now.getFullYear()):monthBoundary(now)))return denied(a,ambiguity);
    }
    if (a.past && (yes(p.student)||!dateKey(recorded)||recorded>=monthBoundary(now))) return denied(a,ambiguity);
    return graduation(a,f,direct || recorded);
  }
  if (a.key==='gpa') return grade(a,r,f);
  if (a.key==='degreeLevel') {
    const direct = indexed && f.row>0 ? '' : fact(p.degreeLevel);
    const recorded = degreeLevel(r.degree);
    if (direct && fact(r.degree) && (!recorded||degreeLevel(direct)!==recorded)) return denied(a,ambiguity);
    const levels = {associate:"Associate's",bachelor:"Bachelor's",master:"Master's",doctoral:'Doctorate'};
    return given(a,direct || levels[recorded]);
  }
  if (a.key==='degree' && !fact(r.degree) && f.kind==='combo' && (f.row==null || f.row===0)) {
    return given(a,fact(p.degreeLevel));
  }
  return given(a,fact(r[a.key]));
}

// Numeric bounds are evaluated on their original scale. Reversing the list
// never changes a result. Touching closed intervals can both contain an endpoint.
function interval(low,high,openLow = false,openHigh = false) {
  if (low>high || (low===high && (openLow || openHigh))) return null;
  return {low,high,openLow,openHigh};
}
function bounds(raw,parse) {
  const s = raw.normalize('NFKC').toLowerCase().replace(/[–—−]/g,'-')
    .replace(/≥/g,'>=').replace(/≤/g,'<=');
  const exact = parse(s);
  if (exact != null) return interval(exact,exact);
  const lower = /^(>=|>|after |above |at least |from )\s*(.+)$/.exec(s);
  if (lower) {
    const n = parse(lower[2]);
    return n==null ? null : interval(n,Infinity,['>','after ','above '].includes(lower[1]));
  }
  const upper = /^(<=|<|before |below |under |less than |at most )\s*(.+)$/.exec(s);
  if (upper) {
    const n = parse(upper[2]);
    return n==null ? null : interval(-Infinity,n,false,!['<=','at most '].includes(upper[1]));
  }
  const suffix = /^(.+?)(\+| or above| or higher| or later| and above| or more| or below| or lower| or earlier| or less)$/.exec(s);
  if (suffix) {
    const n = parse(suffix[1].trim());
    if (n==null) return null;
    return /(lower|below|earlier|less)$/.test(suffix[2]) ? interval(-Infinity,n) : interval(n,Infinity);
  }
  for (const separator of s.matchAll(/-|\bto\b|\bthrough\b/g)) {
    const start = s.slice(0,separator.index).trim();
    const end = s.slice(separator.index+separator[0].length).trim();
    const low = parse(start), high = parse(end.replace(/^<\s*/,''));
    if (low!=null && high!=null) return interval(low,high,false,end.startsWith('<'));
  }
  return null;
}
function contains(b,x) {
  return (x>b.low || (x===b.low && !b.openLow)) && (x<b.high || (x===b.high && !b.openHigh));
}
function monthIndex(raw) {
  if (/^(?:0?[1-9]|1[0-2])$/.test(raw)) return +raw;
  const q = raw.replace(/\.$/,'');
  if (q==='sept') return 9;
  const index = months.findIndex(m => m.toLowerCase()===q || m.toLowerCase().slice(0,3)===q);
  return index<0 ? null : index+1;
}
const year = raw => /^(?:19|20|21)\d{2}$/.test(raw) ? +raw : null;
function yearMonth(raw) {
  const a = /^((?:19|20|21)\d{2})[\/-](\d{1,2})$/.exec(raw);
  const b = /^([a-z]{3,9}\.?|\d{1,2})(?:,? |[\/-])((?:19|20|21)\d{2})$/.exec(raw);
  if (!a && !b) return null;
  const m = monthIndex(a ? a[2] : b[1]);
  return m ? 12*Number(a ? a[1] : b[2])+m-1 : null;
}
function dateBounds(label,part) {
  const parser = part==='year' ? year : part==='month' ? monthIndex : yearMonth;
  if (part==='date') {
    const shared = /^([a-z]{3,9}\.?)\s*(?:[-–—]|to|through)\s*([a-z]{3,9}\.?) ((?:19|20|21)\d{2})$/i.exec(label);
    if (shared) label = shared[1]+' '+shared[3]+' - '+shared[2]+' '+shared[3];
  }
  return bounds(label,parser);
}
function graded(labels,a) {
  const bands = [];
  let scale = a.scale, hasRange = false;
  for (const label of labels) {
    const parts = label.split(/\s*\/\s*/);
    if (parts.length>2) return [];
    if (parts.length===2) {
      if (!decimal.test(parts[1]) || +parts[1]!==a.profileScale) return [];
      scale = +parts[1];
    }
    const band = bounds(parts[0],s => decimal.test(s) ? +s : null);
    if (!band) return [];
    if (band.low!==band.high) hasRange = true;
    bands.push(band);
  }
  // A bare 3.8 could belong to several scales. A range requires a known
  // profile denominator and either an explicit target or a matching upper cap.
  if (hasRange && (!a.profileScale || (!scale &&
      Math.max(...bands.map(b => b.high))!==a.profileScale))) return [];
  if (a.profileScale && bands.some(b =>
      (Number.isFinite(b.high) && b.high>a.profileScale) || b.low>a.profileScale)) return [];
  return bands.map(b => contains(b,+a.value));
}
function dated(labels,a) {
  let bands = labels.map(label => dateBounds(label,a.part)), target = a.target;
  // A general graduation-date menu may request only a year. A question
  // explicitly asking for a month and year may never lose that precision.
  if (a.part==='date' && !a.both && bands.every(b => !b)) {
    bands = labels.map(label => dateBounds(label,'year'));
    target = Math.floor(target/12);
  }
  return bands.every(Boolean) ? bands.map(b => contains(b,target)) : [];
}
function enrolled(labels,a) {
  const values = labels.map(label => {
    const q = norm(label);
    if (/^(yes|(?:yes |i am )?currently enrolled|enrolled|current student|student)$/.test(q)) return 'Yes';
    if (/^(no|(?:no |i am )?not (?:currently )?enrolled|not a student)$/.test(q)) return 'No';
    return '';
  });
  if (values.length!==2 || !values.includes('Yes') || !values.includes('No')) return [];
  return values.map(x => x===a.value);
}
const literal = v => clean(v).normalize('NFKC').replace(/[‘’]/g,"'").toLowerCase();
const nonAnswer = /^(?:please (?:choose|select)(?: one)?|select(?: an option| one)?|choose(?: an option| one)?|other|none of the above|not applicable|n a|prefer not to (?:answer|say)|not listed)$/;
function choose(options,value,key,f) {
  const a = f?.academic;
  if (!a) return ordinary(options,value,key);
  if (!value || value!==a.value || key!==a.key || f.key!==a.key || f.policy!=='fact' ||
      !Array.isArray(options) || !options.length || options.length>2000) return null;
  const choices = options.filter(o => !o.disabled && !o.e?.disabled && !nonAnswer.test(norm(o.label)));
  const labels = choices.map(o => clean(o.label));
  if (!labels.length || labels.some(x => !x || x.length>300)) return null;
  let hits;
  if (key==='endDate') hits = dated(labels,a);
  else if (key==='gpa') hits = graded(labels,a);
  else if (key==='student') hits = enrolled(labels,a);
  else if (key==='degree' || key==='degreeLevel') {
    const source = degreeLevel(value);
    hits = labels.map(label => literal(label)===literal(value) ||
      (!!source && /^(?:associates?|bachelors?|masters?|doctorate|doctoral)(?: degree)?$/.test(norm(label)) && degreeLevel(label)===source));
  } else hits = labels.map(label => literal(label)===literal(value));
  if (key==='school' && !hits.some(Boolean)) {const at=FWPolicy.school(labels,value);hits = labels.map((x,i) => i===at)}
  const found = choices.filter((o,i) => hits[i]);
  if (found.length!==1) return null;
  const match = found[0];
  if (match.value!=null && match.value!=='' && choices.some(o => o!==match && o.value===match.value)) return null;
  return match;
}

globalThis.FWAcademic = Object.freeze({classify,resolve,choose,conflictsWithCurrent,dateHint,validDateInput:validNativeValue,validNativeValue,
  isStudy,constrain,otherScope:t=>otherScope.test(t)});
})();
