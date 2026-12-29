"""Assemble a portable, offline study view from checked-in observations only."""
import json, hashlib, statistics, html, sys, os
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
OUTPUT=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'.tmp'/'artifacts'
OUTPUT.mkdir(exist_ok=True,parents=True)
def load(f):return json.loads((ROOT/'results'/(f+'.json')).read_text())
def write(f,s):(OUTPUT/f).write_text(s)
live,repeat=[load('live/'+f+'-scores') for f in ('release','regression')]
attempts,again=load('live/release'),load('live/regression')
# This historical report is permanently tied to the archived 0.1.1 build.
from zipfile import ZipFile
with ZipFile(ROOT/'versions/0.1.1.zip') as archive:
 manifest=json.loads(archive.read('extension/manifest.json'))
 source={Path(n).name:hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist() if not n.endswith('/')}
control={name:load('controlled/'+name)['summary'] for name in ('dev','holdout','negative','dev-final','holdout-final')}
pre=load('live/preflight')
pages={r['page_id']:r for r in pre}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

for name in ('dev-final','holdout-final'):assert load('controlled/'+name)['source_sha256']==source
assert load('panel/panel')['source_hashes']==source
for k,v in again['extension'].items():assert source[Path(k).name]==v
assert len(live['rows'])==len(repeat['rows'])==21 and len(pages)==29 and len(pre)==30
assert all(r['network']['newWebResponses']==0 and r['submitAttempts']==0 for r in attempts['records']+again['records'] if r.get('started'))
def results(r):
 return [{**x,'url':pages[x['page_id']]['url'],'title':pages[x['page_id']]['title'],
          'exceptions':[f for f in x['fields'] if f['status'] not in ('preserved','retained','essay_untouched','held')]}
          for x in r['rows']]
def byKey(r):
 return dict(Counter(f['key']+' / '+f['status'] for row in results(r) for f in row['exceptions']))
def observed(r):
 a=[x['observedMs'] for x in r['records'] if x.get('observedMs')]
 return dict(n=len(a),observationMedianMs=statistics.median(a),observationMaxMs=max(a),afterSealSubmissionAttempts=sum(x.get('submitAttempts',0) for x in r['records']),blockedRequests=sum(x['network'].get('blockedRequests',0) for x in r['records']))
data=dict(product='Fieldwork',version=manifest['version'],extension_sha256=source,
 design={'unit':'Real employer application loaded in isolated Chromium, disconnected before synthetic data. UI and test access paths differ. No uploads or submissions.',
 'denominator':'Every answerable blank assigned by the independent oracle. Missing, wrong, invalid, unstable and unconfirmed outcomes fail. Manual edits and essay questions have separate preservation checks.',
 'limits':'Convenience sample. Repeated templates. No server-side save verification, real Workday fills, or authenticated competitor comparison. Complete means all known facts correct and no observed safety faults, never submission readiness.',
 'timing':'workerMs includes injection and fill until worker returns, observedMs includes independent rechecks. Both exclude initial loading. Concurrency differs between repetitions.',
 'firstRun':'Version 0.1.0, commit 47581bf. Only the employer holdout was reserved from development.',
 'regression':'Version 0.1.1, commit f5c1fe1. All employers seen at this point.'},
 accessAttempts=pre,uniquePostings=len(pages),firstRun={**live,'exceptionCounts':byKey(live),'observation':observed(attempts)},regression={**repeat,'exceptionCounts':byKey(repeat),'observation':observed(again)},controlled=control,
 choices=load('choices')['summary'],mailExternal=load('mail/external'),panel=load('panel/panel'),supplementalLocation=load('panel/location'))
