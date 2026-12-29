"""Evaluate the fixed samples and the single translated listing. Never select the best run."""
import sys, hashlib, json, random, statistics, math, zipfile
from pathlib import Path
from collections import Counter,defaultdict
import score
from score import HERE, ROOT, OUT, get, grade, summarize, summary
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sources(version):
 z=ROOT/'versions'/(version+'.zip')
 if z.exists():
  with zipfile.ZipFile(z) as archive:
   return {n[10:]:hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist() if n.startswith('extension/') and not n.endswith('/')}
 d=ROOT/'extension'
 return {str(p.relative_to(d)):digest(p) for p in d.rglob('*') if p.is_file()}
def rate(n,d):return round(n/d,6) if d else None
def dist(x):
 x=sorted(v for v in x if v is not None)
 return dict(n=len(x),median=statistics.median(x),p95=x[math.ceil(len(x)*.95)-1]) if x else None
def audit(t,questions):
 r=grade(t,questions)
 q={x['uid']:x for x in questions}
 a=t.get('audit',{})
 if t.get('started'):assert a['sealed']
 sites={'jobs.ashbyhq.com','jobs.lever.co','api-geocode-earth-proxy.greenhouse.io'}
 assert all(x['host'] in sites for x in a.get('city',[]))
 assert all(x['host']=='boards.greenhouse.io' for x in a.get('education',[]))
 file_changes=[v for s in ['before','early','after'] for v in t.get(s,[]) if v['type']=='file' and v['value']]
 assert not file_changes
 c=r['totals']
 for k in ('file','essay','review'):
  c['required_'+k]=sum(x['required'] and x['category']==k for x in questions)
  c['needs_'+k]=int(c['required_'+k]>0)
 c['filesChanged']=0
 c['educationResponsesOK']=sum(200<=x['status']<300 for x in a.get('education',[]))
 c['educationResponses']=len(a.get('education',[]))
 c['initialGuardEvents']=a.get('initialSubmitEvents',0)
 c['pagesWithGuardEvent']=int(c['attempts']!=0)
 c['errors']=int(t['status']=='error')
 c['requiredOnlyKnown']=int(all(not x['required'] or x['category']=='known' for x in questions))
 for item in r['knownByField']:
  key=q[item['uid']]
  item.update(required=key['required'],combo=key['combo'])
  if key['key'] in ('location','city') and key['combo']:
   c['pickers']=c.get('pickers',0)+1
   c['pickerCorrect']=c.get('pickerCorrect',0)+int(item['status']=='correct')
 r.update(audit=a,url=t.get('resolved'),browser=t.get('browser'),timing=t.get('diagnostic',{}).get('stages',[]))
 return r
def collect(name,ids,oracle,ver):
 folder=OUT/name
 lock=get(folder/'lock.json')
 assert ver==lock['version'] and sources(ver)==lock['source']
 for k,v in lock['protocol'].items():assert digest(HERE/k)==v,k
 missing=set(ids)-{p.stem for p in folder.glob('F*.json')}
 assert not missing,f'{name} missing {len(missing)} pages'
 assert len(list(folder.glob('F*.json')))==len(ids)
 rows=[]
 for uid in ids:
  t=get(folder/(uid+'.json'))
  assert t['page_id']==uid
  rows.append(audit(t,oracle[uid]))
 return rows
def breakdown(rows):
 by=defaultdict(Counter)
 for r in rows:
  for f in r['knownByField']:
   a=by[f['key']];a['total']+=1;a[f['status']]+=1
   if f['status']!='correct':a['missed']+=1
 return dict(sorted(by.items(),key=lambda i:-i[1]['missed']))
def stats(rows):
 totals=summary(rows)
 for key,denom in [('correct','known'),('requiredCorrect','requiredKnown'),('allKnown','forms'),('requiredFacts','forms'),('wholeForm','forms'),('locationCorrect','locations'),('pickerCorrect','pickers')]:
  totals[key+'Rate']=rate(totals.get(key,0),totals.get(denom,0))
 totals['requiredReachedRate']=rate(totals.get('requiredCorrect',0),totals.get('required',0))
 return totals
