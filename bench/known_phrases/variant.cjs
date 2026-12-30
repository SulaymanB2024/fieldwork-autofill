'use strict';
// Small, isolated recognizer for three reported plain questions. Delegates
// policy and verification to the archived code. Never generalizes a negative.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const root=path.resolve(__dirname,'../..');
const lock=JSON.parse(fs.readFileSync(path.join(root,'results/release_qa/0.3.3/lock.json')));
function shortFact(prompt,e,prior,heads){
  if(!['text','select'].includes(prompt.kind)||prior.policy!=='manual')return prior;
  const title=norm(prompt.label);
  const employer=/^who is your current or most recent employer$/.test(title);
  const us=/^if you are in the (?:us|u s|usa|u s a|united states) (?:what|which) city and state do you (?:currently )?live in$/.test(title);
  const home=/^(?:please )?(?:choose|select) the country (?:where|in which) you (?:currently )?(?:live|reside)$/.test(title);
  if(!(employer||us||home)||!home&&prompt.kind!=='text'||e.multiple)return prior;

  const neutral=/^(?:general|personal|contact|applicant|candidate|application|additional)(?: information| details| questions| profile)?$/;
  const owners=[prompt.group,prompt.section];
  section(e,[],heads,owners);
  if(owners.some(x=>norm(x)&&norm(x)!==title&&!neutral.test(norm(x))))return prior;
  const sources=[...Array.from(e.labels||[]).map(labelText),attr(e,'aria-label'),refs(e)];
  if(sources.some(s=>norm(s)&&norm(s)!==title))return prior;
  const allow=home?['country-name']:employer?['organization']:[];
  if(prompt.autocomplete&&!['on','off',...allow].includes(prompt.autocomplete))return prior;

  const words=employer?/^(?:current|most|recent|employer|company|name|organization)$/:
    home?/^(?:country|current|of|residence|home|name)$/:/^(?:city|state|location|and|current|residence|us)$/;
  if(norm(prompt.hint).split(' ').some(w=>w&&!/^(?:[a-f0-9]{6,}|\d+|field|text|input|question|application|answer|custom|q|candidate|applicant|user|your|id|value|response)$/.test(w)&&!words.test(w)))return prior;
  const description=norm(prompt.placeContext);
  const examples=home?/^(?:select|choose|select one|country|select country|choose country|country of residence)$/:
    employer?/^(?:company|company name|employer|employer name)$/:/^(?:city state|city and state)$/;
  if(description&&description!==title&&!neutral.test(description)&&!examples.test(description))return prior;
  const label=employer?'What is your current or most recent employer':
    us?'Which city and state do you live in':'Country where you currently live';
  // This transformation removes only an explicit introducer. The alias
  // must still pass the existing owner and protected-control policy.
  const base=classify({label,kind:prompt.kind,hint:prompt.hint,autocomplete:prompt.autocomplete,
    group:norm(prompt.group)===title?'':prompt.group,section:norm(prompt.section)===title?'':prompt.section});
  if(base.policy!=='fact'||base.key!==(us?'cityAndState':home?'country':'company'))return prior;
  if(us)base.addressCountry='United States';
  return {...base,shortFact:employer?'latest':us?'usHome':'home'};
}

function latestCompany(p){
  if(p.company!=null&&typeof p.company!=='string')return '';
  const explicit=clean(p.company);
  if(p.experience!=null&&!Array.isArray(p.experience))return '';
  const records=p.experience||[];
  if(!records.length)return explicit;
  const role=timeline(records)[0];
  if(!role||typeof records[role.index].company!=='string')return '';
  const latest=clean(records[role.index].company);
  if(explicit&&(!role.current||norm(latest)!==norm(explicit)))return '';
  return latest;
}

function variant(base,dest){
  assert.notEqual(path.resolve(dest),path.join(root,'extension'));
  assert.notEqual(path.resolve(base),path.resolve(dest));
  let s=fs.readFileSync(path.join(base,'engine.js'),'utf8');
  assert.equal(createHash('sha256').update(s).digest('hex'),lock.sources['engine.js']);
  function edit(a,b){
    assert.equal(s.split(a).length,2,a);
    s=s.replace(a,()=>b);
  }
  const begin='function describe(e,peers,checking=false,inventory){';
  edit(begin,shortFact.toString()+'\n'+latestCompany.toString()+'\n'+begin);
  edit('function section(e,placeHeadings=[],heads){','function section(e,placeHeadings=[],heads,owners){');
  edit('    if(t&&FWAcademic.otherScope?.(title))return t;',
       '    if(t)owners?.push(t);\n    if(t&&FWAcademic.otherScope?.(title))return t;');
  edit('  const base=classify(prompt);','  const base=shortFact(prompt,e,classify(prompt),inventory?.heads);');
  edit('  const student=FWStudent.answer(f,p);',
`  if(f.shortFact){
    if(f.record||rowType(f))return '';
    if(f.shortFact==='latest')return latestCompany(p);
    if(f.shortFact==='usHome'&&!FWPolicy.usState(p.state,'name'))return '';
  }
  const student=FWStudent.answer(f,p);`);
  edit('f.phoneFormat,f.stateFormat,f.addressCountry,f.semantic',
    'f.phoneFormat,f.stateFormat,f.addressCountry,f.shortFact,f.semantic');
  edit('return live.phoneFormat===f.phoneFormat','return live.shortFact===f.shortFact&&live.phoneFormat===f.phoneFormat');
  fs.writeFileSync(path.join(dest,'engine.js'),s,{flag:'wx'});
}
module.exports=variant;
if(require.main===module)variant(process.argv[2],process.argv[3]);