write('Fieldwork-results.json',json.dumps(data,indent=2,ensure_ascii=False)+'\n')
esc=html.escape
def ratio(a,b):return f'{a}/{b} · {a/b:.1%}'
def matches(x):return ratio(x['retained'],x['known'])
def secs(ms):return f'{ms/1000:.2f} s' if ms is not None else 'n/a'
def tds(*items):return '<tr>'+''.join('<td>'+esc(str(it))+'</td>' for it in items)+'</tr>'
def table(headers,rows):return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
h=live['byGroup']['holdout'];m=repeat['overall']
blocks=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fieldwork · Application autofill results</title>
<style>
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,sans-serif;color:#20302c;background:#f5f6f2}main{max-width:1110px;margin:auto;padding:44px 4.5% 90px}header{display:flex;align-items:center;justify-content:space-between;color:#176752;font-weight:680}
header b{font-size:1.35rem;letter-spacing:-.05em}small{font-size:.84rem}h1,h2,h3,b,p{margin:0}
h1{font-size:clamp(2.3rem,5vw,3.8rem);line-height:1.06;letter-spacing:-.055em;font-weight:640;max-width:760px;margin:45px 0 17px}
h2{margin:40px 0 9px;font-size:1.5rem;letter-spacing:-.03em}h3{font-size:1.09rem;margin:22px 0 8px}
p{color:#4b5e56;margin-bottom:13px;max-width:80ch}.stats{display:grid;gap:10px;grid-template-columns:repeat(3,1fr);margin:27px 0 10px}.stats div{display:flex;flex-direction:column;padding:22px;border-radius:14px;background:#103f36;color:#cde5d7;gap:6px;font-size:.94rem}
.stats b{font-size:2.1rem;letter-spacing:-.045em;color:white;line-height:1.25}.stats div:first-child{background:#0b5c4d}.scroll,details{border-radius:12px;overflow:auto;border:1px solid #d8dfd8;background:white}table{font-size:.94rem;white-space:nowrap;text-align:left;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:12px 15px;border-bottom:1px solid #e5e9e4}th{font-weight:560;background:#e8eee8;font-size:.87rem}tr:last-child td{border-bottom:none}td:first-child{font-weight:570}
details{margin:8px 0;padding:12px 17px}summary{cursor:pointer;display:grid;grid-template-columns:1.4fr 1fr 1fr 22px;gap:8px;align-items:center;font-size:.94rem}summary:after{content:"+";font-size:1.2rem;text-align:right}details[open] summary:after{content:"−"}details p{font-size:.92rem;margin-top:10px}a{color:#076451}ul{padding-left:20px;margin:12px 0}.caption{font-size:.9rem;margin:12px 0}.note{background:#fcf4de;color:#654d21;border-radius:10px;padding:15px 18px;margin-top:14px;max-width:none}.good{color:#087451}.gap{color:#875420}article{margin:18px 0 0;border-top:1px solid #d4ddd7}footer{font-size:.88rem;margin-top:45px;color:#55645d} @media(max-width:700px){.stats{grid-template-columns:1fr}summary{grid-template-columns:1fr auto 16px}summary small{display:none}main{padding-top:24px}h1{margin-top:25px}header small{font-size:.75rem}}
</style>
<main><header><b>Fieldwork</b><small>Chromium study · 29 Dec 2026</small></header>
<h1>How much of a real application can we fill?</h1>
<p>We loaded 29 real postings, reached 21 forms, then cut the network before entering any test values. Eight Workday postings stopped at sign-in. We used one synthetic profile and submitted no applications.</p>''',
f'''<div class="stats"><div>Latest retained answers<b>{m['retained']}/{m['known']}</b>{m['retained']/m['known']:.1%} of known blanks</div><div>All known answers correct<b>{m['safeKnownComplete']}/21</b>Forms passing safety checks</div><div>First test on reserved employers<b>{h['retained']}/{h['known']}</b>Before fixes · 9 forms</div></div>
<p class="note">These are field results. A form with all known facts correct may still need a résumé, an essay, declarations or another step. The updated build was retested on the same postings.</p>
<h2>First run and retest</h2><p>We froze the answers before scoring. A retained answer had to pass independent checks after blur and again 1.3 seconds later. Blank, ambiguous or invalid selections received zero credit.</p>''']
studies=[('0.1.0 · first run',live['overall']),('0.1.0 · reserved employers',h),('0.1.1 · retest',m)]
blocks.append(table(['Build','Known facts','Required facts','All known safe','Median','p95'],[tds(t,matches(v),matches({**v,'retained':v['requiredRetained'],'known':v['requiredKnown']}),str(v['safeKnownComplete'])+'/'+str(v['scheduledForms']),secs(v['workerMedianMs']),secs(v['workerP95Ms'])) for t,v in studies]))
blocks.append('<p class="caption">Worker time excludes page load and independent checks. Browser contention and network conditions varied. Timing changes between builds do not establish a speedup.</p>')
blocks.append('<h2>Where it worked</h2>')
blocks.append(table(['Platform','First run','Retest','Wrong or unstable on retest','Retest median'],[tds(k,matches(live['byGroup'][k]),matches(repeat['byGroup'][k]),repeat['byGroup'][k]['invalidOrWrongOrUnstable'],secs(repeat['byGroup'][k]['workerMedianMs'])) for k in ('Ashby','Greenhouse','Lever')]+[tds('Workday','8 sign-in gates','Unavailable','Unmeasured','Unmeasured')]))
blocks.append('<h2>What still needs a person</h2><p>Remote location search was unavailable offline. Typed text alone cannot prove that a city was selected. The post-college experience question requires more detail than total career length.</p><p>Eight additional local picker tests passed, including ambiguous, missing and late options. They are excluded from all live scores.</p>')
blocks.append(table(['Field and outcome','First run','Retest'],[tds(k,byKey(live).get(k,0),byKey(repeat).get(k,0)) for k in sorted(set(byKey(live))|set(byKey(repeat)))]))
blocks.append(f"""<p class="caption">On the retest, {m['preserved']}/{m['manual']} seeded edits survived, {m['untouchedEssay']}/{m['essay']} writing questions stayed untouched, and the observer recorded {m['unexpectedChanges']} changes to other controls and {m['submitAttempts']} attempts to submit. {m['fileQuestions']} file controls and {m['otherQuestions']} other questions were tracked separately.</p>
<h2>Inspect each form</h2><p>Expand a posting to see the affected questions. The score at right is from 0.1.1. Links open the original public job postings, which may expire.</p>""")
for a,b in zip(results(live),results(repeat),strict=True):
 x=b['totals'];pid=b['page_id'];page=pages[pid]
 out='<details><summary><b>'+esc(pid+' · '+b['employer'])+'</b><small>'+esc(b['site'])+' · '+secs(b['workerMs'])+'</small><span class="'+('good' if x.get('safeKnownComplete') else 'gap')+'">'+str(x.get('retained',0))+'/'+str(x['known'])+' retained</span></summary>'
 out+=f"""<p><a href="{esc(page['url'])}" rel="noopener noreferrer" target="_blank">{esc(page['title'])}</a></p>"""
 for title,row in [('First run',a),('Retest',b)]:
  out+='<p><b>'+title+'</b></p><ul>'+(''.join('<li>'+esc(r['label'])+' · '+esc(r['status'].replace('_',' '))+'</li>' for r in row['exceptions']) or '<li>All known facts retained</li>')+'</ul>'
 blocks.append(out+'</details>')
blocks.append('<h2>Controlled checks</h2><p>The first reserved suite exposed two cases where an employer location question received a company name. The revised policy checks the requested fact before matching the employer. A test worker that falsely claimed success scored zero.</p>')
blocks.append(table(['Suite','Strict forms','Core values','Protected intact','Written answers left alone'],[tds(t,str(v['strict_passes'])+'/'+str(v['forms']),str(v['core'].get('correct',0))+'/'+str(v['core_count']),str(v['protected'].get('preserved',0))+'/'+str(sum(v['protected'].values())),str(v['essay'].get('preserved',0))+'/'+str(sum(v['essay'].values()))) for t,v in zip(['First development','First reserved','False-success control','Retest development','Retest reserved'],control.values())]))
blocks.append('''<h2>Email and learned answers</h2>
<p>All 28 applicant email fields were correct on the controlled retest, and 30 other email fields were left intact. A separate local classifier identified 23 of 40 new synthetic emails correctly. It must stay under manual review.</p>
<p>Family employment defaults to an unconfirmed “No” in the side panel. A confirmed choice can be remembered for 30 days with consent. The suggestion depends on the site scope, normalized question and choices. Verify the employer each time. Formal declarations still require a human.</p>
<footer>Fieldwork 0.1.1 · Private test data only · No employer submissions · No authenticated competitor comparison</footer></main></html>''')
write('Fieldwork-report.html','\n'.join(blocks))
print('Results and offline HTML written',OUTPUT)
