"""Attribute observed cold worker waits by instrumented phase, without estimating human costs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parents[2]
FOLDER=ROOT/'results/scale'
VERSIONS=('0.2.4','0.3.0','0.3.1')
PHASES=('discoveryMs','writeMs','geoMs','readbackMs')
CLOCKS=('workerMs','engineMs','driverAndTabMs','otherEngineMs')+PHASES
LIMITS=(500,1000,2000,5000,10000)
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())


def need(ok,message):
    if not ok:
        raise ValueError(message)


def describe(series):
    xs=sorted(series)
    if not xs:
        return {'n':0}
    return dict(n=len(xs),sum=sum(xs),mean=round(sum(xs)/len(xs),2),median=median(xs),
                p90=xs[math.ceil(.90*len(xs))-1],p95=xs[math.ceil(.95*len(xs))-1],max=xs[-1])


def inventory(grade,raw):
    item={k:grade[k] for k in ('page_id','site','cohort','split','status')}
    if raw is None:
        need('totals' not in grade,'Missing eligible trial')
        return item
    t=grade['totals']
    need(item['page_id']==raw['page_id'] and item['site']==raw['site'] and
         item['status']==raw['status'] and bool(t['started'])==bool(raw.get('started')),'Trial mismatch')
    audit=raw.get('audit',{})
    family=('+'.join(k for k,a in [('city','allowedCities'),('education','allowedEducation')]
                     if audit.get(a)) or 'neither')
    item.update(started=bool(t['started']),measured=bool(t['measured']),requests=family)
    if 'workerMs' in raw:
        need(item['started'] and type(raw['workerMs']) is int and raw['workerMs']>=0,'Impossible worker time')
        item.update(workerMs=raw['workerMs'])
    if not item['measured']:
        return item
    need(item['status']=='ran' and 'workerMs' in item,'Invalid measurement')
    stages=raw.get('diagnostic',{}).get('stages',[])
    item['frames']=len(stages)
    if len(stages)!=1:
        return item
    engine=raw['diagnostic']['engineMs']
    stage=stages[0]
    need(type(engine) is int and engine>=0 and all(type(stage[k]) is int and stage[k]>=0 for k in PHASES),
         'Malformed instrumentation')
    # Keep signed residuals, including rounding noise. Clock domains can
    # differ. A large negative residual invalidates attribution, never a trial.
    residual=engine-sum(stage[k] for k in PHASES)
    driver=item['workerMs']-engine
    item['coherent']=bool(residual>=-5 and driver>=-5)
    item['engineMs']=engine
    if item['coherent']:
        item.update({k:stage[k] for k in PHASES})
        item.update(driverAndTabMs=driver,otherEngineMs=residual)
    return item


def summary(rows):
    started=[r for r in rows if r.get('started')]
    valid=[r for r in started if r['measured']]
    paired=[r for r in valid if r.get('coherent')]
    phases={k:describe([r[k] for r in paired]) for k in CLOCKS}
    if paired:
        need(phases['workerMs']['sum']==sum(phases[k]['sum'] for k in CLOCKS[2:]),'Lost time')
    return dict(draw=len(rows),accessible=sum('started' in r for r in rows),started=len(started),
        measured=len(valid),status=dict(Counter(r['status'] for r in rows)),
        startedMissingClock=sum('workerMs' not in r for r in started),
        allObservedStartsMs=describe([r['workerMs'] for r in started if 'workerMs' in r]),
        measuredWorkerMs=describe([r['workerMs'] for r in valid]),
        atMostMs={str(t):sum(r['workerMs']<=t for r in valid) for t in LIMITS},
        unavailablePhases=sum(r['frames']!=1 for r in valid),
        inconsistentClocks=sum(r.get('coherent') is False for r in valid),singleFrame=phases)


def detail(rows):
    strata=sorted({r['requests'] for r in rows if 'requests' in r})
    return summary(rows)|dict(byRequests={k:summary([r for r in rows if r.get('requests')==k]) for k in strata})


def report(version):
    source=FOLDER/'analysis'/(version+'.json')
    data=read(source)
    need(data['version']==version and not data['developmentOnly'],'Incomplete version')
    rows=[]
    hashes={}
    for grade in data['rows']:
        raw=None
        if 'totals' in grade:
            pid=grade['page_id']
            b=(FOLDER/('v'+version)/(pid+'.json')).read_bytes()
            hashes[pid]=sha256(b).hexdigest()
            raw=json.loads(b)
        rows.append(inventory(grade,raw))
    need(len({r['page_id'] for r in rows})==len(rows)==584 and len(hashes)==573 and
         sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()==data['inputs']['trials'],'Trial digest mismatch')
    cohorts={}
    for k,ref in data['cohorts'].items():
        main,_,split=k.partition('_')
        selected=[r for r in rows if main=='pooled' or r['cohort']==main and (not split or r['split']==split)]
        d=cohorts[k]=detail(selected)
        d['bySite']={s:detail([r for r in selected if r['site']==s]) for s in sorted({r['site'] for r in selected})}
        need((d['draw'],d['accessible'],d['measured'])==(ref['draw'],ref['accessible'],ref['totals']['measured']),
             'Study denominator drift')
    return dict(version=version,study=digest(source),analysis=digest(Path(__file__)),archive=data['inputs']['archive'],
        cohorts=cohorts,rows=rows,
        method='Cold service worker invocation to return. Excludes site load, preview, additional observer waits '
        'and separate file operations. The click study is the speed comparison. Timings here are descriptive. '
        'At-most counts require a valid observed run. Divide by all accessible openings for an operational rate.',
        phases='One timed frame only. Discovery covers initial inventory. Write covers non-city inputs, including '
        'school menus. Geo covers city and location widgets. Readback includes only the waits instrumented '
        'by this build. In 0.2.4 the final wait is mostly outside the readback clock. The other engine residual '
        'also includes injection, validation, intermediate work and rounding. Driver and tab residual is observed '
        'wall time minus in-browser time. Request strata are observed traffic, not causal latency effects.')


def main(version,verify):
    out=report(version)
    path=ROOT/'results/value'/('stage-time-'+version+'.json')
    if not verify:
        with path.open('x') as f:
            json.dump(out,f,sort_keys=True,separators=(',',':'))
            f.write('\n')
    need(read(path)==out,'Unexpected summary')
    pooled=out['cohorts']['pooled']
    print(version,pooled['measuredWorkerMs'],pooled['atMostMs'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('version',choices=VERSIONS)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    a=p.parse_args()
    main(a.version,a.verify)
