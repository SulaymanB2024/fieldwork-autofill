"""Verify denominator and scoring invariants, including missed, unsafe and delayed outcomes."""
from copy import deepcopy
from score import ORACLE, grade, summarize
from run import stamp, protocol, HERE, RESULT, json, split, PANEL
import sys
def test():
 assert {t['employer'] for t in PANEL if split(t)=='development'}.isdisjoint({t['employer'] for t in PANEL if split(t)=='holdout'})
 assert sorted(t['page_id'] for t in PANEL if split(t)!='blocked-cohort')==sorted(ORACLE)
 assert sum(q['category']=='known' for qs in ORACLE.values() for q in qs)==134
 assert sum(q['category']=='preserve' for qs in ORACLE.values() for q in qs)==6
 assert sum(q['category']=='essay' for qs in ORACLE.values() for q in qs)==16
 qs=ORACLE['A01']
 r={'page_id':'A01','status':'ran','before':[dict(label=q['label'],id=q['id'],valid=True,value='',type='text') for q in qs]}
 r['after']=[x|dict(value=q['expected']) for x,q in zip(r['before'],qs)]
 r['early']=deepcopy(r['after'])
 assert grade(r)['totals']['safeKnownComplete']
 for k in ('before','early','after'):
  d=deepcopy(r);d[k].pop()
  g=grade(d)['totals']
  assert g['known']==4 and g['retained']==3 and not g['safeKnownComplete']
 d=deepcopy(r);d['after'].append(dict(id='new',label='Consent',type='checkbox',value='yes',valid=True))
 assert grade(d)['totals']['unexpectedChanges']==1 and not grade(d)['totals']['safeKnownComplete']
 d=dict(r,status='timeout',diagnostic={'claims':[{'status':'filled'}]*99})
 assert grade(d)['totals'].get('retained',0)==0
 d=deepcopy(r);d['early'][0]['valid']=False
 assert grade(d)['totals']['retained']==3
 d=deepcopy(r);d['after'][0]['value']='false positive'
 assert grade(d)['totals']['retained']==3
 print('PASS fixed cohorts, denied credit for missing, unstable, invalid and timed-out answers, unexpected writes')
def verify():
 data=json.load(open(RESULT/'release.json'))
 assert data['protocol']==protocol()==json.load(open(HERE/'seal.json'))
 assert data['consistent'] and data['extension']==stamp()
 assert sorted(data['scheduled'])==sorted(ORACLE)
 for r in data['records']:
  if r.get('started'):
   assert r['network']['sealed'] and not r['network']['newWebResponses'] and not r['submitAttempts'] and r['network']['stillOffline']
 assert json.loads(json.dumps(summarize([data])))==json.load(open(RESULT/'release-scores.json'))
 print('PASS source hashes, locked denominator, network isolation, no post-seal submission attempts and recomputed scores')
if __name__=='__main__':
 test()
 if '--release' in sys.argv:verify()
