"""Verify the integrated release using the same per-control Workday scorer."""
from verify import *
import sys
TAG='integrated-48c4a76'
def build():
    verify_lock()
    lock=read(HERE/(TAG+'.json'))
    assert lock['source']=={k:v for k,v in read(ROOT/'results/fresh/release/lock.json')['source'].items() if k.endswith('.js')}
    workday=read(OUT/'summary.json')
    public=[p for p in workday['access'] if p['status']=='guest_form']
    assert len(public)==3
    data=[guest_metrics(page,TAG) for page in public]
    assert all(row['status']!='pending' for row in data)
    observed=[row for row in data if row['status']=='ran']
    return dict(commit=lock['commit'],eligible=8*len(public),correct=sum(r['correct'] for r in observed),
        attempted=len(data),ran=len(observed),gates=len(workday['access'])-len(public),
        knownComplete=sum(r['allKnownRetained'] for r in observed),
        requiredKnown=sum(len(r['individuallyRequiredKnown']) for r in observed),
        requiredCorrect=sum(sum(r['byField'][k]=='correct' for k in r['individuallyRequiredKnown']) for r in observed),
        outsideKey=sum(r['controlsChangedOutsideKey'] for r in observed),
        verifiedVisibleSteps=sum(r['allVisibleRequiredVerified'] for r in observed),
        medianWorkerMs=statistics.median(r['workerMs'] for r in observed) if observed else None,
        endToEndRate=None,guest=data)
if __name__=='__main__':
    summary=build()
    file=OUT/'integrated-summary.json'
    if '--write' in sys.argv:file.write_text(json.dumps(summary,indent=1)+'\n')
    else:assert read(file)==summary
    print({k:v for k,v in summary.items() if k!='guest'})
