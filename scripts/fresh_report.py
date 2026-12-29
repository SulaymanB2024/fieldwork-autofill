"""Assemble an offline per-employer reader and a JSON dataset from verified observations."""
from pathlib import Path
from collections import Counter
from html import escape as esc
import json,sys
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'.tmp/report'
OUT.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads((ROOT/p).read_text())
def frac(a,b):
    return f'{a:,}/{b:,} ({a/b:.1%})' if b else '—'
def f(d,k,n):return frac(d.get(k,0),d.get(n,0))
def sec(x):return '—' if x is None else f'{x/1000:.2f} s'
def med(d,q='median'):return sec(d.get('workerMs',{}).get(q))
def tr(cols,header=False):
    cell='th' if header else 'td'
    return '<tr>'+''.join(f'<{cell}>{esc(str(v))}</{cell}>' for v in cols)+'</tr>'
def table(names,rows):
    return '<div class="scroll"><table><thead>'+tr(names,True)+'</thead><tbody>'+''.join(tr(row) for row in rows)+'</tbody></table></div>'
def value(v):return json.dumps(v,ensure_ascii=False,indent=1)
study=read('results/fresh/study.json')
workday={name:read('results/workday/'+name+'.json') for name in ['summary','patch-summary','integrated-summary']}
wd=workday['integrated-summary']
speed=read('results/speed/release.json')
priorSpeed=read('results/speed/paired.json')
power=read('results/power/0.2.4.json')
design=read('docs/design-evidence.json')
observations=study['rows']
site=study['release']['bySite']
current=study['release']['totals']
previous=study['original']['totals']
all128=study['expanded']['totals']
summary={'version':'0.2.1','commit':'48c4a76','followupVersion':'0.2.2','followupCommit':'5b7d4b5','safetyVersion':'0.2.3','safetyCommit':'d2f522b','shippedVersion':'0.2.4','shippedCommit':'3297099','date':'2026-12-29','unit':'one fixed public application per employer',
    'publicPages':current,'allPublicIncludingTranslated':all128,'workdayFirstStep':wd,
    'submissions':0,'actualSubmissionRate':None,'completedServerValidationRate':None,
    'definitions':{'correct':'Correct valid blank retained twice by an independent page observer. Unmeasured trials get zero.',
        'requiredKnown':'Detected required blanks with a single direct answer in the synthetic profile.',
        'allKnown':'All known blanks correct on one form with integrity and change checks.',
        'requiredFacts':'Mandatory known blanks correct, other integrity and change checks pass.',
        'wholeForm':'Every detected visible required control satisfied, including files, reviews and writing. No server acceptance is implied.',
        'exceptResume':'Inclusive optimistic count conditional on any remaining required resume upload succeeding. No uploads were made.',
        'workerMs':'Cold extension invocation through final worker return, completed trials only. Page loading and human review excluded.',
        'attempts':'Post-guard events blocked by the submission guard. Trial invalidated. Not a count of actual submitted applications.',
        'bootstrap95':'Employer-cluster percentile intervals, stratified within this ATS draw, 3000 resamples.'},
    'limitations':['One synthetic Boston student. No general population claim.','Repeated cohort, no competitor race. Protocol and engine both changed.',
        'Observed client-side completion only. No file uploads, sign-in, saving, advancement or submission tested.',
        'French FG020 reported separately. Workday evaluated only at the first public guest step.',
        'Cold runs share CPU. Use paired_speed for the controlled comparison.']}
out={'headline':summary,'fresh':study,'workday':workday,'paired_speed':speed,'previous_speed':priorSpeed,'power_user':power,'design':design}
(OUT/'Fieldwork-results-2027.json').write_text(value(out)+'\n')
def row(label,d):
    return [label,f(d,'correct','known'),f(d,'requiredCorrect','requiredKnown'),f(d,'allKnown','forms'),f(d,'wholeForm','forms'),med(d),med(d,'p95')]
