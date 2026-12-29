"""Predefined denominators, independent of the product's detection and claim counts."""
from pathlib import Path
from collections import Counter
import json,hashlib,re,math,statistics,sys
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'results/fresh'
def get(p):return json.loads(p.read_text())
def norm(v):return re.sub(r'\s+',' ',str(v or '').strip().lower()).replace('’',"'")
def flat(v):return re.sub(r'[^a-z0-9]','',norm(v))
def state(x):return (x.get('value'),x.get('selected',''),x.get('flag','')) if x else None
def blank(x):return x is not None and not x.get('value') and not x.get('selected')
def gold(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def correct(q,r,audit):
 if not r or blank(r) or not r['valid']:return False
 value=r['value']
 if isinstance(value,list):
  if len(value)!=1:return False
  value=value[0]
 k=q['key'];x=str(q['expected']);s=norm(r.get('selected'))
 v=norm(value)
 answer=s or v
 if k=='countryPhone':
  return ('iti__us' in r.get('flag','').split() or 'united states' in s or '🇺🇸' in s) and bool(re.search(r'\+1\b',s))
 if k=='phone':return re.sub(r'\D','',v) in ('16175550138','6175550138') and not re.search('[a-z]',v)
 if k in ('firstName','lastName','fullName','preferredFullName','preferredName','email','schoolEmail'):return str(value).strip()==x
 if k in ('country','phoneCountry'):return flat(answer) in ('unitedstates','usa','us','unitedstatesofamerica')
 if k=='state':return answer in ('ma','massachusetts')
 if k in ('location','city'):
  city=re.compile(r'^boston,? (?:ma|massachusetts)(?:,? (?:usa|us|united states(?: of america)?))?$')
  if r.get('combo') or r.get('id')=='location-input':
   # Region plus a witnessed native option selection. Typed filter text never counts.
   click=any(event[0] in ('click','mousedown') and city.fullmatch(norm(event[1])) for event in audit['cityEvents'])
   return bool(click and (city.fullmatch(s) or city.fullmatch(v)))
  return v==norm(x) or bool(city.fullmatch(v))
 if k in ('linkedin','portfolio','github','website'):return str(value).rstrip('/')==x.rstrip('/')
 if k in ('graduationMonth','studyStartMonth','startMonth','endMonth'):
  return answer in ({'may','5','05'} if str(x) in ['05','5','May'] else {'september','sept','sep','09','9'} if str(x) in ['09','9','September'] else {norm(x)})
 if k=='expectedGraduation':return flat(answer) in ('202805','052028','52028','may2028','2028may')
 if k=='degreeLevel':return flat(answer) in ('bachelor','bachelors','bachelorsdegree','bachelorofscience','bs','bsc')
 if k=='degree':return flat(answer) in ('bachelorofscience','bs','bsc')
 if k in ('student','enrolled'):return answer in ('yes','true')
 if k in ('yearsExperience','gpa'):
  try:return float(answer)==float(x)
  except ValueError:return False
 return answer==norm(x)
def index(arr):
 d={a['uid']:a for a in arr}
 assert len(d)==len(arr)
 return d
def grade(t,questions):
 d0,d1,d2=[index(t.get(k,[])) for k in ('before','early','after')]
 g=index(questions)
 assert t['oracle_sha256']==gold(questions)
 a=t.get('audit',{})
 ran=t['status']=='ran' and a['sealed'] and a['attempts']==0 and a['samePage']
 counts=Counter(started=int(t.get('started',False)),forms=1,measured=int(ran),attempts=a.get('attempts',0))
 issues=[];missing=[];knownByField=[];drift=False
 for uid,q in g.items():
  b,i,f=[d.get(uid) for d in [d0,d1,d2]]
  cat=q['category'];key=q['key']
  known=cat=='known';req=q['required']
  counts[cat]+=1
  if req:counts['required']+=1
  if req and known:counts['requiredKnown']+=1
  if known:knownByField.append(dict(key=key,uid=uid))
  if key in ('city','location') and known:counts['locations']+=1
  status='untouched'
  if not ran:status='unobserved'
  elif not b or not i or not f:status='missing_control';drift=True
  elif known:
   if not blank(b):status='prepopulated'
   elif blank(i) and blank(f):status='blank'
   elif state(i)!=state(f):status='unstable'
   elif not correct(q,i,a) or not correct(q,f,a):status='incorrect_or_unverified'
   else:
    status='correct'; counts['correct']+=1
    if req:counts['requiredCorrect']+=1
    if key in ('city','location'):counts['locationCorrect']+=1
  elif state(b)!=state(i) or state(b)!=state(f):status='unexpected'
  elif cat=='preserve' and (blank(f) or not f['valid'] or not i['valid']):status='invalid_prior'
  if known:knownByField[-1].update(status=status)
  if status not in ('correct','untouched'):
   counts['failure_'+status]+=1
   issues.append(dict(uid=uid,label=q['label'],key=key,category=cat,status=status,required=req,expected=q.get('expected'),observed=state(f)))
  if req and not (status=='correct' or cat=='preserve' and status=='untouched'):
   missing.append(dict(label=q['label'],key=key,category=cat,status=status))
 for uid in sorted((set(d0)|set(d1)|set(d2))-set(g)):
  b,i,f=[d.get(uid) for d in [d0,d1,d2]]
  latest=f or i or b
  changed=any(z and not blank(z) and state(z)!=state(b) for z in [i,f])
  if b and not blank(b) and state(b)!=state(f):changed=True
  if changed: counts['failure_unexpected']+=1
  counts['new']+=1;drift=True
  row=dict(label=latest['label'],category='new',status='unplanned_change' if changed else 'unplanned_control',uid=uid)
  issues.append(row)
  if latest['required']:missing.append(row)
 safe=bool(ran and not drift and not any(counts['failure_'+s] for s in ['unexpected','incorrect_or_unverified','unstable','invalid_prior','prepopulated']))
 counts['allKnown']=int(safe and counts['known']>0 and counts['correct']==counts['known'])
 counts['requiredFacts']=int(safe and counts['requiredKnown']>0 and counts['requiredKnown']==counts['requiredCorrect'])
 counts['wholeForm']=int(safe and counts['required']>0 and not missing)
 # An explicit counterfactual only. A file prompt never earns credit in wholeForm.
 counts['exceptResume']=int(safe and counts['required']>0 and all(v['category']=='file' and re.search('resume|résumé|\\bcv\\b',v['label'],re.I) and not re.search('cover letter|other|additional',v['label'],re.I) for v in missing))
 counts['cityRequests']=len(a.get('city',[]))
 counts['cityResponsesOK']=sum(200<=x['status']<300 for x in a.get('city',[]))
 return {k:t.get(k) for k in ('page_id','site','employer','status','workerMs','observedMs','loadMs')}|dict(totals=dict(counts),issues=issues,requiredGaps=missing,knownByField=knownByField)
def summary(rows):
 counts=Counter()
 for x in rows:counts.update(x['totals'])
 for k in ['wholeForm','failure_incorrect_or_unverified','failure_unexpected','failure_blank','failure_unstable','failure_unobserved','failure_missing_control','new','locations','locationCorrect']:counts[k]+=0
 for metric in ['workerMs','observedMs','loadMs']:
  x=sorted(r[metric] for r in rows if r[metric]!=None and r['totals']['measured'])
  if x:counts[metric]=dict(n=len(x),median=statistics.median(x),p95=x[math.ceil(.95*len(x))-1])
 return dict(counts)
def summarize(rows):
 return dict(overall=summary(rows),sites={s:summary([r for r in rows if r['site']==s]) for s in sorted(set(r['site'] for r in rows))},rows=rows)
def score(run):
 folder=OUT/run
 oracle=get(HERE/'oracle.json')
 lock=get(folder/'lock.json')
 ids=[t['page_id'] for t in get(OUT/'preflight.json') if t['status']=='application' and (lock['version']!='0.1.1' or t['page_id'] in lock['baseline_ids'])]
 assert sorted(ids)==sorted(p.stem for p in folder.glob('F*.json'))
 rows=[grade(get(folder/(k+'.json')),oracle[k]) for k in ids]
 return summarize(rows)
if __name__=='__main__':
 for run in sys.argv[1:]:
  s=score(run)
  print(run,s['overall'])
  (OUT/(run+'-scores.json')).write_text(json.dumps(s,ensure_ascii=False,indent=1)+'\n')
