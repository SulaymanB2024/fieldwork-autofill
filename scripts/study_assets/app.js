(() => {
'use strict';
const $=id=>document.getElementById(id);
const node=(tag,klass,value)=>{
  const n=document.createElement(tag);
  if(klass)n.className=klass;
  if(value!==undefined)n.textContent=value;
  return n;
};
const text=(value,cls='subnote')=>node('p',cls,value);
const format=new Intl.NumberFormat('en-US');
const number=n=>format.format(n);
const pct=(n,d)=>d?(100*n/d).toFixed(1)+'%':'—';
const sec=v=>Number.isFinite(v)?(v/1000).toFixed(2)+' s':'—';
const signed=v=>Number.isFinite(v)?(v<0?'−':v>0?'+':'')+sec(Math.abs(v)):'—';
const difference=v=>v>0?'+'+number(v):v<0?'−'+number(-v):'0';
const plain=k=>k.replace(/([a-z])([A-Z])/g,'$1 $2').replaceAll('_',' ').toLowerCase()
                 .replace(/^./,c=>c.toUpperCase());
const label=(k,tab)=>Object.hasOwn(tab,k)?tab[k]:plain(k);
const timeClass=x=>x>0?'positive':x<0?'negative':'';
const old='0.2.4';
const workflows={
  ordinary:'Typing and occasional paste',
  ordinaryBrowserChecks:'Browser contacts, checked',
  ordinaryBrowser:'Browser contacts, unchecked',
  fast:'Fast typing and paste',
  fastChecks:'Fast typing, checked shortcuts',
  power:'Keyboard and snippets',
  powerChecks:'Keyboard, checked snippets'
};
const blockers={
  inaccessible:'No confirmed public form',unmeasured:'Could not measure',
  needsAnswersOrOtherFiles:'Needs decisions, writing or files',missedRequiredFact:'Missing profile facts',
  editsValidationOrDrift:'Edits, validation or form changes',resumeOrPostFileCheck:'Résumé or later check',
  locallyComplete:'Locally complete'
};
const topics={sponsorship:'Visa sponsorship',other:'Other questions',authorization:'Work authorization',
    work_location:'Work location',essay:'Written responses',discovery_source:'How you found the job',
    location_and_time:'Location or schedule',citizenship_export:'Citizenship or export rules',
    nonresume_document:'Another document',employer_history:'History with this employer'};
const fields={linkedin:'LinkedIn',github:'GitHub',gpa:'GPA',academicYes:'Academic status (Yes)',
  academicNo:'Academic status (No)',studyStartMonth:'Study start month',studyStartYear:'Study start year',
  countryPhone:'Phone country',expectedGraduation:'Expected graduation'};
function choose(id,values,preferred){
  const box=$(id);
  box.replaceChildren();
  for(const [value,title] of values)box.add(new Option(title,value));
  box.value=values.some(([v])=>v===preferred)?preferred:values[0][0];
  box.disabled=values.length===1;
}
function pair(key,title,n,extra){
  const box=node('div');
  const top=node(key==='outcome'?'h2':'div','hero-head',title);
  if(key==='outcome')top.id=key;
  const value=node('strong',null,n);
  if(extra.unit)value.append(node('span','unit',' / '+extra.unit));
  box.append(top,value,text(extra.note,''));
  return box;
}
function hero(a,b,candidate){
  const x=a.totals,y=b.totals;
  const delta=y.endToEnd-x.endToEnd;
  const remaining=b.accessible-y.endToEnd;
  $('results').replaceChildren(
    pair('outcome','Locally complete · '+candidate,number(y.endToEnd),
      {unit:number(b.accessible),note:pct(y.endToEnd,b.accessible)+' of accessible forms. '+number(remaining)+' still needed work or verification.'}),
    pair('known','Verified profile fields',pct(y.correct,y.known),
      {note:number(y.correct)+' of '+number(y.known)+' known blanks. Includes optional fields.'}),
    pair('resume','Assume résumé works',number(y.assumingResume),
      {unit:number(b.accessible),note:number(y.assumingResume-y.endToEnd)+' more if the file check always passed. This is a scenario.'})
  );
  $('announcer').textContent='Build '+candidate+'. '+number(y.endToEnd)+' of '+number(b.accessible)+
    ' locally complete. Change from '+old+' is '+difference(delta)+'.';
}
function legend(candidate){
  const el=node('div','legend');
  for(const [v,c] of [[old,'base'],[candidate,'next']]){
    const s=node('span');
    s.append(node('i',c),v);
    el.append(s);
  }
  return el;
}
function track(frac,cls,kind='track'){
  const bar=node('div',kind);
  bar.setAttribute('aria-hidden','true');
  const fill=node('i',cls);
  fill.style.width=(100*(frac||0))+'%';
  bar.append(fill);
  return bar;
}
function metric(title,vers,series){
  const item=node('div','metric');
  const head=node('div','bar-label',title);
  item.append(head);
  series.forEach(([n,d],i)=>{
    const row=node('div','row');
    row.append(node('small',null,vers[i]),track(d?n/d:0,i?'next':'base'),node('span',null,pct(n,d)));
    row.setAttribute('aria-label',vers[i]+', '+number(n)+' of '+number(d));
    item.append(row);
  });
  const [n,d]=series[1];
  head.append(node('small',null,number(n)+' / '+number(d)));
  return item;
}
function compare(a,b,v){
  const data=[a,b],names=[old,v],section=$('comparison');
  section.replaceChildren(legend(v));
  const bars=[
    ['All required items verified',r=>[r.totals.endToEnd,r.accessible]],
    ['With stricter identity checks',r=>[r.strict.auditedEndToEnd||0,r.accessible]],
    ['Every known field correct',r=>[r.totals.allKnown,r.accessible]],
    ['Required profile fields',r=>[r.totals.requiredCorrect,r.totals.requiredKnown]],
    ['City and location fields',r=>[r.totals.locationCorrect,r.totals.locations]],
    ['Required résumé retained',r=>[r.totals.productHeldRequired,r.totals.needsResume]]
  ];
  for(const [title,fn] of bars)section.append(metric(title,names,data.map(fn)));
  const x=b.totals;
  section.append(text('Across all '+number(b.draw)+' sampled openings, '+number(x.endToEnd)+
    ' passed locally ('+pct(x.endToEnd,b.draw)+'). The profile and résumé alone could cover at most '+
    number(x.profileOnlyCeiling)+' of the observed forms.'));
}
function line(title,value){
  const row=node('div','speed-row');
  row.append(node('span',null,title),node('strong',null,value));
  return row;
}
function note(title,detail){
  const el=node('div','delta');
  el.append(node('strong',null,title),text(detail,''));
  return el;
}
function boundaries(values){
  return values?'Approximate 95% interval for the paired change, '+signed(values[0])+' to '+signed(values[1])+'.':
    'Too few distinct employers or too little variation to show an interval.';
}
function effort(group,version,model){
  const section=$('effort'),explain=$('assumptions'),scenario=$('workflow').value;
  const parent=scenario.startsWith('power')?'power':scenario.startsWith('fast')?'fast':'ordinary';
  const comparison=group.effort[version],values=comparison?.base[scenario],op=model.operators[parent];
  section.replaceChildren();
  explain.replaceChildren(text(model.scope),text(model.strategies[parent]),
    text('This scenario allows '+op.keyMs+' ms per key, '+op.clickMs+' ms per aimed click, '+
      op.decisionMs+' ms for the first review and '+op.reviewMs+' ms to check an output.'),
    text('The profile and résumé are already saved. The software wait includes an estimated scan from the same platform, the observed fill and any modeled file action. Unstarted attempts save zero. Missing clocks on failed starts incur timeout penalties.'),
    text('The interval groups repeated openings by employer. It assumes fixed input speeds and overhead. It cannot measure how fast a particular person works.'));
  if(scenario.startsWith('ordinaryBrowser'))explain.append(text('A browser contact suggestion is available when it costs less than entering those fields. '+
    (scenario.endsWith('Checks')?'Each suggested contact field is checked.':'The browser suggestion gets no extra review charge.')));
  if(scenario==='fastChecks'||scenario==='powerChecks')explain.append(text('Check every browser suggestion and each expanded or pasted field.'));
  if(!values||!values[version].n){
    section.append(text('No comparable preview timing is available for this group.'));
    return;
  }
  const a=values[old],b=values[version],gain=values.additional;
  const range=Math.max(1000,Math.ceil(Math.max(Math.abs(a.meanMs),Math.abs(b.meanMs))/1000)*1000);
  for(const [v,r] of [[old,a],[version,b]]){
    const row=node('div','signed');
    row.append(node('span',null,v),node('strong',timeClass(r.meanMs),signed(r.meanMs)));
    const bar=node('div','signtrack'),fill=node('i',timeClass(r.meanMs));
    bar.setAttribute('aria-hidden','true');
    fill.style.width=(50*Math.abs(r.meanMs)/range)+'%';
    fill.style.left=(50+Math.min(0,r.meanMs)*50/range)+'%';
    bar.append(fill);
    section.append(row,bar);
  }
  const axis=node('div','axis');
  axis.append(node('span',null,'Time lost'),node('span',null,'0'),node('span',null,'Time saved'));
  section.append(axis,
    note(signed(gain.meanMs)+' vs '+old,
      'The model gives '+version+' a net saving on '+number(b.positive)+' of '+number(b.n)+
      ' forms, a loss on '+number(b.negative)+' and a tie on '+number(b.neutral)+'.'),
    text('Modeled average. Students were not timed. '+boundaries(gain.normal95Ms)));
  const flow=comparison.transitions,changed=flow.manualDemandChanged[parent];
  const cleanup=comparison.adjusted[scenario].additional;
  explain.append(text('The candidate completed fewer verified entries on '+number(flow.fewerCredited)+
    ' forms and more on '+number(flow.moreCredited)+'. The cost of manual entry changed on '+
    number(changed)+' forms. A change in the work can also change the estimate.'),
    text('Only '+old+' was measurable on '+number(flow.measured['10']||0)+' forms. Only '+
      version+' was measurable on '+number(flow.measured['01']||0)+'.'),
    text('After allowing for clearing text that would be left blank and counting a confirmed misplaced file only once, the average difference is '+
      signed(cleanup.meanMs)+' vs '+old+'.'));
}
function topic(title,count,total,good){
  const line=node('div','topic'+(good?' ok':''));
  line.append(node('span',null,title),track(total?count/total:0,'','mini'),node('strong',null,number(count)));
  return line;
}
function openWork(a,b,version){
  const details=node('details'),clear=b.handoff.clear.exact;
  details.id='open-work';
  const one=clear[1]||0,two=clear[2]||0;
  details.append(node('summary',null,'One item left · '+number(one)+'   /   Two left · '+number(two)));
  details.append(text('Counts cover required controls on the current screen. A file or an essay counts as one. Unmeasured visits and screens with unresolved alerts stay outside the item counts.'));
  for(const [key,title] of [['clear','Local checks'],['identityChecked','Stricter identity checks']]){
    const table=node('table'),head=node('thead'),names=node('tr'),body=node('tbody');
    table.dataset.kind=key;
    for(const name of ['Items left',old,version]){
      const col=node('th',null,name);
      col.scope='col';names.append(col);
    }
    head.append(names);
    table.append(node('caption',null,title),head,body);
    for(const [index,name] of ['None','One','Two','Three or more','Unresolved'].entries()){
      const row=node('tr'),header=node('th',null,name);
      header.scope='row';row.append(header);
      for(const study of [a,b]){
        const {exact,included}=study.handoff[key];
        const count=index<3?exact[index]||0:index===3?
          included-(exact[0]||0)-(exact[1]||0)-(exact[2]||0):study.accessible-included;
        row.append(node('td',null,number(count)));
      }
      body.append(row);
    }
    details.append(table);
  }
  return details;
}
function friction(a,b,version){
  const main=$('obstacles'),other=$('topics');
  main.replaceChildren();
  const records=Object.entries(b.firstBlocker).sort((a,b)=>b[1]-a[1]);
  for(const [k,n] of records)main.append(topic(label(k,blockers),n,b.draw,k==='locallyComplete'));
  const t=b.totals,seen=t.measured,missing=b.accessible-seen;
  main.append(text('Of '+number(b.accessible)+' eligible forms, '+number(seen)+' had usable readbacks. '+
    number(missing)+' unmeasured forms count against coverage.'));
  main.append(openWork(a,b,version));
  other.replaceChildren();
  const entries=Object.entries(b.mandatoryTopics).sort((a,b)=>b[1].forms-a[1].forms);
  const extra=node('details');
  extra.append(node('summary',null,'More topics'));
  entries.forEach(([k,r],i)=>(i<6?other:extra).append(topic(label(k,topics),r.forms,b.accessible)));
  if(extra.children.length>1)other.append(extra);
  if(!entries.length)other.append(text('No additional required topics recorded.'));
  other.append(text(number(b.flags.needsAnswersOrOtherFiles||0)+' of '+number(b.accessible)+
    ' forms required at least one additional decision, written answer or document.'));
}
function quality(a,b,v){
  const el=$('fields'),table=node('table'),head=node('thead'),headers=node('tr');
  for(const title of ['Profile field',old,v,'Blanks']){
    const h=node('th',null,title);
    h.scope='col';
    headers.append(h);
  }
  head.append(headers);table.append(head);
  const body=node('tbody'),rest=node('tbody');
  const entries=Object.entries(b.knownByKey)
    .map(([k,r])=>[k,a.knownByKey[k].n-a.knownByKey[k].correct,r.n-r.correct,r.n])
    .sort((x,y)=>y[2]-x[2]||y[1]-x[1]||x[0].localeCompare(y[0],'en'));
  entries.forEach(([k,previous,now,n],i)=>{
    const tr=node('tr');
    for(const item of [label(k,fields),previous,now,n])tr.append(node('td',null,item));
    (i<7?body:rest).append(tr);
  });
  rest.hidden=true;
  table.append(body,rest);
  el.replaceChildren(text('Unfilled, incorrect, unstable or unobserved answers. The last column is the number of eligible blanks.','description'));
  if(entries.length)el.append(table);
  if(rest.children.length){
    const toggle=node('button','more','Show all '+number(entries.length)+' fields');
    toggle.type='button';toggle.setAttribute('aria-expanded','false');
    toggle.onclick=()=>{
      rest.hidden=!rest.hidden;
      toggle.textContent=rest.hidden?'Show all '+number(entries.length)+' fields':'Show fewer fields';
      toggle.setAttribute('aria-expanded',String(!rest.hidden));
    };
    el.append(toggle);
  }
  const i=b.issues;
  el.append(text(number(i.incorrect_or_unverified||0)+' incorrect or unverified answers, '+
    number(i.unstable||0)+' unstable answers, and '+number(i.unexpected||0)+
    ' unexpected changes. These are field-level counts.'));
}
function clocks(a,b,v,ui){
  const s=$('speed');
  s.replaceChildren(text('Worker time on measurable runs. It excludes site load, preview and attachment. The builds ran at different times.','description'));
  for(const [id,g] of [[old,a],[v,b]]){
    const t=g.timings.workerMs;
    s.append(line(id+' · median / p95',sec(t.median)+' / '+sec(t.p95)));
  }
  const at=b.timings.workerAtMostMs;
  s.append(text(number(at['2000']||0)+' of '+number(b.accessible)+' eligible forms had a usable fill within two seconds. This includes partial fills.'));
  s.append(node('h3',null,'Paired preview + Fill'));
  if(!ui){s.append(text('No separate matched timing study for this selection.'));return}
  const g=ui.comparable,n=ui.matched.n;
  const detail=ui.method==='sameInputsOutputs'?'matching inputs and outputs':'matching outputs';
  s.append(text(number(g.n)+' comparable pairs with '+detail+' and no additional errors. '+
    number(n)+' of '+number(ui.scheduled)+' scheduled pairs could be timed. This sample excludes attachments.','description'));
  if(g.n){
    const t=g.machineMs;
    s.append(line(old+' median',sec(t.baselineMs.median)),line(v+' median',sec(t.candidateMs.median)));
    if(typeof t.reductionPct==='number'){
      const faster=t.reductionPct>0;
      s.append(line('Mean time change',Math.abs(t.reductionPct).toFixed(1)+'% '+(faster?'faster':t.reductionPct<0?'slower':'change')));
    }
    s.append(line('Faster / tied / slower',t.faster+' / '+t.tied+' / '+t.slower));
    if(t.ci95?.reductionPct&&g.n>=20){
      s.append(text('Paired 95% interval for mean time reduction, '+t.ci95.reductionPct.map(p=>p.toFixed(1)+'%').join(' to ')+'.'));
    }
    if(g.singletonStrata)s.append(text(number(g.singletonStrata)+' platform and build-order groups contain one pair each. Each such pair stays fixed in resampling.'));
  }
  const k=ui.tradeoffs;
  s.append(note(number(k.fasterWithLoss)+' faster pairs lost a field',
    'Across all timed pairs, '+number(k.gainedFields)+' fields were gained and '+
    number(k.lostFields)+' were lost. '+number(ui.scheduled-n)+' pairs could not be timed.'));
  if(ui.diagnostics&&ui.scheduled>n){
    s.append(node('h3',null,'Why pairs were missing'));
    const stage={identity:'On arrival',pre_scan:'Before preview',pre_fill:'Before Fill'};
    const reasons={trusted:'Unapproved host',matches_lock:'Different destination',few_pages:'Missing tab',
      extra_pages:'Extra tab',at_seal:'Earlier blocked event',after_settle:'Blocked event during settling',
      before_fill:'Blocked event after preview',same_site_url:'Changed address',suffix_changed:'Changed query or fragment',
      base_changed:'Different page',same_panel_url:'Panel moved'};
    for(const id of [old,v]){
      const count=ui.diagnostics.unmatched[id];
      const failed=ui.scheduled-n-(count.ran||0);
      s.append(line(id+' unsuccessful attempts',number(failed)));
      for(const [label,total] of Object.entries(count)){
        if(!['ran','guard_failure','changed_page'].includes(label))s.append(line(plain(label),number(total)));
      }
      for(const [label,total] of Object.entries(ui.diagnostics.preFillStops[id])){
        const [where,why]=label.replace('panel.','').split('/');
        const name=why?stage[where]+' · '+reasons[why]:'Cause unavailable';
        s.append(line(name,number(total)));
      }
    }
    s.append(text('A failed attempt on either build removes that pair from the timing comparison. A blocked event alone cannot establish a submission.'));
  }
}
function drawWorkday(data){
  const el=$('workday');
  el.replaceChildren();
  for(const survey of data){
    const box=node('div');
    box.append(node('h3',null,survey.name+' · '+survey.draw+' employers'));
    for(const [k,n] of Object.entries(survey.access).sort((a,b)=>b[1]-a[1]))box.append(topic(plain(k),n,survey.draw,false));
    if(survey.prefillBlocks){
      const stopped=survey.prefillBlocks.applicationPost;
      box.append(text('The test blocked application-related POST requests before filling on '+number(stopped.openings)+
        ' pages. On '+number(stopped.byStatus.unconfirmed||0)+' of these, no usable screen was confirmed. These counts overlap the access results.'));
    }
    if(Object.values(survey.versions).every(r=>!(r.strict||r.mapped).expected)){
      box.append(text('No qualifying first screen. Field accuracy and time are unavailable.'));
    }else for(const [v,r] of Object.entries(survey.versions)){
      const view=r.strict||r.mapped;
      box.append(line(v+(r.strict?' · strict':' · mapped')+' fields',number(view.correct)+' / '+number(view.expected)));
    }
    if(survey.unresolvedSafety)box.append(text(number(survey.unresolvedSafety)+' unresolved guard records. Inspect before interpreting these results.'));
    el.append(box);
  }
}
function save(d){
  const url=URL.createObjectURL(new Blob([JSON.stringify(d)+'\n'],{type:'application/json'}));
  const a=node('a');
  a.href=url;a.download='fieldwork-study.json';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
}
function render(doc,reset=false){
  const k=$('cohort').value,cohort=doc.cohorts.find(x=>x.key===k);
  const versions=cohort.builds.filter(v=>v!==old);
  choose('board',Object.keys(cohort.sites).map(b=>[b,b==='all'?'All platforms':b]),reset?'all':$('board').value);
  choose('version',versions.map(v=>[v,'Fieldwork '+v]),reset?versions.at(-1):
    versions.includes($('version').value)?$('version').value:versions.at(-1));
  const version=$('version').value,group=cohort.sites[$('board').value],a=group.grades[old],b=group.grades[version];
  $('scope').textContent=number(group.draw)+' sampled · '+number(group.accessible)+' accessible · '+cohort.note;
  hero(a,b,version);
  compare(a,b,version);
  effort(group,version,doc.costModel);
  friction(a,b,version);
  quality(a,b,version);
  clocks(a,b,version,group.panel[version]);
}
function start(){
  const doc=JSON.parse($('data').textContent);
  const first=doc.cohorts.some(c=>c.key==='returning')?'returning':'pooled';
  choose('cohort',doc.cohorts.map(c=>[c.key,c.name]),first);
  choose('workflow',Object.entries(workflows),'ordinaryBrowserChecks');
  const update=reset=>{
    try{render(doc,reset);$('failure').hidden=true}
    catch(e){$('failure').hidden=false;throw e}
  };
  for(const id of ['cohort','board','version','workflow'])$(id).onchange=()=>update(false);
  $('reset').onclick=()=>{
    $('cohort').value=first;
    $('workflow').value='ordinaryBrowserChecks';
    update(true);
  };
  drawWorkday(doc.workday);
  for(const [v,h] of Object.entries(doc.archives))$('proof').append(node('code',null,'Fieldwork '+v+' · SHA-256 '+h));
  $('export').onclick=()=>save(doc);
  $('export').disabled=false;
  update(true);
}
try{start()}catch(e){$('failure').hidden=false;throw e}
})();
