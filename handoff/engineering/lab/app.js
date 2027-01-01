'use strict';
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tabs={architecture:'Architecture',repositories:'Repositories',benchmarks:'Benchmarks',limits:'Browser limits'};
const pages=Object.keys(tabs);
const repoLink=(url,label)=>`<a class="source" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${icon('git',16)}${esc(label)}</a>`;
const key=x=>x.toLowerCase().replace(/[^a-z0-9]+/g,'-');
let A,G,E,at=0,page='architecture',ticker=null,filter='all',query='',sort='new',family='all',sliceCase='D21';
const issueDate=s=>new Date(s+'T12:00:00Z').toLocaleDateString('en-US',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const doBtn=(name,text,cl='subtle',extra='')=>`<button class="${cl}" data-do="${name}" ${extra}>${text}</button>`;
const ctl=(name,ic,label)=>doBtn(name,icon(ic,19),'sq',`aria-label="${label}" title="${label}"`);
const stageBy=id=>A.stages.find(s=>s.id===id);
const title=(t,d,tools='')=>`<div class="hero"><div><h1>${t}</h1><p>${d}</p></div>${tools}</div>`;
const stageTag=s=>`<span class="tag">${icon(stageBy(s).icon,15)}${stageBy(s).label}</span>`;
const sheet=$('#detail');
function modal(name,html,brow='Research notes'){
  stop();
  $('#inside').innerHTML=`<div class="modalhead"><span class="micro">${brow}</span>${ctl('close','close','Close')}</div><div class="modalbody"><h2>${name}</h2>${html}</div>`;
  if(!sheet.open)sheet.showModal();sheet.scrollTop=0;
  sheet.querySelector('button').focus({preventScroll:true});
}
sheet.addEventListener('click',e=>{if(e.target===sheet)sheet.close()});
document.querySelector('nav').innerHTML=pages.map(k=>`<a href="#${k}" data-tab="${k}">${tabs[k]}</a>`).join('');
$('#export').innerHTML=icon('download',17)+'<span>Export data</span>';$('#export').setAttribute('aria-label','Export data');
$('#export').onclick=()=>{if(!G)return;modal('Export research',`<p>Download structured JSON for offline analysis. Code citations use pinned GitHub commits.</p>${[['all','Full research dataset','Architecture, repositories, extensions and tests'],['github','GitHub research',G.queryCount+' queries and '+G.findingsCount+' line-level findings'],['architecture','Engineering blueprint','Components, stage contracts and design rules'],['evidence','Extension evidence','Package observations, diagnostic cases and benchmarks']].map(([id,t,d])=>doBtn('export:'+id,`<span><b>${t}</b><small>${d}</small></span>${icon('download',20)}`,'exportRow')).join('')}`,'Export data')};
function save(kind){
 let a={architecture:A,decisions:E.decisions}, sets={github:G,architecture:a,evidence:E,all:{...a,github:G,evidence:E}};
 const obj=URL.createObjectURL(new Blob([JSON.stringify(sets[kind],null,2)],{type:'application/json'}));let el=document.createElement('a');el.href=obj;el.download='autofill-lab-'+kind+'.json';document.body.append(el);el.click();el.remove();setTimeout(()=>URL.revokeObjectURL(obj),3000);
}
function architecture(){
 let tools=`<div class="stats">${[['repos',G.projects.length,'Repositories'],['products',E.products.length,'Extensions'],['checks',E.results.length,'Offline checks']].map(([k,v,l])=>doBtn(k,`<b>${v}</b><span>${l}</span>`,'stat')).join('')}</div>`;
 return title('Autofill architecture','Resolve facts locally, verify each write and flag uncertain answers for review.',tools)+
 `<section class="workspace"><div class="visual">
 <div class="topline"><span class="micro">${icon('layers',17)} Pipeline map</span><button class="smallAction" data-do="play" id="play">${icon('play',15)} Play flow</button></div>
 <div id="map" role="group" aria-label="Choose a stage of the autofill pipeline">${drawMap()}${A.stages.map((s,i)=>`<button class="pin p${i} ${i%2?'right':''}" style="top:${(117+58*i)*100/530}%" data-stage="${i}" aria-label="${i+1}. ${s.name}">${icon(s.icon,18)} <span>${s.label}</span></button>`).join('')}</div>
 <div class="mapfoot">Select a layer to explore</div></div>
 <aside class="inspector" aria-label="Selected stage"><div class="stagebar"><span id="counter" class="micro"></span><div class="seg">${ctl('prev','prev','Previous stage')}${ctl('next','next','Next stage')}</div></div>
 <div id="inspected" aria-live="polite"></div></aside></section>
 <div id="examples"></div>
 <section class="block"><div class="sectiontitle"><h2>Combining Jobright and Simplify</h2></div>
 <p class="lede">Use Jobright’s parallel lookups to reduce waiting and Simplify’s checks to protect the applicant’s work. These four proposed rules pair those techniques with public implementations.</p>
 ${A.synthesis.map((r,i)=>fold(esc(r.title),`<p>${esc(r.mechanism)}</p><p><b>How to test it</b> · ${esc(r.test)}</p><div class="tags">${doBtn('notes:'+i,'Extension evidence','outline')}${r.repos.map(repo=>`<button class="outline" data-repo="${esc(repo)}">${icon('git',16)}${esc(repo.split('/')[1])}</button>`).join('')}</div>`,'',i===0)).join('')}</section>
 <section class="block"><div class="sectiontitle"><h2>Where the code runs</h2><span class="muted">Proposed deployment</span></div>
 <p class="lede">${A.objective}</p>${A.components.map(([t,k,d],i)=>fold(t,d,k,i===0)).join('')}</section>
 <section class="block"><div class="sectiontitle"><h2>Architecture tradeoffs</h2></div><div class="three">${A.alternatives.map(([t,h,d],i)=>`<article class="tile ${i===2?'chosen':''}"><h3>${t}</h3><strong>${h}</strong><p>${d}</p></article>`).join('')}</div></section>`;
}
function fold(t,d,k='',open=false){
 return `<details ${open?'open':''}><summary><b>${esc(t)}</b>${k?`<span class="meta">${esc(k)}</span>`:''}${icon('down')}</summary><div class="bodycopy">${d}</div></details>`;
}
function updateStage(i){
 at=(i+6)%6;let s=A.stages[at];
 $$('.slab,.pin,.lead').forEach(el=>{const on=el.classList.contains('lead'+at)||Number(el.dataset.stage)===at;el.classList.toggle('active',on);if(el.matches('button'))el.setAttribute('aria-pressed',on)});
 $('#counter').innerHTML=`<span class="spark">${icon(s.icon,22)}</span> Stage 0${at+1} <span class="muted">/ 06</span>`;
 $('#inspected').innerHTML=`<h2>${s.name}</h2><p>${s.intro}</p>
 <div class="micro">Key mechanics</div><ul class="bullets">${s.actions.map(x=>'<li>'+x+'</li>').join('')}</ul>
 <div class="output"><div><span class="muted">Output</span><code>${s.type}</code></div>${doBtn('contract','View details','detailsLink')}</div>`;
 const picks=s.featured.map(n=>G.projects.find(p=>p.repo.split('/')[0]===n));
 const count=G.projects.filter(r=>r.lessons.some(l=>l.stage===s.id)).length;
 $('#examples').innerHTML=`<section class="block evidence"><div class="sectiontitle"><h2>Implementation evidence</h2>${doBtn('stageRepos','View all '+count+' repos','textlink')}</div><div class="three">${picks.map(p=>`<button class="tile repository" data-repo="${p.repo}"><span class="repotitle">${icon('git',20)}<span>${esc(p.repo.split('/')[1])}</span></span><p>${esc(p.lessons.find(l=>l.stage===s.id).observation)}</p><small>${esc(p.repo.split('/')[0])} · ${issueDate(p.date)}</small></button>`).join('')}</div>
 <div class="notice">${icon('info',21)}<div><b>Failure to watch</b><p>${s.risk}</p></div></div></section>`;
}
function openStage(){
 const s=A.stages[at];
 modal(s.name,`<p>${s.example}</p><h3>${s.output}</h3><div class="tags">${s.contract.map(x=>'<code>'+x+'</code>').join('')}</div>
 <h3>Engineering decisions</h3>${s.rules.map(id=>{const r=E.decisions.find(x=>x.id===id);return fold(r.proposal,`<p>${esc(r.procedure)}</p><p>${esc(r.on_uncertainty)}</p><div class="tags">${r.tests.map(t=>doBtn('test:'+t,t,'tiny')).join('')}</div>`) }).join('')}
 <h3>Extension observations</h3>${s.sources.map(id=>observation(E.observations.find(x=>x.id===id))).join('')}
 <h3>Source code</h3>${doBtn('stageRepos',icon('git')+' Explore repositories','outline')}`,s.owner);
}
function observation(f){return `<div class="observation"><b>${esc(f.product)} <span class="meta">${esc(f.version)} · ${f.id}</span></b><p>${esc(f.observed)}</p><small>${esc(f.file)} · bytes ${f.byte_start}–${f.byte_end}</small></div>`}
function inspectTest(id){
 let t=E.tests.find(x=>x.id===id),d=E.diagnostics.find(x=>x.id===id),inp=E.inputs.find(x=>x.id===id);
 if(inp){sheet.close();sliceCase=id;location.hash='benchmarks';if(page==='benchmarks'){$('#case').value=id;demo();$('#caseView').scrollIntoView({block:'center'})}return}
 if(d){const out=E.results.find(x=>x.case===id);modal(id+' · '+esc(d.slice),`<p>${esc(d.stress)}</p><h3>Input</h3><pre>${esc(JSON.stringify(d.input,null,2))}</pre><h3>Observed output</h3><pre>${esc(JSON.stringify(out.output,null,2))}</pre>`,'Offline diagnostic');return}
 if(t)modal(id+' · '+(t.site||'Regression test'),`<p>${esc(t.test)}</p><h3>Expected result</h3><p>${esc(t.expect)}</p>${t.evidence.map(k=>observation(E.observations.find(f=>f.id===k))).join('')}`,'Proposed test · unrun');
}
function stop(){clearInterval(ticker);ticker=null;const b=$('#play');if(b)b.innerHTML=icon('play',15)+' Play flow'}
function selectStage(i,manual=true){
 if(manual)stop();updateStage(i);
 history.replaceState({},'','#architecture/'+A.stages[at].id)
}
function play(){
 if(ticker)return stop();
 if(at===5)selectStage(0,false);
 $('#play').innerHTML=icon('pause',15)+' Pause';
 ticker=setInterval(()=>{selectStage(at+1,false);if(at===5)stop()},4200);
}
function repositories(){
 return title('GitHub repositories','Inspect '+G.findingsCount+' source findings from '+G.projects.length+' selected projects.',doBtn('queries',icon('search')+' Search log','outline'))+
 `<div class="filters"><label class="search">${icon('search',20)}<input aria-label="Search repositories and code findings" id="q" placeholder="Search repositories, ATS or mechanics" value="${esc(query)}"></label>
 ${dropdown('stageFilter','Filter by stage',[['all','All stages'],...A.stages.map(s=>[s.id,s.label])],filter)}
 ${dropdown('sort','Sort repositories',[['new','Most recent'],['stars','Most stars'],['alpha','Name A–Z']],sort)}</div>
 <div class="sectiontitle"><h2 id="resultCount"></h2>${doBtn('method','How we selected projects','textlink')}</div><div class="list" id="repoList"></div>
 <div class="sectiontitle gap"><h2>Packaged extensions</h2>${doBtn('products','Compare all 13','textlink')}</div><div class="tags">${E.flows.map(f=>doBtn('product:'+f.product,esc(f.product),'outline')).join('')}</div>`;
}
function dropdown(id,label,opts,value){return `<div class="select"><select aria-label="${label}" id="${id}">${opts.map(([k,v])=>`<option value="${k}" ${value===k?'selected':''}>${esc(v)}</option>`).join('')}</select>${icon('down',15)}</div>`}
function repoResults(){
 let list=G.projects.filter(p=>{let lessons=p.lessons.filter(l=>filter==='all'||l.stage===filter);return lessons.length&&query.trim().toLowerCase().split(/\s+/).every(v=>[p.repo,p.language,p.focus,p.limit,p.summary,p.license,...lessons.map(l=>l.observation+' '+l.lesson+' '+l.file)].join(' ').toLowerCase().includes(v))});
 if(sort==='alpha')list.sort((a,b)=>a.repo.localeCompare(b.repo));if(sort==='stars')list.sort((a,b)=>(b.stars??-1)-(a.stars??-1));
 $('#resultCount').textContent=list.length+' '+(list.length===1?'project':'projects');
 $('#repoList').innerHTML=list.map(p=>`<button class="rrow" data-repo="${p.repo}"><div class="rname">${icon('git',22)}<div><b>${esc(p.repo)}</b><small>${esc(p.language)} · ${esc(p.license&&p.license!=='NOASSERTION'?p.license:'License unconfirmed')}</small></div></div><div class="rdesc"><strong>${esc(p.focus)}</strong><span>${[...new Set(p.lessons.map(l=>stageBy(l.stage).label))].join(' · ')}</span></div><div class="rdate">${issueDate(p.date)}<small>${p.lessons.length} citations ${p.stars!=null?' · '+p.stars+' ★':''}</small></div>${icon('next')}</button>`).join('')||`<section class="tile"><h3>No matching projects</h3>${doBtn('clear','Reset filters','textlink')}</section>`;
}
function showRepo(p){
 const lessons=p.lessons.slice(),stage=page==='architecture'?A.stages[at].id:filter;
 lessons.sort((a,b)=>Number(b.stage===stage)-Number(a.stage===stage));
 modal(esc(p.repo),`<div class="tags"><span>${issueDate(p.date)} · ${p.dateKind==='pushed'?'Push date':'Commit date'}</span>${repoLink('https://github.com/'+p.repo+'/tree/'+p.sha,p.sha.slice(0,8))}</div><p>${esc(p.summary)}</p>
 <div class="notice">${icon('info')}<div><b>Limitation</b><p>${esc(p.limit)}</p></div></div>
 ${lessons.map(l=>`<article class="finding">${stageTag(l.stage)}<p>${esc(l.observation)}</p><p class="muted"><b>Design implication</b> · ${esc(l.lesson)}</p>${repoLink(l.url,l.file+'  L'+l.start+'–'+l.end)}</article>`).join('')}`,'GitHub · Source review');
}
function product(name){
 const f=E.flows.find(x=>x.product===name),p=E.products.find(x=>x.product===name);
 modal(name+' '+esc(p.version),`<p>${esc(f.transfer)}</p><p class="muted">${esc(f.caveat)}</p>${[['Discovery','discovery'],['Resolution','answer_source'],['Execution','execution'],['After writing','after_write']].map(([a,b])=>'<h3>'+a+'</h3><p>'+esc(f[b])+'</p>').join('')}<a class="source" target="_blank" rel="noopener" href="${esc(p.store)}">Chrome Web Store listing</a>
 <h3>Static findings</h3>${A.stages.map(s=>{let rows=E.observations.filter(x=>x.product===name&&({discovery:'detect',binding:'detect',resolution:'resolve',policy:'resolve',transport:'resolve',files:'write',groups:'write',writing:'write',verification:'verify',scheduling:'recover',correction:'recover',measurement:'measure'})[x.stage]===s.id);return rows.length?fold(s.label,rows.map(observation).join(''),String(rows.length)):''}).join('')}`,'Packaged extension');
}
const names={JR_default:'Jobright · Default',JR_070:'Jobright · 0.70',JR_050:'Jobright · 0.50',SI_page:'Simplify',JW_local:'JobWizard',CH_rank:'Chegg',EN_popup:'Enhancv',FA_native:'FastApply',SP_options:'SpeedyApply',HU_option:'Huntr'};
function benchmarks(){
 return title('Autofill benchmarks','Compare option matchers on the same 32 synthetic questions in both list orders.',doBtn('method',icon('info')+' Method','outline'))+
 `<div class="notice big">${icon('info',21)}<div><b>Isolated helper tests</b><p>Eight products, ten settings and 640 ordered decisions. Another 21 checks cover profile and progress logic. These results cannot establish an end-to-end completion rate.</p></div></div>
 <section class="block"><div class="sectiontitle"><h2>Decision quality</h2>${dropdown('family','Question family',[['all','All 32 cases'],['literal','Literal matches'],['equivalent','Equivalent labels'],['ambiguous','Ambiguous choices'],['absent','Missing options']],family)}</div>
 <p class="lede">A case passes when both orders produce the expected choice or both correctly abstain. Select a row to inspect that matcher.</p><div id="bars" class="list"></div>
 <p class="caption">False picks count individual ordered trials with a wrong option or an unjustified guess. Order flips count distinct cases. Jobright’s 0.70 and 0.50 settings are sensitivity tests.</p></section>
 <section class="block"><div class="sectiontitle"><h2>${A.experiment.title}</h2></div>
 <div class="tile"><span class="micro">Design experiment · simulated</span>
 <p>On “York” and “Other”, the Simplify helper picked whichever identical label came first. The default Jobright helper abstained on both. Simplify also recognized five alternative labels that Jobright missed.</p>
 <p>Keeping Simplify’s recorded outputs and declining both duplicate pairs raises its two-order score from <b>${A.experiment.before.correct_decision_both_orders}/32 to ${A.experiment.after.correct_decision_both_orders}/32</b> in this simulation. The three missed matches involve accents, a country alias and punctuation.</p>
 <p>${esc(A.experiment.scope)}</p>
 <div class="tags">${[...A.experiment.changed,...A.experiment.missed].map(id=>doBtn('test:'+id,id+' · '+esc(E.inputs.find(q=>q.id===id).query),'outline')).join('')}</div></div></section>
 <section class="block"><div class="sectiontitle"><h2>Replay a case</h2>${dropdown('case','Select case',E.inputs.map(i=>[i.id,i.id+' · '+i.query]),sliceCase)}</div><div id="caseView"></div></section>
 <section class="block"><div class="sectiontitle"><h2>Profile and progress checks</h2></div><p class="lede">Inspect each input and the observed output of its isolated helper.</p><div class="tags">${E.diagnostics.map(d=>doBtn('test:'+d.id,d.id+' · '+esc(d.slice.replace('_',' ')),'outline')).join('')}</div></section>
 <section class="block"><div class="sectiontitle"><h2>Live site readiness</h2>${doBtn('metrics','Scoring protocol','textlink')}</div>
 <p class="lede">Both signed-out extensions were checked on 24 live postings. Jobright showed a setup gate, and Simplify had no authenticated test profile. None of the 120 paired trials started. No application was submitted.</p>
 <div class="list">${Object.entries(E.live.summary.by_site).map(([site,v])=>fold(site,`<p>${esc(v.employers.join(', '))}. ${site==='Workday'?'All six required candidate sign-in.':'All six showed matching accessible control inventories in both browser profiles.'}</p>${E.live.page_comparison.filter(p=>p.site===site).map(p=>`<p class="muted">${p.page_id} · ${esc(p.title)} · ${p.visible_widget_count? p.visible_widget_count+' controls':'Sign-in'}</p>`).join('')}`,v.paired_form_observed+'/6 forms visible')).join('')}</div></section>`;
}
function bars(){
 let rows=E.benchmark.results.map(r=>[r,family==='all'?r.overall:r.by_family[family]]).sort((a,b)=>b[1].correct_decision_both_orders-a[1].correct_decision_both_orders);
 $('#bars').innerHTML='<div class="brow meta"><span>Matcher</span><span>Both orders correct</span><span>False picks</span><span>Order flips</span></div>'+rows.map(([r,m])=>`<button class="brow" data-do="bench:${r.slice}"><b>${names[r.slice]}</b><div class="meter"><i><u style="width:${m.correct_decision_both_orders*200/m.ordered_trials}%"></u></i>${m.correct_decision_both_orders}/${m.ordered_trials/2}</div><span>${m.wrong_available+m.proposed_when_should_abstain}</span><span>${m.changed_on_reversal.length}</span></button>`).join('')
}
function demo(){
 let q=E.inputs.find(x=>x.id===sliceCase);
 const fmt=x=>x===null?'Abstain':x==='label_only'?'Label only':x.toUpperCase();
 $('#caseView').innerHTML=`<div class="tile case"><div class="micro">${q.family}</div><h3>Requested value “${esc(q.query)}”</h3><div class="tags"><code>A · ${esc(q.options.a)}</code><code>B · ${esc(q.options.b)}</code></div><p>Expected <strong>${fmt(q.expected)}</strong>. ${esc(q.oracle_basis)}</p></div>
 <div class="list"><div class="replay meta"><span>Matcher</span><span>A then B</span><span>B then A</span></div>${E.benchmark.results.map(r=>`<div class="replay"><span>${names[r.slice]}</span>${['ab','ba'].map(o=>{let v=E.results.find(t=>t.case===q.id&&t.order===o&&t.slice===r.slice);return `<span class="${v.selected===q.expected?'good':'off'}">${fmt(v.selected)} ${v.selected===q.expected?'✓':'×'}</span>`}).join('')}</div>`).join('')}</div><p class="caption">A and B always refer to the same records, even when their positions swap. “Label only” means the matcher returned text shared by two records.</p>`;
}
function limits(){
 return title('Browser limits','What a Chrome Manifest V3 extension can do, where it needs permission and when to stop.')+
 `<div class="tags gap2" id="limitTabs">${[['all','All capabilities'],['access','Available'],['conditional','Conditional'],['boundary','Hard boundaries']].map(([k,v])=>doBtn('limit:'+k,v,'outline',`aria-pressed="${k==='all'}"`)).join('')}</div>
 <div class="limitList">${A.limits.map(([cat,t,id,b,c])=>`<article data-cat="${cat}" class="limit"><div><span class="micro level ${cat}">${{access:'Available',conditional:'Conditional',boundary:'Boundary'}[cat]}</span><h3>${t}</h3></div><div><p>${b}</p><p>${c}</p>${id?`<a href="${G.links[id]}" target="_blank" rel="noopener" class="source">${icon('book',16)} Chrome documentation</a>`:doBtn('metrics','Measurement guidance','textlink')}</div></article>`).join('')}</div>
 <section class="block"><h2>Where local matching saves work</h2><p class="lede">Illustrative request budget for one form. Adjust the assumptions to see how much reaches an optional model.</p>
 <div class="budget tile"><div>${[['fields','Questions',1,150,50],['rate','Resolved locally (%)',0,100,80],['batch','Questions per batch',1,40,10]].map(([id,l,min,max,v])=>`<label>${l} <output for="${id}" id="o${id}"></output><input type="range" id="${id}" min="${min}" max="${max}" value="${v}"></label>`).join('')}</div><div id="cost" aria-live="polite"></div></div>
 <p class="caption">Model only. Each request has 300 fixed input tokens and 60 per unresolved question. Counts round up to whole questions and batches. This excludes output, retries, model pricing and early exits. No vendor usage or billing was measured.</p></section>`;
}
function budget(){
 let vals=['fields','rate','batch'].map(x=>{let v=+$('#'+x).value;$('#o'+x).value=v;return v});
 const [n,f,b]=vals,left=Math.ceil(n*(100-f)/100),calls=Math.ceil(left/b),tokens=300*calls+60*left,full=300*Math.ceil(n/b)+60*n;
 $('#cost').innerHTML=`<span class="micro">Estimated input</span><h2>${tokens.toLocaleString('en-US')} tokens</h2><p>${left} unresolved · ${calls} requests</p><p>${Math.round((1-tokens/full)*100)}% fewer input tokens than sending all ${n} questions in the same batch size.</p>`;
}
function method(){
 modal('Research method',`<p>${esc(G.selection)}</p><h3>${G.queryCount} searches · ${G.uniqueSearchHits} distinct hits</h3><p>We reviewed ${G.projects.length} projects in depth, including adjacent form tools, and checked ${G.findingsCount} citations in 47 distinct source files. The commits span April through December 2026. All 47 file hashes matched the pinned sources. Search hits include adjacent tools and irrelevant results.</p>
 ${doBtn('queries','View search log','outline')}<h3>13 packaged extensions</h3><p>356 observations link specific client branches to file offsets. REA parsed 268 focused function extracts. Semantic coverage was unknown, so no claim here assumes full runtime or server visibility.</p>${doBtn('products','Browse extension evidence','outline')}
 <h3>661 offline evaluations</h3><p>Selected client helpers ran against 32 synthetic choice cases, two orders and ten settings, plus 21 diagnostics. The same input appears in both orders. Cases deliberately emphasize ambiguity. Source tests in the GitHub projects were read separately.</p><h3>24 public postings</h3><p>Two signed-out profiles checked the same forms. The 48 initial page checks and one recheck establish accessibility only. Timing for a real fill and paired completion rates remain unknown.</p>`, 'Evidence boundaries');
}
function action(k){
 let [op,v]=k.split(':');
 switch(op){
 case 'close':sheet.close();break;
 case 'play':play();break;
 case 'prev':selectStage(at-1);break;
 case 'next':selectStage(at+1);break;
 case 'contract':openStage();break;
 case 'notes':{const r=A.synthesis[+v];modal(esc(r.title),r.sources.map(id=>observation(E.observations.find(o=>o.id===id))).join(''),'Extension evidence');break}
 case 'method':method();break;
 case 'export':save(v);break;
 case 'product':product(v);break;
 case 'test':inspectTest(v);break;
 case 'products':modal('Packaged extensions',E.flows.map(f=>doBtn('product:'+f.product,`<span><b>${esc(f.product)}</b><small>${esc(f.transfer)}</small></span>${icon('next')}`,'exportRow')).join(''),'13 client packages');break;
 case 'metrics':modal('How to score a fill',`<p>${esc(E.metrics.status)}</p><p>${esc(E.metrics.entry)}</p><h3>Denominators</h3>${Object.entries(E.metrics.populations).map(([k,v])=>'<p><b>'+k+'</b> · '+esc(v)+'</p>').join('')}<h3>Outcome definitions</h3>${E.metrics.formulas.map(([k,v,c])=>fold(k.replaceAll('_',' '),esc(v),esc(c))).join('')}<p>${esc(E.metrics.reporting)}</p>`,'Proposed protocol');break;
 case 'queries':modal('GitHub search log',`<p>${G.uniqueSearchHits} distinct names across ${G.queryCount} queries. The counts below are returned hits before cross-query deduplication. Many are adjacent tools or irrelevant hits.</p>`+G.queries.map(q=>fold(q.query,`<p>${esc(q.notes)}</p>`+q.results.map(n=>`<p>${repoLink('https://github.com/'+n,n)}</p>`).join(''),q.results.length+' hits')).join(''),'Search coverage');break;
 case 'clear':filter='all';query='';sort='new';render();break;
 case 'repos':case 'stageRepos':sheet.close();location.hash='repositories'+(op==='stageRepos'?'/'+A.stages[at].id:'');break;
 case 'checks':sheet.close();location.hash='benchmarks';break;
 case 'bench':{let b=E.benchmark.results.find(x=>x.slice===v),m=family==='all'?b.overall:b.by_family[family];modal(names[v],`<p>${esc(b.scope)}</p><h3>${m.ordered_trials} ordered tests</h3><p>Correct picks · ${m.correct_pick}<br>Correct abstentions · ${m.abstain_as_required}<br>Missed available options · ${m.missed_available}<br>Wrong available choices · ${m.wrong_available}<br>Guesses when uncertain · ${m.proposed_when_should_abstain}</p><h3>Reversal cases</h3><div class="tags">${m.changed_on_reversal.map(id=>doBtn('test:'+id,id,'outline')).join('')||'No reversal changed the outcome.'}</div>`,'Isolated helper · '+family);break}
 case 'limit':$$('[data-cat]').forEach(el=>el.hidden=v!=='all'&&el.dataset.cat!==v);$$('#limitTabs button').forEach(el=>el.setAttribute('aria-pressed',el.dataset.do===k));break;
 }
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-do],[data-stage],[data-repo],[data-tab]');if(!el||!G)return;
 if(el.dataset.stage!=null)selectStage(+el.dataset.stage);
 if(el.dataset.repo)showRepo(G.projects.find(p=>p.repo===el.dataset.repo));
 if(el.dataset.do)action(el.dataset.do);
 if(el.dataset.tab&&el.hash===location.hash){route();window.scrollTo(0,0)}
});
document.addEventListener('keydown',e=>{
 if(!sheet.open&&page==='architecture'&&e.target.closest('.workspace')&&['ArrowRight','ArrowLeft','ArrowUp','ArrowDown'].includes(e.key)){
  e.preventDefault();selectStage(at+(['ArrowRight','ArrowDown'].includes(e.key)?1:-1));$('.pin.active').focus({preventScroll:true});
 }
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
function render(){
 stop();sheet.close();
 document.title=tabs[page]+' · Autofill Lab';
 $$('nav a').forEach(a=>a.dataset.tab===page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
 $('#main').innerHTML=({architecture,repositories,benchmarks,limits})[page]();
 if(page==='architecture')updateStage(at);
 if(page==='repositories'){
 repoResults();$('#q').oninput=e=>{query=e.target.value;repoResults()};$('#stageFilter').onchange=e=>{filter=e.target.value;history.replaceState({},'','#repositories'+(filter==='all'?'':'/'+filter));repoResults()};$('#sort').onchange=e=>{sort=e.target.value;repoResults()}
 }
 if(page==='benchmarks'){bars();demo();$('#family').onchange=e=>{family=e.target.value;bars()};$('#case').onchange=e=>{sliceCase=e.target.value;demo()};}
 if(page==='limits'){budget();$$('.budget input').forEach(el=>el.oninput=budget)}
}
function route(){
 let [p,s]=location.hash.slice(1).split('/');page=pages.includes(p)?p:'architecture';
 if(page==='architecture')at=Math.max(0,A.stages.findIndex(a=>a.id===s));
 filter=stageBy(s)?s:'all';query='';sort='new';render();window.scrollTo(0,0);
}
Promise.all(['architecture','github','evidence'].map(f=>fetch('./'+f+'.json').then(r=>{if(!r.ok)throw Error(f);return r.json()}))).then(data=>{[A,G,E]=data;route();window.addEventListener('hashchange',route)}).catch(e=>{$('#main').innerHTML='<h2>Research could not load</h2><p>Reload the page to try again.</p>';console.error(e)});