def paired(old,new):
 a={r['page_id']:r for r in old}
 pairs=[(a[r['page_id']],r) for r in new if r['page_id'] in a]
 assert len(pairs)==len(old)
 left=stats([v for v,_ in pairs]);right=stats([v for _,v in pairs])
 assert left['known']==right['known']
 ok=[(v,w) for v,w in pairs if v['totals']['measured'] and w['totals']['measured']]
 def times(sub):
  return dict(n=len(sub),beforeMs=dist(v['workerMs'] for v,_ in sub),afterMs=dist(w['workerMs'] for _,w in sub),
   faster=sum(w['workerMs']<v['workerMs'] for v,w in sub),pairedDifferenceMs=dist(w['workerMs']-v['workerMs'] for v,w in sub))
 def clean(row):
  t=row['totals']
  return not any(t.get(k,0) for k in ['failure_unexpected','failure_unstable','failure_incorrect_or_unverified','new','failure_missing_control'])
 same=[(v,w) for v,w in ok if clean(v) and clean(w) and v['knownByField']==w['knownByField']]
 change=Counter()
 for v,w in pairs:
  for x,y in zip(v['knownByField'],w['knownByField'],strict=True):
   assert x['uid']==y['uid']
   change[('correct' if x['status']=='correct' else 'miss')+'To'+('Correct' if y['status']=='correct' else 'Miss')]+=1
 return dict(before=left,after=right,transition=change,bothObserved=times(ok),sameCorrectFieldsWithSafeguards=times(same))
def uncertainty(rows):
 # Re-sample whole employers inside their ATS. Keeps correlated fields together.
 rng=random.Random(20271229);groups=defaultdict(list)
 for r in rows:
  x=r['totals'];groups[r['site']].append((x.get('correct',0),x['known'],x['allKnown']))
 field=[];form=[]
 for _ in range(3000):
  replica=[rng.choice(v) for v in groups.values() for _ in v]
  u,d,c=map(sum,zip(*replica))
  field.append(u/d);form.append(c/len(replica))
 return {k:[round(sorted(v)[i],5) for i in (74,2924)] for k,v in [('correctRate',field),('allKnownRate',form)]}
