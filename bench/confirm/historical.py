"""Retrospective prompt-identity sensitivity on the earlier sealed field study."""
import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import identity_check

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BUILDS=('0.2.4','0.3.0','0.3.1')
TARGET=ROOT/'results/confirm/historical.json'
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())


def summarize(rows):
    credited=[r for r in rows if r.get('strict')]
    out=identity_check.summarize(r['strict'] for r in credited)
    out['draw']=len(rows)
    out['withheldCompletionReasons']=dict(Counter(
        reason for r in credited if r['strict']['totals']['baseEndToEnd'] and
        not r['strict']['totals']['auditedEndToEnd'] for reason in r['strict']['exclusions']))
    return out


def replay(version,root=ROOT):
    folder=root/'results/scale'
    proof=folder/'analysis'/(version+'.json')
    study=read(proof)
    blank={r['page_id']:r for r in read(folder/'preflight-resolved.json')}
    questions=read(root/'bench/scale/key.json')
    if study['developmentOnly'] or study['version']!=version or len(study['rows'])!=584 or len(questions)!=573:
        raise ValueError('Requires a locked full study')
    rows=[]
    hashes={}
    for row in study['rows']:
        pid=row['page_id']
        meta={k:row[k] for k in ('page_id','split','site','cohort')}
        if pid in questions:
            path=folder/('v'+version)/(pid+'.json')
            record=path.read_bytes()
            hashes[pid]=sha256(record).hexdigest()
            meta['strict']=identity_check.assess(blank[pid],questions[pid],json.loads(record),row)
        elif 'totals' in row or blank[pid]['status']=='application':
            raise ValueError('Missing eligible outcome')
        rows.append(meta)
    if len({r['page_id'] for r in rows})!=584:
        raise ValueError('Repeated opening')
    if sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()!=study['inputs']['trials']:
        raise ValueError('Observation changed')
    summary={}
    for k,ref in study['cohorts'].items():
        phase,_,split=k.partition('_')
        selected=[r for r in rows if phase=='pooled' or r['cohort']==phase and (not split or r['split']==split)]
        item=summary[k]=summarize(selected)
        values=item['totals']
        if any(values[a]!=ref['totals'][b] for a,b in [('baseEndToEnd','endToEnd'),('baseCorrect','correct'),
                                                      ('known','known'),('requiredKnown','requiredKnown')]):
            raise ValueError('Denominator or credit changed')
        item['bySite']={s:summarize([r for r in selected if r['site']==s])
                        for s in sorted({r['site'] for r in selected})}
    return dict(study=digest(proof),cohorts=summary,rows=rows)


def run(verify):
    if not __debug__:
        raise ValueError('Assertions required')
    out=dict(method='Retrospective sensitivity after the original study. Preserve the full denominator. '
             'Recheck the same controls, empty initial values, observed choices and requirement flags. '
             'A missing or truncated choice list can prevent corroboration even when the answer was right. '
             'No new human approval of any prefilled field. No additional website visits.',
             sources={p.relative_to(ROOT).as_posix():digest(p) for p in (
                 Path(__file__).resolve(),Path(identity_check.__file__),ROOT/'bench/scale/key.json',
                 ROOT/'results/scale/preflight-resolved.json')},
             builds={v:replay(v) for v in BUILDS})
    if not verify:
        TARGET.parent.mkdir(exist_ok=True,parents=True)
        with TARGET.open('x') as f:
            json.dump(out,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
            f.write('\n')
    if read(TARGET)!=out:
        raise ValueError('Historical identity results changed')
    for version,data in out['builds'].items():
        print(version,data['cohorts']['pooled']['totals'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    run(p.parse_args().verify)