columns=['Scope','Known facts','Required facts','Clean forms¹','All required²','Median','p95']
comparison=table(columns,[row('0.2.0',previous),row('0.2.1',current)]+[row(k,v) for k,v in site.items()]+[row('With translated form',all128)])
failures=study['release']['byKey']
top=table(['Known fact','Correct','Blank','Unverified / wrong','Unobserved','Other misses'],[
    [k,frac(x.get('correct',0),x['total']),x.get('blank',0),x.get('incorrect_or_unverified',0),x.get('unobserved',0),
      x.get('missed',0)-sum(x.get(key,0) for key in ['blank','incorrect_or_unverified','unobserved'])] for k,x in failures.items() if x.get('missed')])
g=wd['guest']
wt=table(['Workday guest screen','Known facts','Worker','All visible required','Controls changed outside key'],
  [[r['employer'],frac(r['correct'],r['expected']),sec(r.get('workerMs')),'Yes' if r['allVisibleRequiredVerified'] else 'No',r['controlsChangedOutsideKey']] for r in g])
def detail(r):
    t=r['totals']
    where=r['page_id']+' · '+r['site']
    state='Complete' if t['wholeForm'] else 'Known facts complete' if t['allKnown'] else 'Needs work' if t['measured'] else 'Unmeasured'
    gaps=[str(v['label']) for v in r['requiredGaps']]
    issues=[(i['label'],i.get('key','extra'),i['status']) for i in r['issues']]
    info=table(['Question','Key','Outcome'],issues) if issues else '<p>No field exceptions under the known-fact rubric.</p>'
    return f"""<details data-site="{esc(r['site'])}" data-outcome="{state}"><summary><b>{esc(r['employer'])}</b><small>{where}</small>
      <span>{t.get('correct',0)}/{t['known']} facts</span><span>{sec(r.get('workerMs'))}</span><em>{state}</em></summary>
      <section><p>{esc(r['status'])} · {esc(r['listing'])}</p><p><b>Required gaps</b> {esc(' • '.join(gaps)) if gaps else 'None detected'}</p>{info}</section></details>"""
