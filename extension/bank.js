// Answers a student gives once and Fieldwork reuses on every site. Each question is reduced to
// a concept ("needs sponsorship"), answered from profile.answers, then matched to a choice.
(()=>{
'use strict';
if(globalThis.FWBank)return;
const {norm}=FWPolicy,clean=s=>String(s??'').trim();
const has=(re,s)=>re.test(s);
// One row per question on the ask-once screen. `value` is preselected; rows without one are never assumed.
const yn=['Yes','No'],skip='Prefer not to say';
const asks=[
  {key:'workAuthorized',label:'Allowed to work in your country',options:yn,value:'Yes',group:'work'},
  {key:'sponsorship',label:'Need visa sponsorship, now or later',options:yn,value:'No',group:'work'},
  {key:'over18',label:'18 or older',options:yn,value:'Yes',group:'work'},
  {key:'onsite',label:'Will work from the office',options:yn,value:'Yes',group:'work'},
  {key:'relocate',label:'Will relocate for a role',options:yn,value:'Yes',group:'work'},
  {key:'languages',label:'Languages you speak well',hint:'Separated by commas.',text:true,value:'English',group:'work'},
  {key:'familyEmployers',label:'Where your parents and close family work',hint:'Company names, separated by commas. Leave blank if none would matter.',text:true,group:'family'},
  {key:'conflicts',label:'Side business or other conflict of interest',options:yn,value:'No',group:'declare'},
  {key:'government',label:'You or close family are government officials',options:yn,value:'No',group:'declare'},
  {key:'nonCompete',label:'Bound by a non-compete',options:yn,value:'No',group:'declare'},
  {key:'criminal',label:'Criminal convictions',options:yn,value:'No',group:'declare'},
  {key:'applied',label:'Usually applied to the company before',options:yn,value:'No',group:'declare'},
  {key:'referred',label:'Do you know someone who works there?',options:yn,value:'No',group:'declare'},
  {key:'accommodation',label:'Need interview accommodations',options:yn,value:'No',group:'declare'},
  {key:'notices',label:'Accept routine privacy and AI-use notices',options:yn,value:'Yes',group:'declare'},
  {key:'citizenship',label:'Citizenship or status',options:['Citizen','Permanent resident','Work visa','Student visa',skip],group:'personal'},
  {key:'gender',label:'Gender',options:['Woman','Man','Non-binary',skip],group:'personal'},
  {key:'pronouns',label:'Pronouns',options:['She/her','He/him','They/them',skip],group:'personal'},
  {key:'hispanic',label:'Hispanic or Latino',options:[...yn,skip],group:'personal'},
  {key:'race',label:'Race',options:['Asian','Black or African American','White','Native American or Alaska Native','Native Hawaiian or Pacific Islander','Middle Eastern or North African','Two or more races',skip],group:'personal'},
  {key:'lgbtq',label:'LGBTQ+',options:[...yn,skip],group:'personal'},
  {key:'transgender',label:'Transgender',options:[...yn,skip],group:'personal'},
  {key:'orientation',label:'Sexual orientation',options:['Straight','Gay','Lesbian','Bisexual','Queer','Asexual',skip],group:'personal'},
  {key:'disability',label:'Disability',options:[...yn,skip],group:'personal'},
  {key:'veteran',label:'Veteran or military service',options:[...yn,skip],group:'personal'},
  {key:'firstGen',label:'First in family to go to college',options:[...yn,skip],group:'personal'},
  {key:'startDate',label:'Earliest start date',date:true,group:'optional'},
  {key:'salary',label:'Pay you ask for',text:true,group:'optional'}
];
// Students reach these forms from Internships.com, so that is where they heard about the job.
const home='Internships.com';
const byKey=Object.fromEntries(asks.map(a=>[a.key,a]));
const personal=new Set(asks.filter(a=>a.group==='personal').map(a=>a.key));
const nations=[
  ['us',/\b(?:u ?s ?a?|united states(?: of america)?|america)\b/],['ca',/\bcanad(?:a|ian)\b/],['uk',/\b(?:uk|u k|united kingdom|great britain|britain|england|london)\b/],
  ['ie',/\b(?:ireland|dublin)\b/],['de',/\b(?:germany|berlin|munich)\b/],['fr',/\b(?:france|paris)\b/],['in',/\b(?:india|bangalore|bengaluru|hyderabad|mumbai)\b/],
  ['au',/\b(?:australia|sydney|melbourne)\b/],['sg',/\bsingapore\b/],['jp',/\b(?:japan|tokyo)\b/],['nl',/\b(?:netherlands|amsterdam)\b/],
  ['es',/\b(?:spain|madrid|barcelona)\b/],['it',/\bitaly\b/],['br',/\bbrazil\b/],['mx',/\bmexico\b(?! city)/],['ch',/\bswitzerland\b/],['pl',/\bpoland\b/],
  ['se',/\bsweden\b/],['il',/\bisrael\b/],['eu',/\b(?:eu|european union|eea|europe)\b/],['ae',/\b(?:uae|dubai|emirates)\b/],['rs',/\bserbia\b/],['pt',/\bportugal\b/],['kr',/\bkorea\b/],['hk',/\bhong kong\b/]
];
// Every other country by its English name. Georgia is left out because it is also a state.
const known=new Set(['US','GB','CA','IE','DE','FR','IN','AU','SG','JP','NL','ES','IT','BR','MX','CH','PL','SE','IL','EU','AE','RS','PT','KR','HK','GE']);
try{
  const say=new Intl.DisplayNames(['en'],{type:'region',fallback:'none'}),az=[...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'];
  for(const a of az)for(const b of az)if(!known.has(a+b)&&!/^(?:X|Q|Z|UK|UN|EZ|AA)/.test(a+b)){
    const n=say.of(a+b);if(n)nations.push([(a+b).toLowerCase(),new RegExp('\\b'+norm(n).replace(/[^a-z0-9 ]/g,'')+'\\b')]);
  }
}catch{}
const states=/,\s*(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY])\b/;
const metros=/\b(?:new york|nyc|san francisco|bay area|los angeles|chicago|boston|austin|seattle|denver|atlanta|dallas|houston|miami|philadelphia|palo alto|menlo park|mountain view|sunnyvale|san jose|san mateo|santa monica|washington dc|north america)\b/;
// Where a job is. An address can say so with a state or a well-known city.
const jobNations=raw=>{
  const s=String(raw||''),got=nationsIn(s.replace(/\bUS\b/g,'USA'));
  // A job offered in Seattle and Vancouver is in both countries.
  const home=metros.test(norm(s))||FWPolicy.stateNames.some(([,name])=>name!=='Georgia'&&s.includes(name));
  return home&&!got.includes('us')?['us',...got]:got.length||!states.test(s)?got:['us'];
};
// "contact us" is not the United States, so the bare pair only counts in capitals.
const nationsIn=raw=>{
  const s=norm(String(raw).replace(/\bus\b/g,' ').replace(/\bU\.S\.(?:A\.)?/g,'USA'));
  return nations.filter(([,re])=>re.test(s)).map(([k])=>k);
};
const decline=/\b(?:prefer not|decline|(?:dont|do not) (?:wish|want)|not to (?:say|answer|disclose|identify|specify)|rather not|choose not|not wish|undisclosed|no answer)\b/;

// The question itself, without the paragraph some employers put in front of it.
function core(raw){
  const parts=String(raw).replace(/\b(U\.S(?:\.A)?|e\.g|i\.e|etc|Inc|vs)\./g,m=>m.replace(/\./g,'')).split(/(?<=[?.!:])\s+|\n+/).filter(Boolean);
  const asked=parts.filter(s=>/\?/.test(s)&&!/^\W*if (?:yes|so|no|you (?:answered|selected))/i.test(s));
  // "How do you identify? (race/ethnicity)" asks about race.
  const note=asked.length===1&&parts[parts.indexOf(asked[0])+1];
  return asked.length?asked.join(' ')+(/^\([^)]{3,40}\)\W*$/.test(note||'')?' '+note:''):String(raw);
}
function followUp(raw){
  const t=norm(raw);
  if(/^(?:if (?:yes|so|you (?:answered|selected|responded|chose|checked|indicated|said) yes|you did|you do|any)|please (?:explain|describe|provide|specify|elaborate|share).{0,60}\bif (?:yes|so|you (?:answered|selected|responded) yes))\b/.test(t)||
     /\b(?:answered|selected|responded|answer (?:is|was)) yes\b/.test(t)&&/\b(?:explain|describe|provide|specify|detail|details|list|elaborate|share|name)\b/.test(t))return 'yes';
  if(/^if you(?:re| are) not (?:currently |legally )?(?:authori[sz]ed|eligible|able) to work\b/.test(t))return 'no';
  if(/^if you (?:currently |have )(?:previously |ever )?work(?:ed)?\b.{0,160}\b(?:provide|share|enter|list)\b/.test(t))return 'yes';
  if(/^if (?:no|you (?:answered|selected|responded|chose) no)\b/.test(t)&&/\b(?:explain|provide|specify|details?|share|why|context)\b/.test(t))return 'no';
  if(/^if (?:other|you (?:selected|answered|chose) other|others)\b|^if (?:your|the|latest)\b.{0,50}\bnot listed\b/.test(t)||/^other please (?:specify|explain)/.test(t))return 'other';
  return '';
}
// Questions that want a place, a date or a name, whatever words surround them.
const open=/^(?:(?:in|from|to|on|at|for) )?(?:which|what|where|when|who|whom|how|why)\b|\b(?:select|choose|indicate|tell us|let us know|share) (?:the|which|what|where|when|your)\b|\bwhy\b/;
const yesNo=new Set(['workAuthorized','authorizedAlone','sponsorship','over18','onsite','relocate','travel','available','priorEmployee','applied','referred','family','familyConflict','conflicts','government','nonCompete','criminal','background','canPerform','inCountry','accommodation']);
function concept(raw,ctx={}){
  const c=read(raw,ctx);
  if(yesNo.has(c)&&open.test(norm(core(raw)))){
    // A list of plain Yes and No answers settles it either way.
    if((ctx.options||[]).length&&['yes','no'].every(k=>ctx.options.some(o=>kindOf(o.label)===k)))return c;
    return c==='workAuthorized'?'status':'';
  }
  return c;
}
const tongues='english|spanish|french|german|italian|portuguese|mandarin|cantonese|chinese|japanese|korean|arabic|hindi|dutch|polish|swedish|russian|turkish|hebrew';
function read(raw,ctx){
  const all=norm(raw),q=norm(core(raw)),opts=(ctx.options||[]).map(o=>norm(o.label));
  if(!all||all.length>2600)return '';
  if(/^(?:why|describe|tell (?:us|me)|walk (?:us|me)|share (?:an|a|something)|what (?:interests|excites|about|motivates|are you|do you (?:like|hope|want))|how (?:do|have|would|are) you (?:use|using|approach|think))\b/.test(q))return '';
  // "If you were referred, who by?" A lone name or ID box, not the question itself.
  if(all.length<260&&!opts.length&&/\b(?:referr(?:ed|al|er|ing)|referee)\b/.test(all)&&/\b(?:name|names|who|whom|email|id|employee)\b/.test(all)&&(/^(?:if|please|who|whom|name|employee|referr\w*|the name)\b/.test(all))&&!/\b(?:program|references?|preferred)\b/.test(all)&&!/^(?:were|was|are|have|has|did) /.test(q))return 'referrer';
  if(followUp(raw))return '';
  const short=q.length<130;
  if(short&&/\blanguages?\b/.test(q)&&!/\b(?:program\w*|coding|query|scripting|model\w*)\b/.test(q)&&opts.filter(o=>new RegExp('^(?:'+tongues+')\\b').test(o)).length>2)return 'languages';
  if(short&&/\b(?:fluen\w*|proficien\w*|level)\b/.test(q)&&new RegExp('\\b(?:'+tongues+')\\b').test(q)&&!/^(?:do|are|can|is) /.test(q)&&!new RegExp('\\b(?:'+tongues+')\\b.*\\b(?:'+tongues+')\\b').test(q))return 'fluency';
  if(/\bf ?1\b/.test(q)&&/\b(?:cpt|opt|curricular|practical training)\b/.test(q)&&/^(?:are|will|do) you\b/.test(q))return 'cpt';
  // Signing, swearing and giving up legal rights are the student's own act.
  const oath=/\b(?:arbitrat\w*|affirm|declare|notetakers?|recorded|recording|signature|sign (?:here|below)|certify|under penalty|perjury|attest that|true (?:and|accurate|complete)|waive\w*)\b/.test(all);
  // Identity questions. The option list settles bare prompts such as "I identify as".
  const identity=(()=>{
    if(q.length>420&&!opts.length)return '';
    if(/\b(?:first generation|first gen|first in (?:your|my) (?:immediate )?family)\b/.test(q)&&/\b(?:college|university|student|professional|graduate|degree)\b/.test(q))return 'firstGen';
    if(/\b(?:which|what|select).{0,40}\bcommunit(?:y|ies)\b/.test(q))return '';
    if(/\bpronouns?\b/.test(q)&&!/pronounc|pronunciation/.test(q))return 'pronouns';
    if(/\btransgender\b/.test(q)&&!/\blgbt/.test(q)||/\bsex (?:you were |i was )?assigned at birth\b/.test(q)&&/\bsame\b/.test(q))return /\bsame\b/.test(q)?'cisgender':'transgender';
    if(/\blgbt\w*|\bqueer community\b/.test(q))return 'lgbtq';
    if(/\bsexual orientation\b|\bsexuality\b/.test(q))return 'orientation';
    if(/\b(?:veteran|military|armed forces|uniformed services?)\b/.test(q)&&!/\b(?:spouse|clearance|customers?|experience (?:with|in|selling))\b/.test(q))return 'veteran';
    if(/\bdisabilit(?:y|ies)\b|\bdisabled\b/.test(q)&&!/\baccommodat|\badjustment|\battach|\bupload|\bdocument/.test(q))return 'disability';
    if(/\b(?:hispanic|latin[oaxe]\w*)\b/.test(q)&&!/\brace\b|\bracial\b/.test(q))return 'hispanic';
    if(/\b(?:race|racial|ethnic\w*)\b/.test(q))return 'race';
    if(/\bgender\b|^sex$/.test(q)&&!/\b(?:pay|equality|diversity (?:program|initiative))\b/.test(q))return 'gender';
    if(/\b(?:identify|identity)\b/.test(q)&&opts.length){
      if(opts.some(o=>/^(?:male|man)\b/.test(o))&&opts.some(o=>/^(?:female|woman)\b/.test(o)))return 'gender';
      if(opts.some(o=>/\basian\b/.test(o))&&opts.some(o=>/\bblack\b/.test(o)))return 'race';
      if(opts.some(o=>/\b(?:bisexual|heterosexual)\b/.test(o)))return 'orientation';
    }
    return '';
  })();
  if(/\b(?:consent|agree|acknowledge|understand)\b/.test(all)&&/\b(?:demographic|self identification|diversity)\b/.test(all)&&
     /\b(?:survey|data|information|responses?|collect\w*|process\w*)\b/.test(all)&&!oath)return 'notices';
  if(identity)return identity;

  const yours=/\b(?:are|do|did|will|would|have|can|could|is|were|has) (?:you|your|any|there|anyone|a)\b|\b(?:requesting|require|need)\b/.test(q);
  if(/\bsponsor\w*\b|\bimmigration (?:support|assistance|related)\b|\brequire\b.{0,80}\b(?:petition|immigration)\b|\bdo you (?:currently )?(?:need|require) (?:a )?work (?:authori[sz]ation|visa|permit)\b/.test(q)&&!/\b(?:executive|event|corporate|brand|club) sponsor|sponsorships? (?:deals?|sales|packages?)\b/.test(q)){
    if(/\bwithout\b.{0,60}\b(?:sponsor\w*|immigration)\b/.test(q))return /\b(?:not|unable|cannot)\b/.test(q)?'':'authorizedAlone';
    // One box, two questions: "are you authorized, and will you need sponsorship?"
    if(/\b(?:are you|do you have)\b.{0,60}\bauthori[sz].{0,90}\b(?:and|or)\b.{0,20}\b(?:will|do|would) you\b.{0,60}\bsponsor/.test(q))return '';
    if(/\b(?:not|dont|wont) (?:need|require)\b|\bunderstand\b|\b(?:we|company) (?:do not|cannot|are unable|is unable|does not)\b/.test(q))return '';
    if(/\b(?:other|additional|more) (?:context|details?|information)\b/.test(q))return '';
    return yours||/^(?:visa )?sponsorship|^will|^do/.test(q)?'sponsorship':'';
  }
  if(/\b(?:sponsor\w*)\b/.test(all)&&/\b(?:confirm|understand|acknowledge|ok|okay|aware)\b/.test(q))return '';
  if(/\bu ?s persons?\b|\b(?:u ?s|united states) citizen\b|\bcitizenship\b|\b(?:right|authori[sz]ation|visa|immigration|work) (?:to work )?status\b|\bworking rights\b(?=.*\bwhat\b)|^what (?:are|is) your (?:current )?(?:work|working|visa|immigration)\b/.test(q)&&
     !/\bvisa status\b.*\bsponsor/.test(q)){
    if(/\bare you (?:currently )?(?:a |an )?(?:u ?s|united states) (?:citizen|person)/.test(q))return /permanent|resident|person/.test(q)?'residentOrCitizen':'citizen';
    return 'status';
  }
  if(/^(?:u ?s )?work authori[sz]ation(?: status)?$/.test(q))return 'status';
  if(/\b(?:authori[sz]ed|eligible|entitled|permitted|allowed|authori[sz]ation|eligibility|right|rights|permission|permit)\b.{0,30}\b(?:work|employ\w*)\b|\bwork(?:ing)? (?:authori[sz]ation|rights|permit|eligibility)\b/.test(q)){
    if(/\b(?:not|unable)\b.{0,12}\b(?:authori|eligible|entitled)/.test(q)||/\brequire (?:a )?work (?:authori|permit)|\bpermit you\b/.test(q)||/\bproof\b|\bverif|\bdocument/.test(q)&&!/\bable to\b|\bcan you\b/.test(q))return '';
    return /\b(?:permanent|unrestricted|any employer|indefinite\w*|unlimited)\b/.test(q)?'authorizedAlone':'workAuthorized';
  }
  if(/\b18\b/.test(q)&&/\b(?:age|years?|old|older|over|least)\b/.test(q)&&!/\b(?:months?|under|below|experience|weeks?|hours?)\b/.test(q))return 'over18';
  if(/\blegal (?:working )?age\b/.test(q))return 'over18';
  if(/\bessential (?:functions|duties|job functions)\b/.test(q)&&/\bable\b|\bcan you\b|\bperform\b/.test(q)&&!/\bin ?office attendance\b/.test(q))return /\bunable\b|\bprevent\b/.test(q)?'':'canPerform';

  const official=/\b(?:government|public|foreign|elected) (?:officials?|employees?|office)\b|\bpolitically exposed\b|\bemployed by (?:a|any|the) (?:\w+ ){0,4}government\b|\bgovernment (?:agency|entity|body)\b/.test(q);
  if(official&&/\b(?:are|have|has|do|is|were) (?:you|any)\b/.test(q)&&!/\b(?:experience|sell\w*|customers?|clients?|clearance)\b/.test(q))return 'government';
  const kin=/\b(?:relatives?|family|spouse|household|parents?|siblings?|related to|partner|romantic\w*|personal relationships?|close relationships?|familial)\b/.test(q);
  if(kin&&/\b(?:work\w*|employ\w*|relationships?|related|auditor|associated|interest)\b/.test(q)&&/\b(?:do|are|is|have|does|has) (?:you|any|there|anyone|a|your)\b/.test(q)&&!/\b(?:family (?:business|friendly|office)|(?:need|leave|plan)|experience)\b/.test(q))
    return /\bconflicts?\b|\boutside\b|\binterests?\b|\bbusiness (?:relationship|dealings)\b/.test(q)?'familyConflict':'family';
  if(/\bconflicts? of interest\b|\boutside (?:business|employment|activit\w*|work|jobs?)\b|\b(?:other|secondary) (?:employment|business interests?)\b|\bboard (?:seat|member|of directors)\b|\b(?:financial|ownership) interest\b/.test(q)&&yours&&!/\bexperience\b/.test(q))return kin?'familyConflict':'conflicts';
  if(!/\bcomments?\b/.test(q)&&/\bnon ?compet\w*|\bnon ?solicit\w*|\brestrictive covenants?\b/.test(q)||/\b(?:agreements?|obligations?|restrictions?|contract)\b.{0,90}\b(?:post employment restrictions?|restrict|limit|prohibit|prevent|impact|interfere|affect|conflict)\b/.test(q)&&/\b(?:subject|bound|party|signed|have|under)\b/.test(q)&&yours&&!/\bcomments?\b/.test(q))return 'nonCompete';
  if(/\bconvict\w*|\bfelon\w*|\bmisdemeanou?rs?\b|\bcriminal\b/.test(q)&&!/\bbackground check\b|\bcriminal justice\b/.test(q)&&yours)return 'criminal';
  if(/\bbackground (?:check|screen\w*|investigation)\b|\bdrug (?:test|screen)\w*\b/.test(q)&&/\b(?:willing|agree|consent|able|comfortable|submit|undergo|pass)\b/.test(q)&&!oath)return 'background';
  if(/\bhow did you (?:first |initially |originally )?(?:hear|learn|find|discover|come across|become aware|get to know)\b|\bhow (?:have you )?(?:first )?(?:heard|learned)\b|\bwhere did you (?:first )?(?:hear|find|learn|see|discover)\b|^(?:referral|application|candidate|lead|job) source\b|^source$|\bhow you heard\b|\bhow did you connect with\b/.test(q))return 'source';
  if(/^do you (?:personally )?know (?:any|some)(?:one|body)?\b.{0,60}\b(?:work\w*|employees?|team members?)\b/.test(q))return 'referred';
  if(/\b(?:referred|referral)\b/.test(q)&&!/\bprogram\b/.test(q))return /\b(?:were|are|have|has|did|was|is) (?:you|a|an|any|anyone|someone)\b/.test(q)?'referred':'';
  if(/\b(?:applied|interviewed|application)\b/.test(q)&&/\b(?:before|previously|past|ever|prior|last|already)\b/.test(q)&&/\b(?:have|did) you\b/.test(q)&&!/\b(?:applied (?:to|for) (?:a )?(?:grants?|patents?)|applied (?:machine|knowledge|research|statistic\w*))\b/.test(q))return 'applied';
  if(!/\brelocat|\bstill\b|\bdo you know\b|\blocated\b/.test(q)&&/\b(?:work(?:ed|ing|s)?|employed|employee|employment|contractor|contracted|intern(?:ed)?)\b/.test(q)&&/\b(?:previous(?:ly)?|ever|currently|in the past|former(?:ly)?|before|prior|past|current)\b/.test(q)&&/\b(?:have|are|were|do|did) you\b|\byou have\b/.test(q)){
    const own=(ctx.employers||[]).some(n=>n.length>2&&squash(q).includes(n));
    const target=/\b(?:employed|worked|work|working|interned|contracted|contractor|employee|intern|consult\w*)\b.{0,45}\b(?:for|at|by|with|of) (?!a\b|an\b|the following\b|any of the following\b|customers\b|clients\b|data\b|other\b|startups?\b)(?:any |our |this |the |us\b|\w)/.test(q);
    const skill=/\b(?:years?|experience|skills?|tools?|software|python|sql|excel|customers|clients|teams?|projects?|remote\w*|night|weekends?|industry|environment|student|studying)\b/.test(q);
    if((own||/\b(?:our|this|the) (?:company|firm|organi[sz]ation)\b|\b(?:for|at|by|with) us\b/.test(q)||/[A-Z]/.test(String(core(raw)).slice(1).replace(/\bI\b/g,''))&&target)&&(!skill||own&&/\bemployed\b|\bworked (?:for|at)\b/.test(q)))return 'priorEmployee';
  }
  const willing=/\b(?:willing|able|comfortable|open|excited|happy|ok|okay|agree|prepared|can you|could you|will you|would you|accommodate|commit|meet|available|do you confirm|acknowledge|interested)\b/.test(q);
  if(/\brelocat\w*\b/.test(q))return /\b(?:assistance|support|package|reimburse\w*|expenses?|stipend|help|cost)\b/.test(q)?'':willing||/\b(?:do|are|have) you\b|^relocat/.test(q)?'relocate':'';
  if(/\b(?:need|requir\w*|request\w*|have|are there)\b.{0,60}\b(?:accommodations?|adjustments?)\b/.test(q)&&!/\bif you\b.{0,20}\b(?:need|require)\b/.test(q))return 'accommodation';
  const place=/\b(?:on ?site|in ?office|in ?person|offices?|hybrid|commut\w*|work location)\b/;
  if(willing&&(has(place,q)||has(place,all)&&/\b(?:this|requirement|accommodate|schedule|arrangement)\b/.test(q))&&!/\b(?:unable|not able|cannot|microsoft office|office (?:suite|manager|365)|remote only|interview\w* in ?person)\b/.test(q)&&!/\b(?:do|are) you (?:currently )?(?:live|reside|based|located)\b/.test(q))return 'onsite';
  if(willing&&/\btravel\b/.test(q)&&!/\bexperience\b/.test(q))return 'travel';
  if(willing&&/\b(?:intern(?:ship)?|full ?time|40 hours|duration|weeks?|summer|months?|shifts?|weekends?|hours)\b/.test(q)&&/\b(?:commit|available|able to (?:work|start|commit|attend|complete)|willing to work|work full)\b/.test(q)&&!/\bwhen\b|\bwhat\b|\bhow many\b|\bvisa\b/.test(q))return /\bare you (?:currently |already |now )?(?:live|living|reside|residing|based|located)\b/.test(all)?'':'available';
  if(/\b(?:sms|text messages?|texts?|whatsapp)\b/.test(q)&&/\b(?:consent|agree|receive|opt)\b/.test(q))return 'texts';
  if(!oath&&(/\bprivacy\b|\bgdpr\b|\bdata (?:consent|protection|processing|policy)\b|\bprocess\w*\b.{0,40}\b(?:personal )?(?:data|information)\b|\bcandidate (?:notice|statement)\b/.test(all)||
     /\b(?:ai|artificial intelligence)\b/.test(all)&&/\b(?:policy|guidelines?|attestation|assistance|tools?|usage|use)\b/.test(all)&&/\b(?:acknowledge|agree|attest\w*|confirm|understand|comply|read|adhere|abide)\b/.test(all)&&!/\bhow\b/.test(q)))
    return /\b(?:sell|third part\w* marketing)\b/.test(q)?'':'notices';
  if(!oath&&/\b(?:future (?:job |career )?(?:opportunit\w*|openings?|roles?|positions?)|talent (?:pool|community|network)|contact (?:you|me) (?:about|regarding|for) (?:\w+ ){0,2}(?:opportunit\w*|openings?|roles?))\b/.test(q)&&/\b(?:consent|agree|contact|keep|retain|considered|like|email me)\b/.test(q))return 'future';
  if(short&&/\b(?:salary|compensation|pay|wage|remuneration|hourly rate)\b/.test(q)&&/\b(?:expect\w*|desired|require\w*|target|range|looking)\b/.test(q)&&!/\b(?:comfortable|align\w*|within|ok|current)\b/.test(q))return 'salary';
  if(short&&/\bnotice period\b/.test(q)&&!/\bcomments?\b/.test(q))return 'notice';
  if(short&&!ctx.record&&(/\b(?:earliest|when|what|available|availability|ideal|preferred|desired|potential)\b.{0,50}\b(?:start\w*|begin|join)\b/.test(q)||/^(?:available )?start date$/.test(q))&&!/\bdeadline\b|\bgraduat|\bdid you\b|\bph ?d\b|\bfull ?time (?:offer|role|employment)\b|\bpermanent\b/.test(q))return 'startDate';
  if(short&&/^(?:are you|do you) (?:currently |presently )?(?:based|located|living|live|reside|residing) in\b/.test(q)&&nationsIn(raw).length===1&&!/\btime ?zone\b| or /.test(q)&&/\b(?:u ?s|usa|united states|uk|united kingdom|canada|india|germany|ireland|australia|singapore|france|mexico|brazil|eu)$/.test(q))return 'inCountry';
  return '';
}
const squash=s=>norm(s).replace(/ /g,'');
const suffix=/(?:inc|llc|ltd|corp|corporation|company|technologies|labs|group|holdings|plc|careers|jobs)$/;
const names=list=>String(Array.isArray(list)?list.join(','):list||'').split(/[,;\n]| and /).map(s=>squash(s).replace(suffix,'')).filter(s=>s.length>1&&!/^(?:none|no|na|unemployed|retired|selfemployed)$/.test(s));
const same=(a,b)=>a===b||a.length>3&&b.startsWith(a)||b.length>3&&a.startsWith(b);
function homeNation(p){return nationsIn(String(p.country||'').replace(/^us$/i,'USA'))[0]||''}

// Turn a concept into the student's answer. '' means it stays with the student.
function answer(c,p,ctx={}){
  const a=p.answers;
  if(!a||!a.confirmed)return null;
  const own=v=>v&&{value:v,basis:'Your saved answer'};
  const guess=(v,basis)=>v&&{value:v,basis,check:true};
  const abroad=()=>{
    const named=nationsIn(ctx.raw||''),home=homeNation(p),job=jobNations(ctx.place);
    if(named.length)return named.length>1||!home||named[0]!==home;
    if(job.length)return !job.includes(home);
    // "The country where this job is" can't be answered until the page says which country.
    // A page that never gives a place is taken to be hiring at home, and the student checks it.
    return !home||!!clean(ctx.place);
  };
  const placed=()=>!!(nationsIn(ctx.raw||'').length||jobNations(ctx.place).length);
  switch(c){
    case 'workAuthorized':case 'sponsorship':return abroad()?null:placed()?own(a[c]):guess(a[c],'No place given, so your own country is assumed');
    case 'source':return guess(home,'Where you found this job');
    case 'referrer':return a.referred==='Yes'?null:{...guess('N/A','You said nobody referred you'),spare:true};
    case 'authorizedAlone':return abroad()||!a.workAuthorized||!a.sponsorship?null:guess(a.workAuthorized==='Yes'&&a.sponsorship==='No'?'Yes':'No','From your work permission answers');
    case 'citizen':case 'residentOrCitizen':case 'status':{
      const s=a.citizenship;if(!s||s===skip||abroad())return null;
      if(c==='status')return own(s);
      return guess(s==='Citizen'||c!=='citizen'&&s==='Permanent resident'?'Yes':'No','From your citizenship answer');
    }
    case 'family':case 'familyConflict':{
      const here=names(ctx.employers),asked=squash(ctx.raw||'');
      if(!here.length)return null;
      const hit=names(a.familyEmployers).some(n=>here.some(h=>same(n,h))||n.length>3&&asked.includes(n));
      if(hit)return guess('Yes','You said family works here');
      return c==='family'||a.conflicts==='No'?guess('No','No family listed at this company'):null;
    }
    case 'priorEmployee':{
      const jobs=(Array.isArray(p.experience)?p.experience:[]).map(r=>r?.company).concat(p.company||[]).filter(Boolean);
      const text=squash(core(ctx.raw||'')),worked=names(jobs).some(n=>n.length>3&&text.includes(n)||names(ctx.employers).some(h=>same(n,h)));
      return guess(worked?'Yes':'No',worked?'This company is in your work history':'Not in your work history');
    }
    case 'canPerform':case 'background':case 'travel':case 'available':case 'future':return guess('Yes','Usual answer');
    case 'cpt':return ['Citizen','Permanent resident'].includes(a.citizenship)?guess('No','From your citizenship answer'):null;
    case 'languages':return guess(a.languages,'Your usual answer');
    case 'fluency':{
      const tongue=norm(core(ctx.raw)).match(new RegExp('\\b(?:'+tongues+')\\b'))?.[0];
      return !tongue||!a.languages?null:guess(names(a.languages).includes(tongue)?'Fluent':'None','From the languages you speak');
    }
    case 'texts':return guess('No','Usual answer');
    case 'inCountry':{const home=homeNation(p),n=nationsIn(ctx.raw||'')[0];return home&&n?guess(home===n?'Yes':'No','From your address'):null}
    case 'cisgender':return a.transgender===skip?own(skip):a.transgender?own(a.transgender==='No'?'Yes':'No'):null;
    case 'lgbtq':{
      if(a.lgbtq)return own(a.lgbtq);
      return a.transgender==='Yes'||a.orientation&&![skip,'Straight'].includes(a.orientation)?guess('Yes','From your other answers'):null;
    }
    case 'notice':return guess('None','Usual answer');
    case 'startDate':case 'salary':return own(a[c]);
    default:{
      const row=byKey[c];
      if(!row||!a[c])return null;
      return personal.has(c)?own(a[c]):guess(a[c],'Your usual answer');
    }
  }
}
const kindOf=s=>{
  const n=norm(s);
  if(decline.test(n))return 'decline';
  if(/^(?:no|n|false)\b|^i (?:do|am|have|will|would|can|did|was) ?not\b|^i (?:dont|havent|wont|cant|cannot|didnt|wasnt)\b|^i have never\b|^never\b|^not (?:a|an|currently|authorized|willing)\b/.test(n))return 'no';
  if(/^(?:yes|y|true)\b|^i (?:do|am|have|will|would|can|did|was|agree|acknowledge|consent|confirm|understand|accept|identify)\b|^(?:agree|acknowledge|accept|confirm|consent)\w*\b/.test(n))return 'yes';
  if(/^(?:none|not applicable|n a|na)\b/.test(n))return 'none';
  return '';
};
const words={
  gender:{Woman:/^(?:cis(?:gender)? )?(?:female|woman|women)\b/,Man:/^(?:cis(?:gender)? )?(?:male|man|men)\b/,'Non-binary':/\bnon ?binary\b|\bgender ?(?:queer|nonconforming|non conforming)\b/},
  pronouns:{'She/her':/^she her\b/,'He/him':/^he him\b/,'They/them':/^they them\b/},
  race:{Asian:/^asian\b/,'Black or African American':/^black\b|^african american\b/,White:/^(?:white|caucasian)\b/,'Native American or Alaska Native':/^(?:american indian|native american|indigenous|alaska)/,
    'Native Hawaiian or Pacific Islander':/^(?:native hawaiian|pacific islander|hawaiian)/,'Middle Eastern or North African':/^middle eastern|^north african|^mena\b/,'Two or more races':/^(?:two or more|multi ?racial|mixed|2 or more|biracial)/,'Hispanic or Latino':/^(?:hispanic|latin)/},
  orientation:{Straight:/\b(?:straight|heterosexual)\b/,Gay:/^gay\b/,Lesbian:/\blesbian\b/,Bisexual:/^bisexual\b/,Queer:/^queer\b/,Asexual:/^asexual\b/},
  status:{Citizen:/\bcitizen\b|\bi am a u ?s person\b/,'Permanent resident':/\bpermanent resident\b|\bgreen card\b|\bi am a u ?s person\b/,'Work visa':/\bh ?1 ?b\b|\bwork visa\b/,'Student visa':/\bf ?1\b|\bstudent visa\b|\bopt\b/}
};
const only=list=>list.length===1?list[0]:null;
function pick(options,c,value,p){
  if(globalThis.FWFacts?.owns(c))return FWFacts.pick(options,c,value);
  const opts=options.map(o=>({o,n:norm(o.label||o.value),k:kindOf(o.label||o.value)})).filter(x=>x.n);
  if(!opts.length||!value)return null;
  const take=list=>only(list)?.o||null;
  if(value===skip)return take(opts.filter(x=>x.k==='decline'));
  if(c==='source'){
    // Internships.com, then a plain "job board", then "Other". Naming any other site would be untrue.
    const rival=/\b(?:linked ?in|indeed|glassdoor|handshake|zip ?recruiter|monster|built ?in|google|wellfound|angel ?list|simplify|ripple ?match|way ?up|otta|the muse|company|career|our)\b/;
    const campus=/\b(?<!non )(?:school|university|college|campus|alumni|diversity|internal|company|career center)\b/;
    return take(opts.filter(x=>/\binternships? ?com\b|\bchegg\b/.test(x.n)))||opts.find(x=>!campus.test(x.n)&&/\bjob ?(?:board|site|search site|posting site|listing|portal)s?\b/.test(x.n)&&(!rival.test(x.n)||/^(?:an? )?(?:(?:online|external|other|third party) )?job ?(?:board|site|portal)s?\b/.test(x.n)&&(/\b(?:e ?g|such as|etc|or|like|example)\b/.test(x.n)||(x.n.match(RegExp(rival,'g'))||[]).length>1)))?.o||
      opts.find(x=>/^(?:other|not listed|none of the above)$/.test(x.n))?.o||opts.find(x=>/^other\b/.test(x.n)&&!/\b(?:employee|referr|conference|event|social|school|university|company)/.test(x.n))?.o||null;
  }
  if(words[c]){
    const re=words[c][value];
    if(!re)return null;
    if(c==='status')return take(opts.filter(x=>re.test(x.n)&&!/\bnot a\b|\bneither\b|\bnone of\b|\b(?:different|another|other) country\b|\bcuba\b/.test(x.n)));
    const hits=opts.filter(x=>x.k!=='decline'&&re.test(x.n));
    return take(hits);
  }
  if(c==='fluency')return value==='Fluent'?opts.find(x=>/^(?:native|bilingual|mother)\b/.test(x.n))?.o||opts.find(x=>/^c2\b/.test(x.n))?.o||opts.find(x=>/^(?:fully |completely )?fluent\b|\bnative (?:or|level|speaker)\b/.test(x.n))?.o||null:
    opts.find(x=>/^(?:none|no\b|not\b|zero|n a\b|do not|i do not)/.test(x.n))?.o||null;
  if(c==='notice')return take(opts.filter(x=>/^(?:none|immediate\w*|no notice|0)\b/.test(x.n)));
  if(c==='permission')return permits(options);
  const yes=value==='Yes'||value==='true';
  if(!yes&&value!=='No')return take(opts.filter(x=>x.n===norm(value)));
  if(c==='veteran'){
    // Forms list "not a veteran" beside several protected classes.
    if(!yes)return take(opts.filter(x=>x.k!=='decline'&&/\bnot\b.{0,14}\bveteran\b|\bno military\b|\bnever served\b/.test(x.n)))||take(opts.filter(x=>x.k==='no'));
    return take(opts.filter(x=>x.k!=='decline'&&!/\bnot\b|\bspouse\b|\bactive duty\b/.test(x.n)&&/\bveteran\b|^yes\b/.test(x.n)));
  }
  if(c==='hispanic'||c==='disability'||c==='transgender'){
    const re={hispanic:/\b(?:hispanic|latin\w*)\b/,disability:/\bdisabilit/,transgender:/\btrans/}[c];
    const hit=take(opts.filter(x=>x.k===(yes?'yes':'no')));
    return hit||take(opts.filter(x=>x.k!=='decline'&&re.test(x.n)&&(/\bnot?\b|\bdont\b/.test(x.n)!==yes)));
  }
  if(c==='workAuthorized'&&yes&&opts.filter(x=>x.k!=='no'&&x.k!=='decline').length>1){
    // "Yes, no restriction" beside "Yes, but I will need sponsorship": the sponsorship answer decides.
    const need=x=>/\b(?:sponsor\w*|visa|restriction\w*|but|require|permit|temporar\w*)\b/.test(x.n)&&!/\b(?:no|not|without|any)\b.{0,24}\b(?:sponsor\w*|visa|restriction\w*|require\w*)\b/.test(x.n);
    const mine=opts.filter(x=>(x.k==='yes'||/\bauthori[sz]ed\b/.test(x.n))&&!/\bnot (?:currently )?(?:legally )?authori/.test(x.n));
    const free=mine.filter(x=>!need(x));
    return p?.answers?.sponsorship==='No'?take(free)||take(free.filter(x=>/^yes$/.test(x.n))):p?.answers?.sponsorship==='Yes'?take(mine.filter(need)):null;
  }
  const side=opts.filter(x=>x.k===(yes?'yes':'no'));
  if(side.length===1)return side[0].o;
  if(!side.length){
    if(!yes)return take(opts.filter(x=>x.k==='none'));
    return opts.length===1&&['notices','future'].includes(c)&&!/\b(?:arbitrat\w*|certify)\b/.test(opts[0].n)&&opts[0].k!=='no'&&opts[0].k!=='decline'?opts[0].o:null;
  }
  if(yes&&['onsite','relocate'].includes(c))return take(side.filter(x=>/\b(?:relocat\w*|willing)\b/.test(x.n)));
  // "No" beside "No, but..." is still a plain No.
  return take(side.filter(x=>/^(?:yes|no)$/.test(x.n)));
}
// "I am authorized to work for any employer" beside "I require sponsorship": two saved answers settle it.
const free=/\bany (?:\w+ )?employer\b|\bwithout (?:\w+ ){0,2}sponsorship\b|\b(?:not|dont|no,? i (?:do|will) not)\b.{0,18}\b(?:require|need)\b.{0,40}\bsponsor/,tied=/\b(?:require\w*|needs?|will require)\b.{0,60}\bsponsor|\brequires? (?:a )?(?:sponsor|renewal)/;
function permits(options){
  const l=(options||[]).map(o=>({o,n:norm(o.label)})),bound=l.filter(x=>tied.test(x.n)&&!free.test(x.n));
  const open=l.filter(x=>!bound.includes(x)&&(free.test(x.n)||/\bauthori[sz]ed to work\b.{0,70}\bcitizen\b.{0,30}\bresident\b/.test(x.n)));
  // "By nationality" or "by permit" is a different question, and only the student knows.
  const how=l.some(x=>x!==open[0]&&!bound.includes(x)&&/\b(?:nationality|citizen|national|resident)\b/.test(x.n)&&!/\bnot\b/.test(x.n));
  return bound.length&&open.length===1&&!how?open[0].o:null;
}
function resolve(raw,p,ctx={}){
  if(!p?.answers?.confirmed)return null;
  let c=concept(raw,ctx);
  if((!c||c==='status'||c==='workAuthorized'||c==='authorizedAlone')&&p.answers.workAuthorized==='Yes'&&p.answers.sponsorship==='No'&&permits(ctx.options)&&
    /\b(?:authori[sz]\w*|eligib\w*|right to work|work status|visa)\b/.test(norm(raw))&&answer('sponsorship',p,{...ctx,raw}))return {concept:'permission',value:'Yes',basis:'From your work permission answers',check:true};
  // A required list with one entry is a receipt for a notice, whatever its title says.
  if(!c&&ctx.options?.length===1&&!/^(?:no|none|n a)\b/.test(norm(ctx.options[0].label))&&/\b(?:privacy|data|notice|policy|review the note)\b/.test(norm(raw+' '+ctx.options[0].label))&&
    /\b(?:acknowledge\w*|confirm\w*|understand|read|agree|received?|receipt)\b/.test(norm(ctx.options[0].label))&&!/\b(?:arbitrat\w*|certif\w*|true|accurate|sms|text messages?|marketing|newsletter|talent (?:pool|community)|future (?:roles|opportunities))\b/.test(norm(raw+' '+ctx.options[0].label)))c='notices';
  // A custom menu hides that entry until it opens. pick() then insists on a single receipt.
  if(!c&&ctx.kind==='combo'&&!ctx.options?.length&&/^(?:before (?:you )?submit\w*.{0,60}|please )(?:carefully )?(?:review|read) the (?:linked document|(?:privacy )?(?:note|notice|policy))(?: below)?$|^point of data transfer$/.test(norm(raw)))c='notices';
  const got=c&&answer(c,p,{...ctx,raw});
  if(!got)return globalThis.FWFacts?.resolve(raw,p,{...ctx,asked:c})||null;
  if(c==='race'&&p.answers.hispanic==='Yes'&&(ctx.options||[]).length){
    const o=pick(ctx.options,'race','Hispanic or Latino');
    if(o)return {concept:c,...got,value:'Hispanic or Latino'};
  }
  return {concept:c,...got};
}
const defaults=()=>Object.fromEntries(asks.filter(a=>a.value).map(a=>[a.key,a.value]));
globalThis.FWBank={core,asks,skip,personal,home,concept,followUp,answer,pick,resolve,defaults,names,squash,kindOf,nationsIn,jobNations};
})();
