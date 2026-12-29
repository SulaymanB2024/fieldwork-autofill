"""Fixed workload and strict outcome checks for Next required."""
import hashlib
import json
from pathlib import Path
from statistics import median
from math import ceil
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASELINE='0.3.1'
REPEATS=6
SCENARIOS=[
    # slug, already answered prefix, total prompts, change after fill, expected focused element
    ('first',0,6,'none','q0'),
    ('two',2,6,'none','q2'),
    ('six',6,9,'none','q6'),
    ('twelve',12,16,'none','q12'),
    ('long',24,28,'none','q24'),
    ('finished',12,12,'none',''),
    ('invalid',10,12,'invalid','q4'),
    ('changed-label',5,9,'label',''),
    ('removed',5,9,'removed',''),
    ('late-insert',6,9,'insert','q6'),
    ('confirmed-no',3,6,'negative','q3'),
    ('different-value',2,5,'edit','q2'),
]
CLOCK='Panel click to notification mutation in the extension page, milliseconds'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def schedule(count=REPEATS):
    assert count>0 and count%2==0
    for i in range(count):
        for j in range(len(SCENARIOS)):
            slug=SCENARIOS[(j+5*i)%len(SCENARIOS)][0]
            # Alternate which build goes first within each identical scenario.
            first=(i+next(k for k,s in enumerate(SCENARIOS) if s[0]==slug))%2
            yield i,slug,[first,1-first]


def check(row):
    name,prefix,total,change,target=next(s for s in SCENARIOS if s[0]==row['case'])
    expected='changed' if change in ('label','removed') else 'empty' if not target else 'focused'
    return (
        row['message']==expected and row['active']==target and row['valuesStable'] is True
        and (not target or row.get('text')=='Project detail '+target[1:])
        and row['focused']==([target] if target else [])
        and row['writes']==0 and row['submitSignals']==0 and row['offline'] is True
        and row['required']==total and row['prefix']==prefix and row['invocations']==1
        and type(row['ms']) in (int,float) and 0<=row['ms']<60000
    )


def timing(values):
    ordered=sorted(values)
    return dict(n=len(values),median=round(median(values),3),p95=ordered[ceil(.95*len(values))-1],
                total=round(sum(values),3))


def summarize(report):
    if not __debug__:
        raise ValueError('Normal Python assertions are required')
    assert report['clock']==CLOCK and report['offline'] is True
    assert len(set(b['browser'] for b in report['builds']))==1
    assert len(report['builds'])==2 and report['builds'][0]['version']==BASELINE
    assert report['runner']==digest(HERE/'browser.py') and report['rubric']==digest(Path(__file__))
    specs=report['pairs']
    expected=list(schedule(report['repeats']))
    assert len(specs)==len(expected)
    for item,(rep,slug,order) in zip(specs,expected,strict=True):
        assert (item['repeat'],item['case'],item['order'])==(rep,slug,order)
        assert [r['build'] for r in item['rows']]==order
        assert all(r['case']==slug and r['passed']==check(r) for r in item['rows'])
    def combine(pairs):
        common=[p for p in pairs if all(r['passed'] for r in p['rows'])]
        clock=[[next(r['ms'] for r in p['rows'] if r['build']==i) for p in common] for i in (0,1)]
        count=[sum(r['passed'] for p in pairs for r in p['rows'] if r['build']==i) for i in (0,1)]
        result=dict(pairs=len(pairs),passed=count,common=len(common))
        if common:
            delta=[b-a for a,b in zip(*clock,strict=True)]
            result.update(baselineMs=timing(clock[0]),candidateMs=timing(clock[1]),changeMs=timing(delta),
                          faster=sum(x<0 for x in delta),slower=sum(x>0 for x in delta))
        return result
    return dict(all=combine(specs),byCase={k:combine([p for p in specs if p['case']==k]) for k,*_ in SCENARIOS})


def verify(path):
    report=json.loads(path.read_text())
    assert report['repeats']==REPEATS and summarize(report)==report['summary']
    assert report['builds'][0]['archive']==digest(ROOT/'versions'/(BASELINE+'.zip'))
    assert report['builds'][0]['sources']!=report['builds'][1]['sources']
    for build in report['builds']:
        archive=ROOT/'versions'/(build['version']+'.zip')
        if archive.is_file():
            with ZipFile(archive) as z:
                expected={k[10:]:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist()
                          if k.startswith('extension/') and not k.endswith('/')}
                if build['archive']:
                    assert build['archive']==digest(archive)
        else:
            ext=ROOT/'extension'
            expected={p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}
        assert expected==build['sources']
    return report['summary']


if __name__=='__main__':
    import sys
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
