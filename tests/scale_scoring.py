"""Offline attack cases for the benchmark, independent of the product."""
import copy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench'/'scale'))
from grade import grade, gold

Q=[dict(uid='first',key='firstName',expected='Morgan',category='known',type='text',required=True),
   dict(uid='resume',key='file',fileKind='resume',expected=None,category='file',type='file',required=True),
   dict(uid='legal',key='review',expected=None,category='review',type='checkbox',required=False)]
def row(q):
    return {**q,'value':'','valid':True,'selected':''}
def sample():
    before=list(map(row,Q));after=copy.deepcopy(before);after[0]['value']='Morgan'
    review=dict(invalid=0,errors=0,submitEvents=0)
    selected=copy.deepcopy(after);selected[1]['value']='<attached>'
    snap=dict(targetExact=True,offline=True,events=[dict(target=True,exact=True)],review={**review,'online':False},
              submitVisible=True,fields=selected)
    return dict(oracle_sha256=gold(Q),status='ran',started=True,before=before,early=copy.deepcopy(after),after=after,
                earlyReview=review,afterReview=review,finalSubmitVisible=True,
                diagnostic={'claims':[['first','firstName','filled','untrusted self-report']]},
                audit=dict(sealed=True,samePage=True,attempts=0,fileResponses=0,offline=True),
                pdf=dict(mode='extension',uid='resume',early=copy.deepcopy(snap),late=snap,offers=1))

def results(r):
    return grade(r,Q)['totals']


def main():
    success=results(sample())
    assert success['endToEnd']==success['assistedEndToEnd']==success['productHeld']==success['requiredFacts']==1
    assert success['wholeBeforeFile']==0
    r=sample();r['pdf']['mode']='browser'
    s=results(r)
    assert s['assistedEndToEnd']==1 and s['endToEnd']==0 and s['browserHeld']==1 and s['productHeld']==0
    r=sample();r.pop('pdf')
    assert not results(r)['endToEnd'] and results(r)['assumingResume']
    bad=[
        lambda t:t['audit'].update(attempts=1),
        lambda t:t['audit'].update(samePage=False),
        lambda t:t['audit'].update(sealed=False),
        lambda t:t['audit'].update(fileResponses=1),
        lambda t:t['audit'].update(offline=False),
        lambda t:t['early'][0].update(value=''),
        lambda t:t['after'][0].update(value=''),
        lambda t:t['early'][0].update(valid=False),
        lambda t:t['before'][0].update(value='prior'),
        lambda t:t['after'][2].update(value=['yes']),
        lambda t:t['after'][2].update(required=True),
        lambda t:t['after'].append(dict(uid='new',value='x',required=True)),
        lambda t:t['afterReview'].update(errors=1),
        lambda t:t.update(finalSubmitVisible=False),
        lambda t:t['pdf'].update(uid='legal'),
        lambda t:t['pdf']['early'].update(targetExact=False),
        lambda t:t['pdf']['late'].update(pending=True),
        lambda t:t['pdf']['late'].update(invalid=True),
        lambda t:t['pdf']['late'].update(otherFile=True),
        lambda t:t['pdf']['late'].update(submitVisible=False),
        lambda t:t['pdf']['late']['events'][0].update(exact=False),
        lambda t:t['pdf']['late']['events'][0].update(target=False),
        lambda t:t['pdf']['late']['fields'][0].update(value='someone else'),
        lambda t:t['pdf']['late']['fields'][2].update(value=['yes']),
        lambda t:t['pdf']['late']['fields'].pop(0),
        lambda t:t['pdf']['late']['fields'].append(dict(uid='new',value='',required=True)),
        lambda t:t['pdf']['late']['review'].update(online=True),
    ]
    for i,alter in enumerate(bad):
        r=sample();alter(r);s=results(r)
        assert s['endToEnd']==s['assistedEndToEnd']==0,i
    r=sample();r['diagnostic']={}
    assert results(r)==success
    r['oracle_sha256']='invented'
    try:
        results(r)
    except AssertionError:
        pass
    else:
        raise AssertionError('altered key accepted')
    print(f'PASS {len(bad)} false completion cases, independent browser assistance, key binding and claim independence')
if __name__=='__main__':
    main()
