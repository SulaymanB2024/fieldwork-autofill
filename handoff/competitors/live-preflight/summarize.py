"""Build the signed-out preflight report. Preserve a null score for every unstarted trial."""
import csv, json, statistics, collections, itertools, hashlib
from pathlib import Path
BASE=Path(__file__).resolve().parent
def load(file):return json.loads(file.read_text())
def readlines(file):return list(map(json.loads,file.read_text().splitlines())) if file.exists() else []
def save(file,x):file.write_text(json.dumps(x,ensure_ascii=False,indent=1)+'\n')
def lines(file,rows):file.write_text(''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n' for x in rows))
def report():
 source=BASE.parent/'autofill-corpus'
 trials=readlines(source/'trial-plan.jsonl')
 market=load(BASE/'pages.json')
 rows=readlines(BASE/'observations/preflight.jsonl')
 rechecks=readlines(BASE/'observations/rechecks.jsonl')
 products=['Simplify','Jobright']
 packages={x['product']:{k:x[k] for k in ['version','store','crx_sha256']} for x in load(source/'products.json') if x['product'] in products}
 assert len(trials)==240 and len({t['pair']for t in trials})==120
 byid={(r['page_id'],r['product']):r for r in rows}
 assert len(rows)==len(byid)==48
 assert all(r['autofill_started']==r['submitted']==False for r in rows+rechecks)
 assert all(t['status']=='unrun' for t in trials)
 active={**byid,**{(r['page_id'],r['product']):r for r in rechecks}}
 for r in rows+rechecks:
  if r.get('screenshot'):assert (BASE/r['screenshot']).is_file()
 counts={}
 for p in products:
  aa=[r for r in rows if r['product']==p]
  final=[r for r in active.values() if r['product']==p]
  counts[p]=dict(**packages[p],checks=len(aa),initial_surface=dict(collections.Counter(x['seen']for x in aa)),after_recheck=dict(collections.Counter(x['seen']for x in final)),planned_trials=120,started_trials=0,scoreable_runs=0,required_field_accuracy=None,repair_free_completion_rate=None,p50_fill_s=None,p95_fill_s=None,field_failures=None)
  if p=='Jobright':
   counts[p].update(setup_plus_disabled_start_first_pass=sum(bool(r.get('jobright_account_message') and r.get('jobright_disabled_start')) for r in aa),observed='The panel requires account setup and profile completion. The Start Applying button was disabled where this message was visible.')
  else:
   counts[p].update(branded_text_first_pass=sum(bool(r.get('simplify_branded_ui'))for r in aa),observed='Initial accessibility scans checked four branded text variants. No signed-in Simplify profile was available. Its product page says supported applications are filled from a Simplify profile. The absence of text does not prove a detection or filling failure.')
 pages=[]
 for t in market:
  k=t['page_id']
  a,b=[byid[k,p]for p in products]
  x,y=[active[k,p] for p in products]
  same=x['seen']==y['seen']
  apps=same and x['seen']=='application controls'
  equivalent=apps and a.get('accessible_controls')==b.get('accessible_controls') and a.get('widget_labels')==b.get('widget_labels') and x==a and y==b
  labels=a.get('widget_labels',[]) if equivalent else []
  dup={label:n for label,n in collections.Counter(labels).items()if n>1}
  pages.append(dict(**t,title=a.get('title') or b.get('title'),surface_after_recheck=x['seen'] if same else 'different surfaces',paired_form_observed=apps,matched_initial_role_counts_and_ordered_labels=equivalent if apps else None,visible_widget_count=sum(a['accessible_controls'].values()) if equivalent else None,repeated_accessible_labels=dup or None))
 lines(BASE/'page-comparison.jsonl',pages)
 bysite={}
 for site in ['Greenhouse','Ashby','Lever','Workday']:
  group=[r for r in pages if r['site']==site]
  assert len(group)==6
  ts=[r['first_surface_ms']for r in rows if r['site']==site and r.get('first_surface_ms') is not None and r['seen'] in ('application controls','candidate sign-in')]
  counts_list=[p['visible_widget_count'] for p in group if p['visible_widget_count'] is not None]
  bysite[site]=dict(postings=6,employers=sorted(set(p['employer']for p in group)),planned_pairs=30,started_pairs=0,surfaces_after_recheck=dict(collections.Counter(r['surface_after_recheck']for r in group)),paired_form_observed=sum(r['paired_form_observed']for r in group),matching_accessibility_inventories=sum(r['matched_initial_role_counts_and_ordered_labels']==True for r in group),widgets_min=min(counts_list,default=None),widgets_max=max(counts_list,default=None),postings_with_duplicate_option_or_field_label=sum(bool(r['repeated_accessible_labels'])for r in group),page_only_median_ms=statistics.median(ts) if ts else None,observations_timed=len(ts))
 summary=dict(status='preflight_complete_fill_benchmark_blocked',planned_pairs=120,planned_attempts=240,scored_pairs=0,real_postings=len(market),first_pass_page_checks=len(rows),page_rechecks=len(rechecks),applications_submitted=0,applicant_records_entered=0,documents_uploaded=0,
  by_product=counts,by_site=bysite,live_postings_with_forms_in_both=sum(r['paired_form_observed']for r in pages),
  method=['Public application URLs from the company boards for Ramp, Palantir, Zoox, Cloudflare, Figma and NVIDIA. Six distinct postings per platform. These postings are availability checks. A posting is not a verified instance of a planned fault scenario.',
  'One fresh signed-out profile per product with the corresponding Chromium extension loaded unpacked from a hash-checked CRX. The reserved _metadata folder is excluded. Unpacked installs can have different extension IDs from store installs. The background workers launched. Vendor tutorials excluded.',
  'Playwright 1.62.0 with headless Chromium '+rows[0]['browser']+'. Profiles visit the same pages in offset order, retaining their own browser cache. No claim of browser-independent performance.',
  'First surface milliseconds measure wall time since navigation to a visible text input or the Workday sign-in step. Only recognized screens with a recorded time count in medians. The two browser contexts are pooled. This measures page and environment latency before autofill and must never be used for an extension speed comparison.',
  'Count visible accessibility nodes for textbox, radio, checkbox, combobox and spinbutton. A group can contribute many nodes. Files and custom widgets may be missing. These are not field denominators. Duplicate option labels such as Yes may refer to unrelated questions.',
  'A first-pass signed-out form needs an observed widget and a Submit application button. No button was pressed on those forms. The separate Workday manual-route check stopped at account sign-in. Rechecks confirm screen availability only and do not replace first-pass timing.',
  'No timed fill, manual correction, ATS save or submission test was started. No errors, failures, or timeouts of an autofill run can be attributed to a product. All score fields stay null.'],
  blockers=['User confirmed access to dedicated test accounts, but the interactive desktop connection failed before account handoff. The automated test runner has no interactive display for sign-in.','NVIDIA Workday requires a separate candidate sign-in before applicant fields are visible.','The original five profile variants, independent answer keys and required scenario conditions have not been matched to signed-in runs. Forced errors or late responses cannot be assumed on public pages.'],
  references=['https://simplify.jobs/copilot','https://simplify.jobs/auth/login','observations/Simplify-login.png','observations/Workday-manual-route.png','observations/G01-Jobright.png','observations/preflight.jsonl','observations/rechecks.jsonl'])
 save(BASE/'results.json',summary)
 updated=[]
 for r in trials:
  reasons=['interactive_sign_in_unavailable','matched_profile_unavailable','scenario_not_verified']
  if r['site']=='Workday':reasons+=['workday_candidate_sign_in_required_on_checked_tenant']
  updated.append({**r,'status':'not_started','blockers':reasons,'started':False,'elapsed_seconds':None,'no_repair_pass':None,'required_correct':None,'failure_stage':None})
 lines(BASE/'trial-status.jsonl',updated)
 print(json.dumps({k:summary[k]for k in ['live_postings_with_forms_in_both','by_site','by_product']},ensure_ascii=False))
if __name__=='__main__':report()