def report():
 sample=get(HERE/'sample.json')
 meta={r['page_id']:r for r in sample}
 oracle=get(HERE/'oracle.json')
 localized=get(HERE/'localized-key.json')
 primary=[k for k in meta if k in oracle]
 assert len(primary)==127 and set(localized)=={'FG020'} and len(meta)==168
 old=collect('candidate',primary,oracle,'0.2.0')
 full=collect('release',[k for k in meta if k in oracle or k in localized],oracle|localized,'0.2.1')
 for r in full+old:
  t=meta[r['page_id']]
  assert t['employer']==r['employer'] and t['site']==r['site']
  r['listing']=t['url'];r['reserve']=t['reserve']
 ids=get(OUT/'release'/'lock.json')['baseline_ids']
 assert len(ids)==24 and set(ids)==set(get(OUT/'reference'/'lock.json')['baseline_ids'])
 assert get(OUT/'release'/'lock.json')['protocol']==get(OUT/'reference'/'lock.json')['protocol']
 assert Counter(meta[k]['site'] for k in ids)==Counter(Ashby=8,Lever=8,Greenhouse=8)
 ref=collect('reference',ids,oracle|localized,'0.1.1')
 for r in ref:
  r.update(listing=meta[r['page_id']]['url'],reserve=meta[r['page_id']]['reserve'])
 new=[r for r in full if r['page_id'] in oracle]
 extra=[r for r in full if r['page_id'] in localized]
 assert len(extra)==1
 def describe(rows):
  success=[r for r in rows if r['totals']['measured']]
  return dict(totals=stats(rows),measuredOnly=stats(success),bySite={s:stats([r for r in rows if r['site']==s]) for s in sorted({r['site'] for r in rows})},
     outcomes=Counter(r['status'] for r in rows),byKey=breakdown(rows),
     stagesMs={k:dist(sum(d.get(k,0) for d in r['timing']) for r in success) for k in ['geoMs','discoveryMs','writeMs','readbackMs']},
     strictPasses=[r['page_id'] for r in rows if r['totals']['wholeForm']])
 follow_lock=get(OUT/'followup'/'lock.json')
 assert follow_lock['source']==sources('0.2.2')
 assert follow_lock['followup_sha256']==digest(HERE/'followup.py')
 assert follow_lock['protocol']==get(OUT/'release'/'lock.json')['protocol']
 follow_ids=follow_lock['selection']
 assert sorted(follow_ids)==['FA018','FA026','FG012','FG026','FL009','FL011']
 follow=collect('followup',follow_ids,oracle,'0.2.2')
 for r in follow:r.update(listing=meta[r['page_id']]['url'],reserve=meta[r['page_id']]['reserve'])
 follow_orig=[r for r in new if r['page_id'] in follow_ids]
 safety_lock=get(OUT/'safety'/'lock.json')
 assert safety_lock['source']==sources('0.2.3')
 # The two thin wrappers recorded the common template hash and the exact selection.
 assert safety_lock['followup_sha256']==digest(HERE/'followup.py')
 assert safety_lock['protocol']==get(OUT/'release'/'lock.json')['protocol']
 safety_ids=safety_lock['selection']
 assert sorted(safety_ids)==['FA011','FA013','FG014','FG018','FG020','FG022','FL016','FL033']
 safety=collect('safety',safety_ids,oracle|localized,'0.2.3')
 for r in safety:r.update(listing=meta[r['page_id']]['url'],reserve=meta[r['page_id']]['reserve'])
 safety_orig=[r for r in full if r['page_id'] in safety_ids]
 links_lock=get(OUT/'links'/'lock.json')
 assert links_lock['source']==sources('0.2.4')
 assert links_lock['followup_sha256']==digest(HERE/'followup.py')
 assert links_lock['protocol']==get(OUT/'release'/'lock.json')['protocol']
 link_ids=links_lock['selection']
 assert link_ids==['FA036','FA043','FA044']
 links=collect('links',link_ids,oracle,'0.2.4')
 for r in links:r.update(listing=meta[r['page_id']]['url'],reserve=meta[r['page_id']]['reserve'])
 links_orig=[r for r in full if r['page_id'] in link_ids]
 study=dict(plan=get(HERE/'sources.json'),draw=Counter(t['site'] for t in sample),protocols={k:get(OUT/k/'lock.json') for k in ['candidate','release','reference']},
    linksFollowup=dict(scope='Three known prompts reviewed after controlled regression. These outcomes are separate from the broad study.',
      paired=paired(links_orig,links),rows=links,lock=links_lock),
    safetyFollowup=dict(scope='Eight previously seen forms. Includes the separately assessed French page. No substitution into main results.',
      paired=paired(safety_orig,safety),rows=safety,lock=safety_lock),
    postStudyFix=dict(scope='Six previously seen forms selected for specific regressions. No substitution in broad scores.',rows=follow,
      paired=paired(follow_orig,follow),lock=follow_lock),
    sameProtocolReference=dict(paired=paired(ref,full),reference=describe(ref),
      current=describe([r for r in full if r['page_id'] in ids]),referenceRows=ref,
      idRule='First eight per platform by SHA-256 of baseline-2027- followed by sample ID. Membership was frozen before the first candidate run.'),
    original=describe(old),release=describe(new),paired=paired(old,new),
    localized=extra,expanded=describe(full),
    primaryDraw=describe([r for r in new if not r['reserve']]),
    reserveDraw=describe([r for r in new if r['reserve']]),
    laterEmployers=describe([r for r in new if int(r['page_id'][2:])>10]),
    bootstrap95=uncertainty(new),rows=full,originalRows=old)
 return study
if __name__=='__main__':
 study=report()
 dest=OUT/'study.json'
 if '--write' in sys.argv:dest.write_text(json.dumps(study,ensure_ascii=False,indent=1)+'\n')
 else:assert get(dest)==json.loads(json.dumps(study))
 print(study['release']['totals'])
