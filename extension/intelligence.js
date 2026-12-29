// Optional, local classification of simple unknown fields. No DOM writes, profile
// values, site addresses or raw prompts in the fitted classifier. Refit after edits.
(() => {
'use strict';
if (globalThis.FWIntelligence) return;

const version = 1, lifetime = 30 * 86400000;
const kinds = {url: ['github','linkedin','website','portfolio'], email: ['email','schoolEmail'], tel: ['phone']};
const families = {
  links: kinds.url, mail: kinds.email, call: kinds.tel,
  name: ['firstName','preferredName','middleName','lastName'],
  place: ['city','state','country','postalCode'], role: ['jobTitle','company']
};
const split = s => s.split(' ');
const includes = (a,x) => Array.isArray(a) && a.includes(x);
const compatible = (kind, family, key) =>
  includes(families[family],key) && (kind === 'text' || includes(kinds[kind],key));
const usable = (p,key) => Object.hasOwn(p,key) && typeof p[key] === 'string' &&
  p[key].length <= 300 && p[key].trim() !== '' && !/[\r\n]/.test(p[key]) &&
  (!kinds.url.includes(key) || /^https?:\/\/[^\s/]+/i.test(p[key]));

// Closed vocabulary. Grammar checks the subject and input family, never assigns a
// profile key. Synonyms are features alongside exact terms, not deterministic links.
const vocabulary = new Map(), terms = [];
function lexicon(alias, list, weight = 1) {
  for (const word of split(list)) {
    vocabulary.set(word,terms.length);
    terms.push({word,alias,weight});
  }
}
lexicon('link','url link page profile site',0.24);
lexicon('web','web online public personal',0.18);
lexicon('home','homepage website webpage presence');
lexicon('work','work showcase portfolio gallery samples sample examples collection artwork');
lexicon('design','design creative designs',0.68);
lexicon('developer','code git github gh developer coding repository repositories repos');
lexicon('source','hosting source open',0.48);
lexicon('network','network networking professional career linkedin li');
lexicon('social','social',0.35);
lexicon('alias','called call nickname everyday');
lexicon('name','name',0.25);
lexicon('given','given first');
lexicon('surname','surname last');
lexicon('middle','middle');
lexicon('mail','inbox mailbox email mail');
lexicon('campus','academic campus student edu college school university');
lexicon('number','cell cellphone cellular telephone tel phone mobile callback number');
lexicon('contact','contact reach',0.42);
lexicon('town','city town municipality locality township');
lexicon('nation','nation country');
lexicon('province','province state prefecture');
lexicon('residence','live reside resident residential residence',0.36);
lexicon('firm','firm org employer business company organization organisation');
lexicon('position','designation title position job role');
const filler = new Set(split('a an be by at for from in it my of on the to we you your own is are do us please enter give share provide list use what which where how should would shall could may can like prefer day best main primary current currently present daytime direct electronic required optional'));

// Each constraint accepts only one simple topic. Unknown words and combinations
// of otherwise safe topics (including punctuation-only joins) fail closed.
const grammar = [
  ['links','home','web home link', /\b(homepage|website|webpage|personal (web )?(page|site|presence)|own site)\b/],
  ['links','work','web link work design', /\b(showcase|portfolio|gallery|samples?|examples|collection|artwork)\b|\b(link|url) (to |for )?(your )?(creative )?work$/],
  ['links','developer','web link developer source', /\b(git|github|gh|developer|repositories|repos)\b|\b(code|coding) (hosting )?(page|profile)\b/],
  ['links','network','web link network social', /\b(linkedin|li|network|networking|professional)\b/, /\b(linkedin|li|link|url|page|profile)\b/],
  ['name','alias','alias name', /\b(nickname|everyday name|name do you use day to day)\b|^(what|how) (should|shall|may|can) we call you$|^(what|how) (would|do) you (like|prefer) to be called$/],
  ['name','given','given name', /\bgiven\b/],
  ['name','surname','surname name', /\bsurname\b/],
  ['name','middle','middle name', /\bmiddle name\b/],
  ['mail','mail','mail web contact', /\bemail\b|\b(primary|main|personal|electronic) (mail|inbox|mailbox)\b/],
  ['mail','campus','mail campus contact', /\b(academic|campus|student|edu|college|school|university)\b/, /\b(email|inbox|mailbox)\b/],
  ['call','phone','number contact', /\b(cell|cellphone|cellular|telephone|phone|tel|mobile|callback)\b|\bcontact number\b|\bnumber\b.*\breach\b/],
  ['place','town','town residence', /\b(city|town|municipality|locality|township)\b/],
  ['place','nation','nation residence', /\b(nation|country)\b/, /\b(live|reside|resident|residential|residence)\b/],
  ['place','province','province residence', /\b(province|prefecture|state)\b/],
  ['role','firm','firm name', /\b(firm|org|company|organization|organisation|employer|business)\b/],
  ['role','position','position network', /\b(designation|position|job title|professional title|role title)\b/]
].map(([family,subject,allowed,...tests]) => ({family,subject,allowed:new Set(split(allowed)),tests}));

function normalize(value) {
  return value.normalize('NFKC').replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase()
    .replace(/\be[- ]mail\b/g,'email').replace(/\bhome[- ]page\b/g,'homepage')
    .replace(/\bweb[- ]page\b/g,'webpage').replace(/\bno\.$/,'number')
    .replace(/[\s\-()]+/g,' ').trim().replace(/[?*:✱]+$/,'').trim();
}
function parse(label) {
  if (typeof label !== 'string' || label.length < 3 || label.length > 100 ||
      !/^[A-Za-z \t()?*✱:#.\-]+$/.test(label)) return null;
  const s = normalize(label).replace(/\bcell ?#$/,'cell');
  if (!/^[a-z ]+$/.test(s) || /^(do|are|can|is|should|may|would|could)\b/.test(s)) return null;
  const words = split(s);
  if (words.length > 14) return null;
  const ids = words.filter(w => !filler.has(w)).map(w => vocabulary.get(w));
  if (!ids.length || ids.some(i => i === undefined)) return null;
  const matches = grammar.filter(rule => ids.every(i => rule.allowed.has(terms[i].alias)) &&
    rule.tests.every(test => test.test(s)));
  if (matches.length !== 1) return null;
  return {family:matches[0].family,subject:matches[0].subject,ids};
}

const context = /^(?:|about you|links|online profiles|your links|your profile|contact|profile|my information|current role|job application|(?:your |applicant |candidate |personal |basic |contact |personal contact |application |general )(?:information|details|info))$/;
const auto = {email:'mail',tel:'call',url:'links',nickname:'name','given-name':'given',
  'additional-name':'middle','family-name':'surname','address-level2':'town',
  'address-level1':'province','country-name':'nation',organization:'firm','organization-title':'position'};
function sameContext(value, q, machine = false) {
  if (value == null || value === '') return true;
  if (typeof value !== 'string' || value.length > 180) return false;
  let s = normalize(value);
  if (machine) {
    // Only ignore known structural identifiers. Never turn an arbitrary field ID
    // or human-entered string into training features.
    s = s.replace(/[\[\]_.:]+/g,' ').replace(/\d+/g,' ')
      .replace(/\b(application|applicant|candidate|form|q|input|field|question|answer|answers|attributes|custom|data|text|value|control)\b/g,' ')
      .replace(/\s+/g,' ').trim();
  }
  if (context.test(s)) return true;
  if (q.family === 'links' && /^(?:https?:\/\/|url|link|site|profile url|enter a url)$/.test(s)) return true;
  if (q.family === 'mail' && /^(?:email|email address|inbox|mailbox)$/.test(s)) return true;
  if (q.family === 'call' && /^(?:telephone|mobile|phone|number|phone number|cell #)$/.test(s)) return true;
  return parse(s)?.subject === q.subject;
}

function features(f) {
  if (f?.policy !== 'unknown' || f.key || !Array.isArray(f.learnable) || f.before ||
      f.record != null || f.options?.length || f.learned || !f.memoryId ||
      typeof f.memoryId !== 'string' || f.memoryId.length >= 1400) return null;
  const q = parse(f.label), e = f.e;
  if (!q || !f.learnable.some(k => compatible(f.kind,q.family,k)) ||
      e?.multiple || e?.disabled || e?.readOnly || e?.value || e?.list ||
      e?.hasAttribute?.('list')) return null;
  if (f.semantic && f.semantic !== f.label.replace(/([a-z])([A-Z])/g,'$1 $2')
      .toLowerCase().replace(/[^a-z#]+/g,' ').trim()) return null;
  const attr = k => e?.getAttribute?.(k);
  if (attr('role') && attr('role') !== 'textbox') return null;
  const ac = (attr('autocomplete') || f.autocomplete || '').toLowerCase();
  if (ac && ac !== 'on' && ac !== 'off' && auto[ac] !== q.family && auto[ac] !== q.subject) return null;
  const hints = [f.hint,f.name,f.idHint,e?.name,e?.id,attr('data-automation-id')];
  if (!hints.every(h => sameContext(h,q,true))) return null;
  const contextText = [f.group,f.section,f.description,f.placeholder,f.title,
    attr('placeholder'),attr('title'),attr('aria-label'),attr('aria-description'),
    e?.form?.getAttribute?.('aria-label')];
  // An accessible alias can obscure a different visible label. Vet both, and
  // headings that the general-purpose application scanner may not recognize.
  for (const label of e?.labels || []) contextText.push(label.textContent);
  for (let box=e?.parentElement,i=0; box && i<6 && box!==e.form && box.tagName!=='BODY'; box=box.parentElement,i++) {
    const heading = box.querySelector?.(':scope > :is(legend,h2,h3,h4,h5,h6,[role=heading])');
    if (heading) contextText.push(heading.textContent);
    if (box.matches?.('fieldset,[role=group]')) contextText.push(box.getAttribute('aria-label'));
  }
  for (const relation of ['aria-labelledby','aria-describedby']) {
    const ref = attr(relation);
    if (!ref) continue;
    if (ref.length > 250) return null;
    for (const id of ref.trim().split(/\s+/)) {
      const node = e.getRootNode?.().getElementById?.(id);
      if (!node) return null;
      contextText.push(node.textContent);
    }
  }
  return contextText.every(s => sameContext(s,q)) ? q.ids : null;
}

// Validate the side-panel copy against the spelling it describes. Tokens for
// unscreened fields must never be reconstructed from the label alone.
function screened(f) {
  const q = parse(f?.label);
  if (!q || !Array.isArray(f.features) || f.features.length !== q.ids.length ||
      !q.ids.every((v,i) => v === f.features[i])) return null;
  return features(f) ? q : null;
}
function matching(entry, p, now) {
  return entry?.ml?.v === version && Array.isArray(entry.ml.until) &&
    Array.isArray(entry.confirmedOn) && entry.confirmedOn.length > 0 &&
    entry.confirmedOn.length <= 6 && entry.votes === entry.confirmedOn.length &&
    entry.ml.until.length === entry.votes && entry.expires > now &&
    usable(p,entry.link) && p[entry.link] === entry.value;
}
const validDocument = id => typeof id === 'string' && /^[a-z0-9_-]{1,100}$/i.test(id);

// Call *only* for an opt-in, confirmed profile link after successful readback.
// No second answer store. The only persistent annotation is a version, an input
// type, and per-visit expiration times parallel to FWLearn's confirmedOn list.
function teach(entry, f, p, prior, now = Date.now()) {
  const {ml:discard,...out} = entry;
  const q = screened(f);
  if (!q || f.status !== 'review' || !validDocument(f.documentId) || !includes(entry.confirmedOn,f.documentId) ||
      entry.id !== f.memoryId || entry.label !== f.label || entry.section !== (f.section || '') ||
      !includes(f.learnable,entry.link) || !compatible(f.kind,q.family,entry.link) ||
      !usable(p,entry.link) || p[entry.link] !== entry.value || !(entry.expires > now)) return out;
  const same = matching(prior,p,now) && prior.id === out.id && prior.link === out.link &&
    prior.label === out.label && prior.section === out.section && prior.ml.kind === f.kind;
  const until = entry.confirmedOn.map(id => {
    if (id === f.documentId) return Math.min(entry.expires,now + lifetime);
    const old = same && prior.ml.until[prior.confirmedOn.indexOf(id)];
    return Number.isFinite(old) && old > now ? old : 0;
  });
  return {...out,ml:{v:version,kind:f.kind,until}};
}

function forget(memory, nextProfile) {
  return memory.map(entry => {
    if (!entry.ml || (nextProfile && usable(nextProfile,entry.link) &&
        nextProfile[entry.link] === entry.value)) return entry;
    const {ml:discard,...rest} = entry;
    return rest;
  });
}

// Weighted nearest neighbors over three sparse vectors. Per-user inverse
// document frequency discounts frequent terms such as "link". Count a label
// once for that statistic, even if reviewed many times.
const weights = [0.50,0.35,0.15]; // concept, word/bigram, character trigram
const gate = {neighbors:2, minimum:0.43, mean:0.57, margin:0.15};
function encode(ids,idf) {
  const bags = [new Map(),new Map(),new Map()];
  let previous;
  for (const i of ids) {
    const {word,alias,weight} = terms[i];
    const w = weight * (idf.get(i) || 1);
    bags[0].set(alias,Math.max(weight,bags[0].get(alias) || 0));
    bags[1].set(i,w);
    if (previous != null) bags[1].set(previous + ':' + i,0.32 * Math.min(w,terms[previous].weight));
    previous = i;
    const s = '^' + word + '$';
    for (let j=0; j < s.length - 2; j++) {
      const tri = s.slice(j,j+3);
      bags[2].set(tri,Math.max(w / Math.sqrt(word.length),bags[2].get(tri) || 0));
    }
  }
  for (const bag of bags) {
    let squared = 0;
    for (const x of bag.values()) squared += x*x;
    const norm = Math.sqrt(squared);
    for (const [i,x] of bag) bag.set(i,x/norm);
  }
  return bags;
}
function similarity(a,b) {
  let score = 0;
  for (let i=0; i < weights.length; i++) {
    if (!weights[i]) continue;
    let dot = 0;
    for (const [id,x] of a[i]) dot += x * (b[i].get(id) || 0);
    score += weights[i] * dot;
  }
  return Math.min(score,1);
}

function fit(memory,p,now = Date.now()) {
  const groups = new Map(), seen = new Set(), idf = new Map();
  for (const entry of memory.slice(0,100)) {
    if (!matching(entry,p,now)) continue;
    const q = parse(entry.label);
    if (!q || !sameContext(entry.section,q) || !compatible(entry.ml.kind,q.family,entry.link)) continue;
    const docs = entry.confirmedOn.filter((id,i) => validDocument(id) &&
      Number.isFinite(entry.ml.until[i]) && entry.ml.until[i] > now &&
      entry.ml.until[i] <= Math.min(entry.expires,now+lifetime));
    if (!docs.length) continue;
    const signature = q.ids.join('.');
    if (!seen.has(signature)) {
      seen.add(signature);
      for (const i of new Set(q.ids)) idf.set(i,(idf.get(i) || 0) + 1);
    }
    // Combine identical representations across sites without pooling conflicting
    // keys. A recent correction may veto a prediction until confirmed again.
    const conflict = entry.conflicts !== 0;
    const bucket = [entry.link,q.subject,conflict,signature].join('/');
    if (!groups.has(bucket)) groups.set(bucket,{key:entry.link,ids:q.ids,docs:[],subject:q.subject,conflict});
    groups.get(bucket).docs.push(...docs);
  }
  const rows = [...groups.values()];
  for (const [i,df] of idf) idf.set(i,1 + Math.log((1+seen.size)/(1+df)));
  for (const row of rows) row.vector = encode(row.ids,idf);
  return classifier(rows,idf);
}

function classifier(rows,idf) {
  // Only opaque document IDs are needed to prevent a visit from voting twice.
  const documents = new Set(rows.flatMap(r => r.docs)).size;
  function predict(f) {
    if (!documents || f?.status !== 'review' || f.value || f.link || f.source === 'saved' ||
        !validDocument(f.documentId)) return null;
    const q = screened(f);
    if (!q) return null;
    const vector = encode(q.ids,idf);
    const votes = new Map();
    for (const row of rows) {
      if (!compatible(f.kind,q.family,row.key)) continue;
      // An inbox can be personal or academic. Qualified mail cannot borrow
      // evidence from an unqualified inbox, even with the same lexical noun.
      if (q.family === 'mail' && q.subject !== row.subject) continue;
      if (row.docs.every(id => id === f.documentId)) continue;
      const similarityScore = similarity(vector,row.vector);
      if (!votes.has(row.key)) votes.set(row.key,{best:0,support:new Map()});
      const candidate = votes.get(row.key);
      candidate.best = Math.max(candidate.best,similarityScore);
      if (row.conflict || similarityScore < gate.minimum) continue;
      for (const doc of row.docs) {
        if (doc === f.documentId) continue;
        candidate.support.set(doc,Math.max(candidate.support.get(doc) || 0,similarityScore));
      }
    }
    const accepted = [];
    for (const [key,c] of votes) {
      if (!includes(f.learnable,key) || c.support.size < gate.neighbors) continue;
      const top = [...c.support.values()].sort((a,b) => b-a).slice(0,gate.neighbors);
      const score = top.reduce((a,b) => a+b,0) / top.length;
      if (score < gate.mean) continue;
      // Even one strong contrary correction blocks a suggestion. A popular
      // mapping cannot outvote a tied or nearly tied competitor.
      if ([...votes].some(([k,v]) => k !== key && score - v.best < gate.margin)) continue;
      accepted.push({key,support:c.support.size,score:Math.round(score * 1000) / 1000});
    }
    return accepted.length === 1 ? accepted[0] : null;
  }
  return Object.freeze({predict,documents});
}

globalThis.FWIntelligence = Object.freeze({features,teach,fit,forget});
})();