lookup=''.join(detail(r) for r in sorted(observations,key=lambda x:x['employer'].casefold()))
cp=speed['bothStrict']
t=cp['milliseconds']
timeTable=table(['Build','Passed all checks','Median','p95'],[[v,frac(speed['summary'][v]['strict_passes'],speed['summary'][v]['forms']),sec(t[v]['p50']),sec(t[v]['p95'])] for v in ['0.1.1','0.2.4']])
links=study['linksFollowup']['paired']
linkTable=table(columns,[row('0.2.1',links['before']),row('0.2.4',links['after'])])
safety=study['safetyFollowup']['paired']
safetyTable=table(columns,[row('0.2.1',safety['before']),row('0.2.3',safety['after'])])
revision=study['postStudyFix']['paired']
fix=table(columns,[row('0.2.1',revision['before']),row('0.2.2',revision['after'])])
reference=study['sameProtocolReference']['paired']
samegate=table(columns,[row('0.1.1',reference['before']),row('0.2.1',reference['after'])])
pair=study['paired']
matched=pair['sameCorrectFieldsWithSafeguards']
cards=[('Known facts','correct','known'),('All required facts','requiredFacts','forms'),('Picker selections','pickerCorrect','pickers'),('All required items','wholeForm','forms')]
tiles=''.join(f'<div><span>{name}</span><strong>{current.get(k,0)/current[n]:.1%}</strong><small>{current.get(k,0):,} of {current[n]:,}</small></div>' for name,k,n in cards)
lo,hi=study['bootstrap95']['correctRate']
html=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>Fieldwork · 168 employers</title>
<style>
:root{{color-scheme:light;--ink:#123435;--green:#096453;--line:#cbdad3;--soft:#e0eee8}}
*{{box-sizing:border-box}}body{{margin:auto;max-width:1180px;padding:3.8vw;color:var(--ink);background:#f8f8f3;font:16px/1.56 system-ui,sans-serif}}
main{{margin:auto}}h1,h2{{line-height:1.14;letter-spacing:-.034em;margin:0 0 1rem}}h1{{font:normal clamp(38px,5vw,68px)/1.06 Georgia,serif;letter-spacing:-.04em;max-width:870px}}h2{{font-size:1.67rem;margin-top:2.7rem}}
p{{max-width:84ch}}header{{display:flex;justify-content:space-between;align-items:center;font-weight:700;border-bottom:1px solid var(--line);margin-bottom:2.7rem;padding-bottom:.9rem}}
small,td,th,span{{font-variant-numeric:tabular-nums}}small{{color:#45615d}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);margin:2rem 0}}
.metrics div{{background:var(--soft);padding:1rem 1.2rem}}.metrics strong{{display:block;font-size:clamp(1.6rem,4vw,3rem);font-weight:600;letter-spacing:-.05em}}
.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}}th,td{{text-align:right;border-bottom:1px solid var(--line);padding:.68rem .5rem}}
th{{background:var(--soft)}}th:first-child,td:first-child{{text-align:left}}td:first-child{{font-weight:600;white-space:normal}}input,select{{font:inherit;background:white;color:inherit;border:1px solid #8ea6a0;border-radius:.35em;padding:9px;max-width:100%}}
nav{{display:flex;flex-wrap:wrap;gap:.65em;align-items:center;margin:1rem 0}}input{{flex:1;min-width:15ch}}details{{border-top:1px solid var(--line)}}
summary{{display:grid;cursor:pointer;gap:.5em;align-items:center;grid-template-columns:2fr 1.6fr 1fr .7fr 1.4fr;padding:.8em .25em;font-size:.91rem}}summary:hover,details[open]{{background:#eef4ee}}summary b::before{{content:'＋ ';color:var(--green)}}details[open] summary b::before{{content:'− '}}em{{font-style:normal;color:var(--green);font-weight:600}}
section{{padding:.5em 1em 1.5em;overflow-wrap:anywhere}}section p{{font-size:14px}}section .scroll td:first-child{{max-width:60ch}}footer{{margin:2.8rem 0 1rem;color:#45615d}}
@media(max-width:720px){{.metrics,summary{{grid-template-columns:1fr 1fr}}.metrics div{{padding:.7rem}}summary b{{grid-column:1/-1}}header{{font-size:13px}}}}
</style><main><header><span>Fieldwork &nbsp; / &nbsp; Engineering study &nbsp; · &nbsp; 0.2.1–0.2.4</span><small>29 Dec 2026</small></header>
<h1>How far did autofill get<br>across 168 employers?</h1>
<p>We tested 127 public forms twice, checked a French form separately and visited 40 Workday employers. The profile represented a Boston student with an approved résumé. We never attached a file on a live site, signed in, advanced the form or submitted an application.</p>
<div class="metrics">{tiles}</div>
<p><b>Only {current['requiredOnlyKnown']} of {current['forms']} forms had every visible requirement covered by known facts.</b> Required files appeared on {current['needs_file']} forms, personal review on {current['needs_review']} and writing on {current['needs_essay']}. Categories overlap. If every outstanding résumé attachment succeeded, at most {current['exceptResume']} forms would have passed with no other change.</p>
<h2>Paired public forms</h2>{comparison}
<p>¹ Every known fact survived readback without a detected integrity issue. ² Every visible mandatory control also had to be satisfied, including required files and declarations. Optional blanks can remain. A clean screen cannot establish acceptance or final application completion.</p>
<p>Across {current['measured']} measured runs, the extension left {current['failure_blank']} known controls empty. The observer detected {current['failure_unexpected']} unexpected changes, {current['failure_incorrect_or_unverified']} wrong or unverified answers and {current['failure_unstable']} unstable values. Unobserved trials earned zero credit. The original guard blocked {previous['attempts']} events during the first run and {current['attempts']} during the follow-up. Each affected trial failed. Before synthetic entry the pages also raised {previous['initialGuardEvents']} and {current['initialGuardEvents']} guard events respectively. The guard was active in both periods.</p>
<p>Both the extension and the network gate changed. The second run supported region filters and US academic pickers. The baseline and release shared the same answer key. This comparison includes studied employers. The 95% within-sample interval for retained facts was {lo:.1%} to {hi:.1%} using 3,000 stratified employer resamples. It excludes changes in profile, network and site design.</p>
<h2>Same network rules on 24 employers</h2>{samegate}
<p>Eight per platform, preselected by an independent hash order. Both builds used identical protocol files and answer keys. Product order and network timing were not randomized. The new release recovered {reference['transition'].get('missToCorrect',0)} previously missed facts and lost {reference['transition'].get('correctToMiss',0)} previously correct facts.</p>
<h2>Where the known answers failed</h2>{top}
<p>Five city pickers remained blank. FG004, FA011 and FL024 recorded no approved city lookup. FL004 and FL021 received a successful response without a confirmed matching selection. The location total includes three more misses in text fields asking for both city and state.</p>
<p>The frozen key has limitations. FL021 asked for a graduation year. The recorded 2028 was marked unverified against a year and month. FG011 included a degree and specialization constraint that student status alone cannot answer. We preserved the original results in both cases.</p>
<h2>Six targeted checks after the study</h2>{fix}
<p>Version 0.2.2 addresses combined city and state fields, ambiguous social links, and student-status questions in Lever radio groups. The six selected pages are regression cases. All broad scores in this report remain tied to the 0.2.1 code. No follow-up value replaces an earlier miss.</p>
<h2>Eight safety and interpretation checks</h2>{safetyTable}
<p>Version 0.2.3 added a temporary submit-event guard and reviewed language that triggered misleading matches, including a ranking question mentioning mobile engineering, an essay mentioning GitHub and a doctoral section. This set includes one translated page and one guard intervention from the main study. In a local browser test a submit event during filling was cancelled and normal manual control returned after the fill. A website can still transmit or autosave answers directly.</p>
<h2>Final build and the portfolio regression</h2>{linkTable}
<p>Version 0.2.3 interpreted “Portfolio website” as two different links. Version 0.2.4 treats this as one portfolio and asks for review on mixed availability or alternative-link requests. The table covers three previously inspected pages with these prompts. The broad rate still describes 0.2.1.</p>
<h2>Speed, holding successful work constant</h2>
<p>Version 0.2.4 was faster on {cp['faster']} of {cp['n']} local forms that passed both versions. The median paired time reduction was {cp['medianRelativeReduction']:.1%}. We alternated build order on Chromium with all network traffic blocked. Times cover the worker call, excluding page load, human interaction and independent observation.</p>
{timeTable}
<p>On {matched['n']} live pairs with identical correct fields and clean observations, 0.2.1 was faster on {matched['faster']}. Shared CPU, site latency and menu changes limit attribution. Replacing a lookup with a blank can make a run faster without saving the applicant time.</p>
<h2>Workday access and guest screens</h2>
<p>{wd['gates']} of 40 employers required an account. The integrated 0.2.1 build retained {wd['correct']} of {wd['eligible']} known answers on the three previously examined guest screens. {wd['verifiedVisibleSteps']} met all visible requirements. A later Workday screen was never reached.</p>{wt}
<h2>Inspect the 128 public forms</h2>
<p>Includes the supplementary French page FG020. Expand a row for required gaps and exceptions. Employer names and form labels come from public listings.</p>
<nav><input type="search" id="q" placeholder="Find an employer or page ID" aria-label="Find an employer or page ID"><select id="s" aria-label="Platform"><option value="">All platforms</option><option>Greenhouse</option><option>Ashby</option><option>Lever</option></select>
<select id="o" aria-label="Outcome"><option value="">All outcomes</option><option>Complete</option><option>Known facts complete</option><option>Needs work</option><option>Unmeasured</option></select><output id="n" aria-live="polite">128 forms</output></nav>
{lookup}
<footer>Offline report · Frozen SimplifyJobs internship index 617d10d · One employer per draw within platform · No application submissions</footer></main>
<script>
const byId=x=>document.getElementById(x);
const entries=Array.from(document.querySelectorAll('details'));
function filter(){{let n=0;for(const e of entries){{e.hidden=!!((byId('s').value&&e.dataset.site!==byId('s').value)||(byId('o').value&&e.dataset.outcome!==byId('o').value)||!e.querySelector('summary').textContent.toLowerCase().includes(byId('q').value.trim().toLowerCase()));if(!e.hidden)n++}}byId('n').textContent=n+' form'+(n===1?'':'s')}}
for(const id of ['q','s','o'])byId(id).addEventListener('input',filter)
</script></html>"""
(OUT/'Fieldwork-report-2027.html').write_text(html)
print(OUT)
