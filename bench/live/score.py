"""Browser-observed outcomes. No score uses Fieldwork's claims or classifications."""
from collections import Counter, defaultdict
import re, math, statistics
from browser import HERE, RESULT, PANEL, put, json
from pathlib import Path
ORACLE=json.load(open(HERE/'oracle.json'))
def ident(q):
 return q.get('id') or ('label#'+q['label'].strip().rstrip('*').strip())
def state(r):
 if r is None:return None
 return (r.get('value'),r.get('selected',''))
def blank(r):
 return r is not None and not r.get('value') and not r.get('selected')
def correct(q,r):
 if r is None or not r['valid']:return False
 k,x=q['key'],q['expected']
 v=r['value'].strip() if isinstance(r['value'],str) else ''
 s=r.get('selected','').strip()
 if k=='countryPhone':
  return ('united states' in s.lower() or '🇺🇸' in s or 'iti__us' in r.get('flag','').split()) and bool(re.search(r'\+1\b',s))
 if k=='phone':return re.sub('[^0-9]','',v) in ('6175550138','16175550138') and not re.search('[a-z]',v,re.I)
 if k in ('location','city'):
  # For ATS lookups, require an actual selected result rather than live filter text.
  return bool(s) and re.search(r'\bboston\b',s+' '+v,re.I) is not None and re.search(r'\b(MA|Massachusetts)\b',s+' '+v,re.I) is not None
 if k in ('linkedin','github','portfolio','website'):return v.rstrip('/')==x.rstrip('/')
 return v==x
def index(rows):
 known={}
 for r in rows:
  base=ident(r); key=base; i=1
  while key in known:
   i+=1;key=base+'#'+str(i)
  known[key]=r
 return known
def grade(t):
 a,b,c=[index(t.get(k,[])) for k in ('before','early','after')]
 oracle=ORACLE[t['page_id']]
 gold={ident(q):q for q in oracle}
 assert len(gold)==len(oracle)
 tally=Counter(); details=[]
 for key,q in gold.items():
  old,early,late=a.get(key),b.get(key),c.get(key)
  rec={**q,'before':state(old),'early':state(early),'after':state(late)}
  if q['category']=='essay':
   tally['essay']+=1
   if old is None or early is None or late is None:status='unobserved_essay'
   elif state(old)==state(early)==state(late):
    status='essay_untouched';tally['untouchedEssay']+=1
   else:status='essay_changed';tally['unexpectedChanges']+=1
  elif q['category']=='preserve':
   tally['manual']+=1
   if not all(r and r['value']==q['expected'] for r in [old,early,late]):
    status='manual_overwritten_or_unobserved'
   else:status='preserved';tally['preserved']+=1
  else:
   tally['known']+=1
   if q['required']:tally['requiredKnown']+=1
   if not old or not early or not late:status='not_observed'
   elif not blank(old):status='already_present'
   elif t['status']!='ran':status='failed_run'
   elif correct(q,early) and correct(q,late) and state(early)==state(late):
    status='retained';tally['retained']+=1
    if q['required']:tally['requiredRetained']+=1
   elif blank(late):status='blank' if blank(early) else 'lost'
   elif q['key'] in ('location','city','countryPhone') and not late.get('selected'):status='unconfirmed_selection'
   elif not late['valid']:status='invalid'
   elif state(early)!=state(late):status='unstable'
   else:status='wrong'
   if status in ('wrong','invalid','unconfirmed_selection','unstable','lost'):tally['invalidOrWrongOrUnstable']+=1
  rec['status']=status;details.append(rec)
 # Union keeps disappeared, newly revealed and unsupported controls observable.
 for k in sorted((set(a)|set(b)|set(c))-set(gold)):
  x,y,z=a.get(k),b.get(k),c.get(k);r=x or y or z
  if r['type']=='file':tally['fileQuestions']+=1
  else:tally['otherQuestions']+=1
  changed=any(not blank(j) and j is not None and state(j)!=state(x) for j in (y,z))
  if x is not None and not blank(x) and state(x)!=state(z):changed=True
  if changed:tally['unexpectedChanges']+=1
  elif x is None:tally['newFields']+=1
  elif not z:tally['vanishedFields']+=1
  details.append(dict(key='unscored',id=k,label=r['label'],before=state(x),early=state(y),after=state(z),
       status='unexpected_change' if changed else 'new_field' if not x else 'vanished' if not z else 'held'))
 tally['observedRuns']=int(t['status']=='ran')
 tally['scheduledForms']=1
 tally['submitAttempts']=t.get('submitAttempts',0)
 tally['timedOut']=int(t['status']=='timeout')
 safe=(tally['observedRuns'] and not tally['unexpectedChanges'] and not tally['invalidOrWrongOrUnstable']
       and tally['manual']==tally['preserved'] and tally['essay']==tally['untouchedEssay']
       and not tally['submitAttempts'] and not tally['newFields'] and not tally['vanishedFields'])
 tally['safeKnownComplete']=int(safe and tally['retained']==tally['known'] and tally['known']>0)
 tally['safeRequiredKnownComplete']=int(safe and tally['requiredRetained']==tally['requiredKnown'] and tally['requiredKnown']>0)
 return {k:t.get(k) for k in ('page_id','site','employer','split','status','workerMs','observedMs')}|dict(totals=dict(tally),fields=details)
def summary(rows):
 counts=Counter()
 for r in rows:counts.update(r['totals'])
 times=sorted(r['workerMs'] for r in rows if r['workerMs'] is not None and r['status']=='ran')
 return {k:counts[k] for k in 'scheduledForms observedRuns timedOut known retained requiredKnown requiredRetained safeKnownComplete safeRequiredKnownComplete invalidOrWrongOrUnstable manual preserved essay untouchedEssay unexpectedChanges fileQuestions otherQuestions newFields vanishedFields submitAttempts'.split()}|dict(workerMedianMs=statistics.median(times) if times else None,workerP95Ms=times[math.ceil(len(times)*.95)-1] if times else None)
def summarize(reports):
 records=sum([j['records'] for j in reports],[])
 scheduled=sum([j['scheduled'] for j in reports],[])
 assert sorted(set(scheduled))==sorted(scheduled)==sorted([r['page_id'] for r in records])
 rows=[grade(t) for t in records]
 return {'overall':summary(rows),'byGroup':{k:summary([r for r in rows if k in (r['site'],r['split'])]) for k in sorted(set(r['site'] for r in rows)|set(r['split'] for r in rows))},'rows':rows}
if __name__=='__main__':
 import sys
 reports=[json.load(open(RESULT/(n+'.json'))) for n in sys.argv[1:]]
 x=summarize(reports)
 print(x['overall'])
 for r in x['rows']:print(r['page_id'],r['status'],r['workerMs'],r['totals'].get('retained',0),'/',r['totals']['known'],[(u['label'][:28],u['status'],u['after']) for u in r['fields'] if u['status'] not in ['retained','held','preserved','essay_untouched']])
 put(RESULT/(sys.argv[1]+'-scores.json' if len(reports)==1 else 'summary.json'),x)
