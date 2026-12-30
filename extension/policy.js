(()=>{
'use strict';
if(globalThis.FWPolicy)return;
function norm(s=''){
  return String(s??'').normalize('NFKC').replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()
   .replace(/['’]/g,'').replace(/[^\p{L}\p{N}+#]+/gu,' ').trim();
}
const clean=s=>String(s??'').replace(/\s+/g,' ').trim();
const states='AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut|DE Delaware|FL Florida|GA Georgia|HI Hawaii|ID Idaho|IL Illinois|IN Indiana|IA Iowa|KS Kansas|KY Kentucky|LA Louisiana|ME Maine|MD Maryland|MA Massachusetts|MI Michigan|MN Minnesota|MS Mississippi|MO Missouri|MT Montana|NE Nebraska|NV Nevada|NH New Hampshire|NJ New Jersey|NM New Mexico|NY New York|NC North Carolina|ND North Dakota|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington|WV West Virginia|WI Wisconsin|WY Wyoming|DC District of Columbia'.split('|').map(s=>[s.slice(0,2),s.slice(3)]);
const stateNames=states.map(x=>[x[0],x[1]]);
const countries=[['us','usa','u s','u s a','united states','united states of america'],['ca','canada'],['uk','gb','great britain','united kingdom'],['de','germany','deutschland'],['fr','france'],['in','india'],['ie','ireland'],['au','australia'],['br','brazil','brasil'],['sg','singapore'],['es','spain','españa'],['nl','netherlands'],['it','italy','italia'],['jp','japan'],['mx','mexico','méxico']];
const months='January February March April May June July August September October November December'.split(' ');
const groupLookup=new Map();
function aliases(value,key){
  const n=norm(value);
  if(!n)return [];
  const sets=key==='state'?states:key==='country'?countries:key==='month'?months.map((m,i)=>[m,m.slice(0,3),String(i+1),String(i+1).padStart(2,'0')]):[];
  if(!sets.length)return [n];
  if(!groupLookup.has(key)){
    const table=new Map();
    for(const g of sets){const names=g.map(norm);for(const v of names)table.set(v,names)}
    groupLookup.set(key,table);
  }
  return groupLookup.get(key).get(n)||[n];
}
function matches(label,value,key){
  let s=clean(label);
  if(key==='country')s=s.replace(/\s*\(?\+\d[\d -]*\)?$/,'');
  const a=aliases(value,key);
  if(a.includes(norm(s)))return true;
  // A code and a name must identify the same state, with no third qualifier.
  const pair=key==='state'&&a.length===2&&s.match(/^([a-z ]+?)(?: *[-–—] *([a-z ]+)| *\(([a-z ]+)\))$/i);
  return !!pair&&a.every(part=>[norm(pair[1]),norm(pair[2]||pair[3])].includes(part));
}
// Never pick by position, similarity threshold or opaque option ID alone.
function choose(list,value,key){
  const hits=[];
  if(['country','state','month'].includes(key)){
    for(const x of list){if(matches(x.label,value,key))hits.push(x);if(hits.length>1)return null}
  }else{
    const target=norm(value);if(!target)return null;
    for(const x of list){if(norm(x.label)===target)hits.push(x);if(hits.length>1)return null}
  }
  if(hits.length===1)return hits[0];
  if(!hits.length&&key==='month'){
    const code=list.filter(x=>aliases(value,key).includes(norm(x.value)) && !norm(x.label));
    if(code.length===1)return code[0];
  }
  return null;
}
// Menus name a school their own way: "Ohio State University - Columbus", "University of Texas at Austin (UT)".
// Returns the one row that is this school, -1 for none and -2 when several campuses fit.
const schoolWords=s=>norm(s).split(' ').filter(w=>!/^(?:the|of|at|in|and)$/.test(w)).sort().join(' ');
function school(labels,wanted,city=''){
  const one=test=>{const hits=labels.flatMap((s,i)=>test(clean(s))?[i]:[]);return hits.length===1?hits[0]:hits.length?-2:-1};
  const want=schoolWords(wanted);
  if(!want)return -1;
  let hit=one(s=>norm(s)===norm(wanted));
  if(hit===-1)hit=one(s=>schoolWords(s)===want||schoolWords(s.replace(/\s*\([^)]*\)\s*$/,''))===want);
  if(hit!==-1)return hit;
  const campus=s=>s.split(/\s+[-–—]\s+|,\s*|\s*\(|-(?=[A-Z])/);
  hit=one(s=>campus(s).length>1&&schoolWords(campus(s)[0])===want);
  return hit===-2&&norm(city)?one(s=>schoolWords(campus(s)[0])===want&&norm(campus(s).slice(1).join(' ')).includes(norm(city))):hit;
}
// The same heading must constrain both the ownership of contact fields
// and the choice of job record. Match ranking language in either order.
function jobHeading(title){
  return /^(?:employment|experience|employer|company)$/.test(title)||
    /\b(work (?:experience|history|entry|record)|employment (?:history|record|details|experience)|experience \d+|job \d+|employer \d+)\b/.test(title)||
    /\b(?:job|role|employer|company|position|employment|experience)\b/.test(title)&&
    /\b(?:current|present|previous|last|earlier|former|prior|past|before|after|preceding|following|next|recent|latest|oldest|earliest|penultimate|antepenultimate|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th))\b/.test(title);
}
// A field ID can identify another person even when the question sounds personal.
// Ignore only full opaque UUIDs, not the human-readable prefix or suffix.
const contactHintWords=new Set(('your applicant candidate contact academic student school edu university college personal '+
  'e mail email emailaddress address confirm confirmation re enter mobile phone phonenumber telephone tel number '+
  'dial dialing country calling code national international prefix with including without job application question '+
  'answer answers custom form field text value input id').split(' '));
function applicantContact(title,hint,section,group){
  const tokens=norm(String(hint??'').replace(/\b[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\b/ig,' '));
  if(tokens.split(' ').some(w=>w&&!/^[a-z]?\d+$/.test(w)&&!contactHintWords.has(w)))return false;
  const neutral=/^(?:(?:your|my|personal|applicant|candidate|student|basic|general|academic|application|additional|job|your contact|personal contact|applicant contact|candidate contact|contact) )?(?:information|info|details|profile|contact|email|phone|phone number|education|questions|application)$/;
  return [section,group].every(x=>!x||x===title||neutral.test(x));
}
function classify({label,hint='',group='',kind='',section='',autocomplete=''}) {
  const t=norm(label), h=norm(hint), g=norm(group), s=norm(section);
  const result=(key,policy='fact')=>({key,policy});
  const skip=(msg='Review manually')=>({key:'',policy:'manual',reason:msg});
  const differentOwner=reason=>({...skip(reason),differentOwner:true});
  const q=t||norm(hint.split(" ")[0])||h;
  const safety=q+' '+g;
  if(/^(password|new-password|one-time-code|cc-.*|current-password|username)$/.test(autocomplete))return skip('Protected field');
  if(/\b(?:depend[ea]nts?|recommenders?|childs?|children|siblings?|spouses?)\b/.test(s+' '+g+' '+h))
    return differentOwner('This may describe another person');
  if(kind==='file'){
    // A generic “Attach” action and a machine ID are insufficient on their own.
    // Preserve the entire title to reject requests for combined documents.
    const role=(t+' '+g).normalize('NFD').replace(/\p{M}/gu,'');
    const evidence=role+' '+h.replace(/_/g,' ');
    const standalone=/\b(resume|cv|curriculum vitae|lebenslauf|curriculo)\b/.test(role);
    const mixed=/\b(cover|letter|additional|other|supporting|evidence|transcripts?|grades?|diploma|recommendation|portfolio|samples?|references?|photo|photograph|passport|certificates?|certifications?|consent|signature|statement|combined|combine|merge|merged|supplemental|extra|motivation|motivacion|lettre|carta|anschreiben|zeugnisse?|writing|presentation|degree|video|essay|artwork|visa|proposal|signed|both)\b/.test(evidence);
    // Only a box that asks for a cover letter and nothing else.
    if(!standalone&&/^(?:please )?(?:(?:attach|upload|add|submit|include) )?(?:(?:a|an|your) )?(?:cover letter|motivation letter|letter of motivation)(?: (?:optional|required|pdf|file|upload|attachment))*$/.test(role.replace(/[^a-z ]/gi,' ').replace(/\b(?:attach|upload)\b/g,' ').replace(/\s+/g,' ').trim().replace(/^(.+) \1$/,'$1')))return result('coverLetter','file');
    return standalone&&!mixed?result('resume','file'):skip('Choose the document manually');
  }
  if(/\b(password|username|captcha|one time|passcode|security code|verification code|login|sign in|search jobs|subscribe|newsletter|social security|ssn|passport|credit card|bank account|tax id|date of birth|birth date|signature|initials)\b/.test(safety+' '+h+' '+s))return skip('Protected field');
  if(/\b(offer|certify|attest|i agree|privacy|acknowledge|authorization|consent|declaration|legal statement)\b/.test(safety))return skip('Personal decision or declaration');
  if(/\b(family|relative|relatives|related to|relacionado|familiares|spouse|immediate family)\b/.test(safety) && /\b(employ\w*|work\w*|employé|current|former|company|trabaja\w*)\b/.test(safety) && !/\b(not|never|none|confirm|certify|disclose|explain|list|name of|friends|do you have no|no relatives|no family)\b/.test(safety))return result('family','suggest');
  if(/\b(consent|acknowledge\w*|agree|accept|certif\w*|permission|terms|declaration|attest|privacy|demographic|disability|disabled|protected veteran|veteran|ethnic\w*|race|racial|sex|gender|orientation|religion|pronouns|nationality|citizen\w*|criminal|convict\w*|background check|sponsor\w*|visa|eligib\w*|authori[zs]\w*|legally allowed|work permit|right to work|salary|compensation|military|political|indigenous|opt in|opt out|i understand|conflict of interest)\b/.test(safety+' '+s))return skip('Personal decision or declaration');
  // Resolve who and what a field describes before recognizing a familiar
  // noun. Browser hints like autocomplete="tel" do not establish ownership.
  const context=safety+' '+s+' '+h;
  if(/\b(professors?|landlords?|mothers?|fathers?|siblings?|sisters?|brothers?|daughters?|sons?|co ?workers?|teachers?|instructors?|tutors?|lecturers?|classmates?|deans?|principal|next of kin|doctors?|attorneys?|advis[oe]rs?|interviewers?|roommates?|other applicants?)\b/.test(context))
    return differentOwner('This may describe another person');
  if(/\b(pronounce\w*|pronunciation|phonetic\w*|maiden|birth\w*|place of origin|hometown|licen[cs]\w*|identification number|issuing authority)\b/.test(context))
    return differentOwner('A different personal detail is requested');
  if(/\b(cit(?:y|ies)|towns?|locations?|countr(?:y|ies)|states?|provinces?|regions?|address|zip|post ?code)\b/.test(q)&&
     /\b(want\w*|hope\w*|excited|wish\w*|would|future|permanent\w*|residency status|plan\w*|most interested|mentioned|listed|choices?|select all|can you|could you|where will|travel\w*|work in|work at|live after|able to|campus)\b/.test(q))
    return skip('Check the address or work site being requested');
  if(/\b(google scholar|other professional sites|research website|professional profiles)\b/.test(q))
    return skip('Choose the profile or link to share');
  if(/\b(where you will|where you would|during (?:the|your) (?:internship|employment)|while working|when you start|following graduation)\b/.test(q)&&
     /\b(locations?|city|state|country|based|reside|region|address)\b/.test(q))
    return skip('Confirm where you will work');
  const history=[s,g].some(jobHeading);
  const contact=/\b(e ?mail|phones?|telephone|mobile|contact number|cell|fax|(?:first|last|family|middle|given|preferred|full) name|surname)\b/.test(q)||
    ['tel','email'].includes(kind)||['tel','email','given-name','family-name'].includes(autocomplete);
  if(history&&/^(?:name|full name|contact name|your name)$/.test(q))return differentOwner('Check the name requested on this work record');
  if(contact&&(history||/\b(company|employer|organization|organisation|business|office|department|workplace)\b/.test(q)))
    return differentOwner('Check the employer contact on this record');
  if(/\bif (?:you )?(?:answered|selected|responded|chose|said|indicated|marked)\b|\b(?:in the previous question|answer above|response above)\b/.test(q))
    return skip('Check the earlier answer before filling');
  if(/\b(previous employer|employers)\b/.test(q))return skip('Check the requested employer');
  if(/\b(refer\w*|referr\w*|recommend\w*|recruiter|supervisor|emergency|parent|guardian|manager|colleague|friend|family(?! name)|relative|partner|other person|contact person|employee who|hiring team|mentor|counselor|recommender|company email|work email|business email|alternate|alternative|secondary|backup|additional email|email 2|other email|preferred contact method|email domain|email opt|notification|receive|sms|whatsapp)\b/.test(safety+' '+s+' '+h)) return skip('Different person or purpose');
  // Keep all owner and account checks ahead of both types of email.
  if((contact||/\b(?:calling|dialing|country) code\b/.test(q))&&(history||/\b(?:work experience|work history|employment history|account|log in|sign up|authentication|recovery|verification|otp|client|agent|coach|staff|admissions|department|office|employer|company|another person|someone else)s?\b/.test(g+' '+s+' '+h)))
    return differentOwner('Check who owns this contact field');
  if(/\be ?mail\b/.test(q)&&/\b(?:phone|mobile|telephone|cell|tel)\b/.test(q))return skip('Choose a contact method');
  const title=t.replace(/ (?:optional|required)$/,'').replace(/\be mail\b/g,'email');
  const contactScope=()=>applicantContact(t,hint,s,g);
  if(/^(?:education|academic information|student information)$/.test(s)&&/^(?:your )?personal email(?: address)?$/.test(title)&&!contactScope())
    return differentOwner('Check the personal email field in this section');
  const academicMail=/^(?:your )?email(?: address)? (?:academic|student|university|college)$/.test(title)||
    title!=='school email'&&/^(?:(?:(?:please )?(?:provide|enter|list|confirm|re enter)|what is) )?(?:your )?(?:current )?(?:school|university|college|student|academic|edu) email(?: address)?$/.test(title);
  if(academicMail){
    if(!contactScope()||/\bpersonal e ?mail\b/.test(s+' '+g+' '+h))return skip('Check which email address is requested');
    return result('schoolEmail');
  }
  if(/\b(?:school|college|university|academic|student|edu) e ?mail\b/.test(context)||
     /\be ?mail(?: address)? (?:school|college|university|academic|student|edu)\b/.test(t))
    return skip('Check which email address is requested');
  if(kind!=="select"&&!/how you heard|how did you hear/.test(q)&&/\b(why|what interests|tell us|describe|explain|motivation|cover letter|writing sample|essay|in your own words|personal statement|introduce yourself|what excites|additional information|anything else|elaborate|give an example|share an example)\b/.test(q)&&!/(what is your|tell us your) (full name|email|phone)/.test(q))return result('essay','essay');
  // A field label can mention an input concept without asking for that fact.
  if(/\b(rank|ranking|order of preference|prioriti[sz]e|how long|length of time|duration of|time at|since when|previous address|permanent address|full address|complete address)\b/.test(q))return skip('Confirm context or multiple values');
  if(/\b(tell me about|tell us about|describe|write about|share an example|project you|your proudest|give us an example|walk us through)\b/.test(q))return result('essay','essay');
  if(/\b(mobile (engineer|developer|application|app|design|development)|phone (interview|screen|support)|telephone interview)\b/.test(q))return skip('Not a contact field');
  if(/\b(phd|ph d|doctoral|doctorate|postdoctoral|thesis|advisor|dissertation)\b/.test(safety+' '+s))return skip('Program-specific academic information');
  if(/^(what|which) (course|subject) (are you|did you are you) (currently )?studying (at|in) (college|university)$/.test(q))return result('major');
  if(/^(what|which) (school|university|college) are you (currently )?attending (or )?did you graduate from$/.test(q))return result('school');
  if(/^(prénom préféré|prénom usuel|prénom d usage)$/.test(q))return result('preferredName');
  if(/^(your |personal )?portfolio (web ?site|site)( url| link)?( optional)?$/.test(q)&&['text','url'].includes(kind))return result('portfolio');
  if(/\b(availability|available dates|available to start)\b/.test(q)&&/\b(location|city|address|time zone)\b/.test(q))return skip('Multiple availability and geography questions');
  if(/\b(website|web site|portfolio|github|linked ?in)\b/.test(q)&&/\b(other (relevant )?(links?|urls?|sites?)|or other|and other)\b/.test(q))return skip('Choose which links to share');
  if(/^(?:(?:your|personal) )?home page(?: url| link)?$/.test(q)&&['text','url'].includes(kind))return result('website');
  // Decline combined questions rather than putting one partial fact in the field.
  if(/\b(gradua\w*|grad date)\b/.test(q)&&/\b(year of study|class standing|advisor|program and|department|major|citizenship|availability|grade point|gpa)\b/.test(q))return skip('Multiple academic facts');
  if([/\b(git ?hub|githuburl)\b/,/\blinked ?in\b/,/\b(portfolio|work samples)\b/,/\b(web ?site|personal site|other links|blog|project video)\b/].filter(r=>r.test(q)).length>1)return skip('Multiple link types');
  if(kind==='textarea'&&/^are you (currently )?enrolled in (a |an )?(college or university|university or college) if yes (please )?(provide|list|state|indicate|include) (the |your )?(name of (the |your )?)?(school|university|college|institution) (name )?and (your )?(major|field of study)$/.test(q))return result('enrollmentAndField');
  if(/^(are you (presently|currently) a registered student|are you a registered student)$/.test(q))return result('student');
  if(kind==='number'&&q==='work experience'&&/\byears?\b/.test(h+' '+g))return result('yearsExperience');
  if(/^(your |current |cumulative )?(cgpa|gpa|grade point average)( out of 4 0)?$/.test(q))return result('gpa');
  if(/^(your )?(final |current |overall |cumulative )?(cgpa|gpa|grade point average)\b/.test(q)&&/scale|out of|weighted/.test(q))return skip('Check the grading scale');
  if(/^(start|end) date (year|month)$/.test(q)&&s==='education')return result(q.startsWith('end')?'endDate':'startDate');
  if(kind==='combo'&&/please indicate the state in which you currently reside$/.test(q)&&!/(if |except|other than|plan to|outside)/.test(q))return result('state');
  if(/\b(if different|if you selected|if applicable|if yes|if no|only if|conditional|previous|former|prior|past|second choice|desired|willing|relocat\w*|target|office preference|where would|where do you want|prefer to work|job location|travel|preferred location|currently applying|how did|which countries|which country would|most recent application)\b/.test(q))return skip('Context needed');
  if(/^(are you (currently )?(a )?(college |university )?student|are you (currently )?enrolled (in|at) (a |an )?(college|university|college or university)|currently enrolled|current student|student status)$/.test(q))return result('student');
  if(/\b(enrolled|student)\b/.test(q)&&/\b(university|college|school)\b/.test(q)&&/\b(field of study|major)\b/.test(q)&&!/grade|graduate|location|gpa|years|abroad|full time/.test(q)&&kind==='textarea')return result('enrollmentAndField');
  if(/^(what is |what |your |current |please select )*(degree level|level of degree|level of study|level of education|degree type|degree currently pursuing|degree are you pursuing)( you are pursuing)?$/.test(q))return result('degreeLevel');
  if(/^(when (do you |will you |are you |is your )(expect to )?(graduate|graduating|graduation)|month of graduation|expected grad date|anticipated graduation)$/.test(q))return result('endDate');
  if(/^(are|do|did|can|could|would|will|have|has|is|should|may|does)\b/.test(q) && !/^(what|where)/.test(q))return skip();
  if(/\b(graduation|graduating|graduate) (year|month|date)\b|\byear (of |you )(graduation|graduated)\b/.test(q))return result('endDate');
  if(/\b(years of|how many years).*\b(experience|work)\b/.test(q)&&/\b(specific|relevant|post college|post graduate|post graduation|in the|with|managing|as a|related|using)\b/.test(q))return skip('Specialized experience needs your confirmation');
  // An organization identifies a record. A question about that entity is a different fact.
  if(['select','combo','radio','radiogroup'].includes(kind)&&
     /^where do you (?:currently )?attend (?:college|university|school)$/.test(q))return result('school');
  if(/\b(company|employer|employers|business|organi[zs]ation|institution|school|university|college)\b/.test(q)&&
    /\b(where|located|based|headquartered|offices?|contact|street|address|phone|headcount|employees|revenue|mailing|industry|description|sector|industry|headquarters|hiring|founded|fax|postal|zip|email|location|website|url|country|city|province|size|relationship|reason|leave|leaving)\b/.test(q))return skip('Organization details require a separate fact');
  if(/\b(company|school|organization|employer|university) (street |contact |mailing )?(address|phone|email|web site|website|url|city|location|postal code|zip)\b/.test(q))return skip('Institution contact details');
  if(/\b(office|your preferred|work|job|preferred work) (address|country|city|location|state)\b/.test(q))return skip('Confirm your preferred workplace');
  if(/^(prenom|prénom|nombre|voornaam|nome proprio|first legal name)$/.test(q))return result('firstName');
  if(/^(nom|achternaam|last legal name)$/.test(q))return result('lastName');
  if(/^(pays|pais|land|country of residence)$/.test(q))return result('country');
  if(/^(lieu|localisation|ubicacion|localização|localização atual|emplacement)( ville)?$/.test(q))return result(kind==='combo'?'location':'city');
  if(/^(adresse e mail|adresse email|courriel|correo electronico|correo electrónico|e mail adresse)$/.test(q))return result('email');
  if(/^(numéro de téléphone|téléphone|teléfono|telefone|telefono|rufnummer)$/.test(q))return result('phone');
  // A complete number with a country code is distinct from a standalone prefix.
  if(/^tel-(?:area-code|extension|local(?:-prefix|-suffix)?)$/.test(autocomplete))return skip('Only part of the phone number is requested');
  const number=/^(?:(?:please )?(?:enter|provide) )?(?:your )?(?:full )?(?:(?:mobile phone|mobile|cell phone|phone|telephone)(?: number)?|contact number) (with|including|without) (?:the )?(?:country (?:calling )?|calling )code$/.exec(title);
  const local=autocomplete==='tel-national'&&/^(?:your )?(?:phone|telephone|mobile|mobile phone|cell phone)(?: number)?$/.test(title);
  if(number||local){
    if(!contactScope()||!['text','tel','number',''].includes(kind))return skip('Check who owns the phone number');
    const national=local||number[1]==='without';
    if(autocomplete==='tel-country-code'||!national&&autocomplete==='tel-national')return skip('Check the phone format');
    return {...result('phone'),phoneFormat:national?'national':'international'};
  }
  if(/^(?:your )?(?:(?:phone|telephone|mobile|international) )?(?:country (?:phone |calling |dial )?code|dial(?:ing)? code|calling code|phone prefix)$/.test(title))
    return !contactScope()||autocomplete==='tel-national'?skip('Check the phone format'):result('phoneCode');
  if(/^tel-(?:national|country-code)$/.test(autocomplete))return skip('Check the phone format');
  if(/\b(?:phone|mobile|telephone|country|dial|dialing|calling)\b/.test(q)&&/\b(?:code|prefix)\b/.test(q))return skip('Check the phone format');
  if(/^(?:(?:your|personal|preferred|best) )?contact number(?: required| optional)?$/.test(q))return result('phone');
  if(/^(?:your )?preferred e ?mail address(?: required| optional)?$/.test(q))return result('email');
  if(/\b(location|country|city|state|province|address)\b/.test(q)&&/\b(prefer|preference|interested|open to|commute|office|available to|working from|payroll|job posting|applying|onsite|work site|willing|move to|prospective|preferred|look for|relocation|selection|start work|other)\b/.test(q))return skip('Job-specific location needs review');
  if(/\b(social (media )?(url|link|profile|account)s?|twitter|instagram)\b/.test(q)&&/\b(website|portfolio|github|linked ?in)\b/.test(q))return skip('Multiple link types');
  // Never reduce a multi-part geography prompt to a state, country or postcode.
  if(/\b(?:zip|zipcode|postal code|postcode|post code)\b/.test(q)&&/\b(?:city|town|state|province|region|location|country|street|address)\b/.test(q))
    return skip('Check all parts of the address');
  if(['text','textarea','select'].includes(kind)){
    const place=q.replace(/^(?:(?:please )?(?:confirm|list|enter|provide|indicate|specify)|what is|what|which) /,'')
      .replace(/^(?:your|the) /,'').replace(/ (?:required|optional)$/,'')
      .replace(/^(?:current location|where are you (?:currently )?(?:based|located)|where do you (?:currently )?(?:live|reside)) (?:including )?/,'current ')
      .replace(/\bstate (?:or )?province(?: region)?\b/,'state');
    if(/^(?:current |location )?(?:city|town) (?:and )?(?:state|province|region)(?: of residence| (?:where|that) you (?:are )?(?:currently )?(?:live|reside|located|based)(?: in)?(?: today)?| do you (?:currently )?(?:live|reside) in| are you (?:currently )?(?:located|based) in)?$/.test(place))return result('cityAndState');
    if(kind==='select'&&/\bcountry\b/.test(place)&&/\b(?:city|town)\b/.test(place))return skip('Check all parts of the address');
    if(/^(?:current )?country of residence (?:including |with )?(?:state(?: province)?(?: region)?|province|region) (?:and )?(?:city|town)$/.test(place)||
       /^current (?:city|town) (?:state|region|province) (?:and )?country(?: of residence)?$/.test(place))return result('residence');
    if(/^(?:current )?(?:city|town) (?:and )?country of residence$/.test(place)||
       /^current (?:city|town) (?:and )?country$/.test(place))return result('cityAndCountry');
  }
  if(/\bcountry\b/.test(q)&&/\b(?:state|province|region|city|town|postal|zip)\b/.test(q)&&q!=='country region')
    return skip('Check all parts of the address');
  if(/\b(?:city|town)\b/.test(q)&&/\b(?:state|province|region)\b/.test(q)){
    return skip('Check all parts of the location');
  }
  if(/\b(linked ?in|linkedinurl)\b/.test(q))return /\b(website|twitter|github|portfolio|blog)\b/.test(q)?skip('Multiple link types'):result('linkedin');
  if(/\b(git ?hub|githuburl)\b/.test(q))return result('github');
  if(/\b(portfolio|work samples)\b/.test(q)&&kind!=='textarea')return result('portfolio');
  if(/\b(website|web site|personal url|personal site|personal homepage|homepage|web page|personal link|sitio web)\b/.test(q)&&!/company|organization|school|workplace/.test(q))return result('website');
  if(!/^(?:how|when|where|which|what (?!is your))/.test(q)&&/\b(e ?mail|correo electrónico|courriel|emailaddress|emailconfirm|confirmemail|mail address|correo electronico)\b/.test(q)&&!/(contact me|communication|email type|updates|mailing|send|alerts|contact by|invitation|sign up|corporate|other than|application status)/.test(q))return result('email');
  if(!/telugu/.test(q)&&/\b(phone|tel|telephone|mobile|cellphone|cell number|teléfono|téléphone|telefon|telefono|phonenumber)\b/.test(q)&&!/type|extension|landline|home phone|office|fax/.test(q))return result('phone');
  if(/\b(preferred|chosen) (full name|first (name )?(and )?(last name|surname))\b/.test(q))return result('preferredFullName');
  if(/\b(preferred|chosen) (last name|surname|family name)\b/.test(q))return skip('Confirm preferred surname');
  if(/\b(preferred|chosen|nickname|go by)\b/.test(q)&&/name|go by/.test(q))return result('preferredName');
  if(/\b(first name|given names?|forename|firstname|fname|prénom|vorname|nombre de pila|primeiro nome)\b/.test(q)&&!/(last name|surname|family name)/.test(q))return result('firstName');
  if(/\b(last name|family name|surname|lastname|lname|apellidos?|nachname|nom de famille|sobrenome)\b/.test(q)&&!/\b(first name|given name)\b/.test(q))return result('lastName');
  if(/\bmiddle (name|initial)\b/.test(q))return result(q.includes('initial')?'middleInitial':'middleName');
  if(/\b(school|university|college|institution|alma mater|educational establishment)\b/.test(q)&&!/date|year|degree|major|graduat|city|location|high school/.test(q))return result('school');
  if(/\b(major|field of study|discipline|course of study|speciali[zs]ation|subject studied)\b/.test(q))return result('major');
  if(/\b(degree|qualification|diploma)\b/.test(q))return result('degree');
  if(/\b(gpa|grade point average)\b/.test(q))return result('gpa');
  if(/\b(years of (professional |full time |work |total )?experience|total experience|experience in years)\b/.test(q)&&!/(experience (in|with|using|as)\s+\w+|how many.*(using|working with))/.test(q))return result('yearsExperience');
  if(/\b(start|from|begin|end|to|through|graduation|graduat\w*)\b/.test(q+' '+g)&&(/\b(date|year|month|graduation|from|to|through)\b/.test(q)||/^(start|end)$/.test(q))&&(history||/education|experience|employment|school|work history|graduat/.test(s+' '+q)))return result(/end|\bto\b|through|graduat/.test(q+' '+g)?'endDate':'startDate');
  if(/\b(currently work here|current position checkbox|i still work|currently employed here|i currently work here|current job)\b/.test(q)&&kind==='checkbox')return result('current');
  if(/^(description|role description|duties|responsibilities|job description)$/.test(q)&&(history||/employment|experience|work history/.test(s)))return result('description');
  if(/\b(job title|current role|role title|position title|current title|current position|current job title|occupation)\b/.test(q)||(/^(position|title|role)$/.test(q)&&(history||/work|experience|employment/.test(s))))return result('jobTitle');
  if(/\b(company|employer|organization|organisation|business name)\b/.test(q)&&
     !/^(?:what is |please (?:list|provide|enter) |name of )?(?:the |your )?(?:current |most recent |current or most recent |last |current or last )?(?:company|employer|organization|organisation|business name)(?: (?:name|optional|required|if employed|you work for))?(?: \d+)?$/.test(q))return skip('Please check the organization question');
  if(/\b(company|employer|organization|organisation|business name)\b/.test(q)&&!/size|url|address|location|type|website|number|industry|worked|when|working|date|phone|email|join|left|\bany\b|interest/.test(q))return result('company');
  if(/\b(postal code|postalcode|zip code|zip|zipcode|postcode|post code|código postal|code postal|plz)\b/.test(q))return result('postalCode');
  if(/\b(country|país|pays|country region|land of residence)\b/.test(q)&&!/birth|origin|authorized|work in|preference|launch|citizenship|other|target/.test(q))return result('country');
  if(/\b(state|province|region|state province|provincia)\b/.test(q)&&!/(please state|state your)/.test(q))return result('state');
  if(/\b(location|city|country)\b/.test(q)&&/\b(apply|applying|which office|job site|work out of|option to work)\b/.test(q))return skip('Choose a work site');
  if(/\b(location city|city of residence|town|city|ciudad|ville|stadt)\b/.test(q)&&!/(city state|city country|city and|city province|city region)/.test(q))return result('city');
  if(/\b(location|where are you (currently )?(based|located)|where do you (currently )?live|city state|city country|city and|residence location|ubicación)\b/.test(q)&&!/office|work location|other|interested|multiple|positions|eligible|choice|work from|relocation/.test(q))return result('location');
  if(/\b(address line 2|address 2|apt|apartment|unit number|suite)\b/.test(q))return result('address2');
  if(/\b(address|street|street address|direccion|dirección|adresse)\b/.test(q)&&!/mailing list|ip address|url|email/.test(q))return result('address');
  if(/^(your |candidate |applicant |contact |legal |full |legal full |full legal )*(name|nombre completo|nom complet|vollständiger name|nome completo|first (and )?last name|first name (and )?last name|fullname)( as (it )?appears.*| first (and )?last.*| legal| required| first name last name)?$/.test(q)||/^(what is |please enter )(your )?(full |legal )?name$/.test(q))return result('fullName');
  const auto={'given-name':'firstName','family-name':'lastName','additional-name':'middleName',name:'fullName',email:'email',tel:'phone','postal-code':'postalCode','address-level2':'city','address-level1':'state','country-name':'country','address-line1':'address','address-line2':'address2','street-address':'address',organization:'company','organization-title':'jobTitle'};
  if(!t && auto[autocomplete])return result(auto[autocomplete]);
  if(!t && kind==='email')return result('email');
  if(!t && kind==='tel')return result('phone');
  return result('','unknown');
}
// Only where the whole question and both choices can be shown verbatim.
// This is permission to display two unselected buttons, never a prediction.
function reviewChoice({label='',kind,group='',section='',options=[],policy,required}){
  if(policy!=='manual'||!['radio','select','toggle'].includes(kind)||!required||
     !label||label.length>190||options.length!==2)return false;
  const q=norm(label),g=norm(group);
  if(g&&g!==q&&!/^(application questions|additional questions|eligibility|work authorization|work location|availability)$/.test(g))return false;
  if(!/^(?:are you|will you|do you|can you|would you) /.test(q))return false;
  if(/\b(acknowledge\w*|confirm|certif\w*|attest\w*|accept|agree|understand|consent|declar\w*|signature|permission|privacy|terms|transfer|share|background|disabilit\w*|medical|gender|sex|religio\w*|ethnic\w*|demographic\w*|disclos\w*|veteran|race|military|referr\w*|contact|citizen\w*|nationality|passport|age|salary|compensation|dependent|relatives?|family|spouse|not|never|unless|except|above|below|explai\w*|click|polic\w*|documents?|criminal)\b/.test(q+' '+g+' '+norm(section)))return false;
  if(!/\b(sponsorship|sponsor|authori[sz]ed to work|work authori[sz]ation|work permit|relocate|relocation|work on ?site|work in (?:our|the) office|commute)\b/.test(q))return false;
  const [a,b]=options;
  return !!a&&!!b&&a.value!==b.value&&[a,b].every(o=>o.value!==''&&!o.disabled&&/^(?:yes|no)$/i.test(clean(o.label)))&&
    norm(a.label)!==norm(b.label);
}
// Limit contact and residence answers to language describing the applicant.
// A recognized noun alone cannot establish who owns a number, email or city.
const commonWords='a an and applicant applicants are as at best by can candidate candidates complete confirm confirmation contact current currently do enter field for full home i in indicate including is list main me my of on optional or personal please preferred primary provide re required specify the to type us valid verify we what where which with you your';
const contactWords=new Set((commonWords+' address area available calling cell cellphone cellular code correspondence country daytime dial digits e email emailaddress emailconfirm confirmemail format international mail mobile national no number per phone phonenumber prefix reach tel telephone text university college school student academic edu use using correo electronico telefono courriel telefon numero adresse adresselectronique electronique mailadresse telefonnummer telefone rufnummer de').split(' '));
const residenceWords=new Set((commonWords+' address am based canadian city country countries district live living located location physical province region reside residing residence residency state that today town zip postal code canada united states usa u s ciudad pais provincia pays ville stadt land de en ou actual localidad lieu localisation ubicacion localizacao atual emplacement').split(' '));
const nameWords=new Set((commonWords+' name names legal first middle last family given surname initial initials forename firstname lastname fullname fname lname students student chosen nickname as appears it shown printed on document documents id card government identification resume cv exactly use go called s nom prenom prefere usuel d usage voornaam achternaam nombre proprio completo complet vollstandiger nome vorname de pila primeiro apellido apellidos nachname famille sobrenome').split(' '));
const titleWords=new Set((commonWords+' job title role position occupation work professional official internship latest recent most last present name employed if any hold do').split(' '));
// “In your current role” places a different question. It does not ask for the title.
const aroundTitle=/\b(?:in|by|can|with|on|to|us)\b|\bdo you (?!(?:currently |now )?hold\b)/;
// Normalizing drops the apostrophe, so read owners from the original text.
const ownWord=/^(?:students?|applicants?|candidates?|bachelors?|masters?|associates?|what|who|where|it|that|driver|school|university|college|institution|employer|company|organi[sz]ation)$/i;
const people=/\b(?:manager|supervisor|boss|spouse|husband|wife|partner|parent|guardian|relative|friend|colleague|recruiter|mentor|counselor|referrer|referee|reference|roommate)s?\b/;
function anotherOwner({label,group,section}){
  const owners=Array.from(clean(label).matchAll(/(\p{L}+)(?:['’]s|(?<=s)['’])(?![\p{L}\p{N}])/gu),m=>m[1]);
  return owners.some(w=>!ownWord.test(w))||[group,section].some(x=>/['’]/.test(x||'')&&people.test(norm(x.replace(/['’]s?(?!\p{L})/gu,' '))));
}
const personalName=new Set(['firstName','lastName','fullName','preferredFullName','preferredName','middleName','middleInitial']);
const personalContact=new Set(['email','schoolEmail','phone','phoneCode']);
const personalResidence=new Set(['city','state','location','country','cityAndState','cityAndCountry','residence']);
const addressKeys=new Set([...personalResidence,'address','address2','postalCode']);
const differentPlace=/\b(?:relocat\w*|prefer\w*|desired|foreign|overseas|international|permanent|outside|future|campus|destination|commute|workplace|if|supervisor|emergency|reference|family|(?:work|job|office|employer|school|previous|prior|former|alternate|other) (?:site|location|address|city|country|state|province|region|postal|zip))\b/;
function usState(value,part){
  const code=aliases(value,'state')[0]?.toUpperCase();
  return states.find(row=>row[0]===code)?.[part==='code'?0:1]||'';
}
// A full question can ask for the same fact as a short label. Reduce it only when
// every word fits one of these shapes, so an extra owner, place or time stops it.
const oneOf=(...x)=>'(?:'+x.join('|')+')';
const nowWord=oneOf('currently','presently','now','right now','today','at present','at the moment');
const opening='(?:please )?'+oneOf('(?:enter|provide|list|specify|indicate|select|choose|confirm|share|state) ','(?:what|who|which)(?: is|s) ','')+'(?:the )?(?:name of )?(?:your |the )?';
const latest=oneOf('(?:current|present)(?: (?:or )?(?:most recent|latest|last)| or (?:previous|prior|former))?','(?:most recent|latest)(?: or (?:current|present))?');
const firm=oneOf('employer','company','organi[sz]ation'),post=oneOf('(?:job|position|role) title','title','position','role');
const homeVerb=oneOf('live','reside','living','residing','located','based');
const inUS='in (?:the )?(?:us|u s|usa|u s a|united states(?: of america)?)';
const places=[['country','Country of residence'],['(?:city|town)(?: and)? (?:state|province)(?: or province)?','City and state'],
  ['state(?: or province)?','State of residence'],['(?:city|town)','City of residence']];
const shapes=[
  ['Current employer',opening+latest+' '+firm+'(?: name)?(?: if (?:employed|applicable|any))?'],
  ['Current employer','(?:who|(?:what|which) '+firm+') (?:do|are) you (?:'+nowWord+' )?(?:work(?:ing)? (?:for|at)|employed (?:by|at|with))(?: '+nowWord+')?'],
  ['Current employer',opening+firm+' (?:that |where |which )?you '+nowWord+' work(?: for| at)?'],
  ['Current job title',opening+latest+' '+post+'(?: if (?:employed|applicable|any))?'],
  ['Current job title',opening+'(?:job|position|role) title (?:at|with) (?:your )?'+latest+' '+firm],
  ['Current job title','(?:what|which) '+post+' do you '+nowWord+' hold'],
  ...places.flatMap(([place,label])=>[
    [label,'(?:in )?(?:what|which) '+place+' (?:do|are) you (?:'+nowWord+' )?'+homeVerb+'(?: in)?(?: '+nowWord+')?'],
    [label,opening+'(?:(?:current|present) )?'+place+' (?:in which |where |that |which )?you (?:are )?(?:'+nowWord+' )?'+homeVerb+'(?: in)?(?: '+nowWord+')?'],
    [label,opening+'(?:(?:current|present) )?'+place+' of (?:(?:current|present) )?residence'],
    [label,'where (?:do|are) you (?:'+nowWord+' )?'+homeVerb+'(?: '+nowWord+')? '+place],
  ]),
].map(([label,shape])=>[label,new RegExp('^'+shape+'$')]);
const onlyInUS=new RegExp('^if (?:(?:you(?: are|re)?|youre) )?(?:'+nowWord+' )?(?:'+homeVerb+' )?'+inUS+' ');
function shortForm(label){
  const q=norm(label).replace(/ (?:required|optional)$/,''),rest=q.replace(onlyInUS,'');
  const found=shapes.find(([,shape])=>shape.test(rest));
  // The condition is about where the applicant lives, so it cannot scope a job.
  return !found||rest!==q&&/^Current/.test(found[0])?null:{label:found[0],us:rest!==q};
}
function ownedFact(input){
  const answer=ownedLabel(input);
  if(!['manual','unknown'].includes(answer.policy))return answer;
  const short=shortForm(input.label);
  if(short){
    // Section, group, hint and nearby notes still have to pass every check.
    const again=ownedLabel({...input,label:short.label});
    if(again.policy!=='fact')return answer;
    if(short.us){
      if(again.addressCountry&&again.addressCountry!=='United States')return answer;
      again.addressCountry='United States';
    }
    return again;
  }
  // A bare “Portfolio” box takes the link. Any note beside it may ask for prose.
  if(input.kind==='textarea'&&/^(?:your )?portfolio(?: (?:url|link))?(?: (?:required|optional))?$/.test(norm(input.label))&&
     !clean(input.placeContext))return ownedLabel({...input,kind:'text',label:'Portfolio'});
  return answer;
}
function ownedLabel(input){
  const answer=classify(input);
  if(answer.policy!=='fact')return answer;
  if(anotherOwner(input))return {key:'',policy:'manual',reason:'This may describe another person',differentOwner:true};
  if(answer.key==='jobTitle'){
    const title=norm(input.label);
    if(title.split(' ').some(w=>w&&!/^\d+$/.test(w)&&!titleWords.has(w))||aroundTitle.test(title))
      return {key:'',policy:'manual',reason:'Check what this question asks about the job'};
  }
  if(addressKeys.has(answer.key)){
    const raw=[input.label,input.group,input.section,input.hint,input.placeContext].join(' '),scope=norm(raw);
    const ca=/\b(?:canada|canadian)\b/.test(scope),us=/\b(?:u s|usa|united states)\b/.test(scope)||/\bUS\b/.test(raw);
    // "U.S. State or Canadian Province" is one question with one answer.
    const either=ca&&us&&answer.key==='state'&&/\b(?:state|province)\b.{0,12}\bor\b.{0,20}\b(?:state|province|territory)\b/.test(norm(input.label));
    if(differentPlace.test(scope)||ca&&us&&!either)
      return {key:'',policy:'manual',differentOwner:true,reason:'Check which address is requested'};
    if(ca!==us)answer.addressCountry=ca?'Canada':'United States';
    if(answer.key==='state'&&['text','textarea'].includes(input.kind)){
      const place=norm(input.label).replace(/^(?:your )?(?:current )?(?:us |u s |united states )?/,'').replace(/ (?:required|optional)$/,'');
      if(/^(?:full state name|state full name|state name)$/.test(place))return {...answer,stateFormat:'name'};
      if(/^state (?:(?:or )?province )?(?:2|two) letters?$/.test(place)||
         /^(?:(?:(?:2|two) letter )?state (?:abbreviation|code)|state (?:2|two) letter (?:abbreviation|code))$/.test(place))
        return {...answer,stateFormat:'code'};
    }
  }
  const words=personalContact.has(answer.key)?contactWords:personalResidence.has(answer.key)?residenceWords:
    personalName.has(answer.key)?nameWords:null;
  if(!words)return answer;
  const owned=personalContact.has(answer.key)?clean(input.label).replace(/^student['’]s\s+/i,'student '):input.label;
  const label=norm(owned).normalize('NFD').replace(/\p{M}/gu,'');
  // These extra words apply only inside the exact templates above.
  const tokens=(answer.phoneFormat==='national'?label.replace(' without ',' with '):
    answer.key==='phoneCode'?label.replace(/\bdialing\b/,'dial'):label).split(' ');
  if(tokens.some(w=>w&&!/^[\d+#]+$/.test(w)&&!words.has(w))||
     /\b(?:do not|never|no contact|someone|if|except|only if)\b/.test(label))
    return {key:'',policy:'manual',reason:'Check who or what this question refers to',differentOwner:true};
  return answer;
}
globalThis.FWPolicy={norm,clean,matches,choose,classify:ownedFact,aliases,school,stateNames,reviewChoice,jobHeading,addressKeys,usState};
})();
