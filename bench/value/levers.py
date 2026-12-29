"""Single changes to the cost model with signed gains. No trial is rescored."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from opportunities import (CURRENT, ROOT, STUDIES, DEST, OLD, NEW, VERSIONS, digest_file,
                           read, emit, require, groups, dist, by_site)
from study import OUT, frozen
from grade import blank, index
from bench.time_saved import model

TIME={OLD:ROOT/'results/time_saved/scale.json',NEW:ROOT/'results/time_saved/scale.json',
      CURRENT:ROOT/'results/recheck/student-time.json'}
MECHANICS={
    'workerQuarter':'25% shorter observed action, retaining shared menu time as a lower bound',
    'workerHalf':'50% shorter observed action, retaining shared menu time as a lower bound',
    'workerLimit':'All observed action time above shared menu time removed',
    'scanHalf':'50% shorter preview. This scan is the assumed platform median',
    'fileHalf':'50% shorter observed extension attachment',
    'oneClick':'The cost of one aimed panel click on every start, as a unit of comparison',
    'combineFile':'Combine separate attachment only under the existing optimistic eligibility rule',
    'review100':'100 ms less checking effort per output with review still required',
    'removeRepair':'Zero existing diagnosis and correction work with the same remaining typing',
    'blankRequired':'Resolve eligible, consistently blank required facts at zero extra latency. Check every new output',
}

def changes(row,name):
    """Keep UI costs and missing-time penalties, cap savings at the relevant clock."""
    scenario=row['scenarios'][name]
    times=row['times']
    click=model.SCENARIOS[name].clickMs
    worker=times['observedWorkerMs'] or 0
    file=times['observedFileMs'] or 0
    available=worker-scenario['sharedMenuMs']
    require(available>=0 and times['fileMs']>=file and times['workerMs']>=worker,'Invalid clock')
    gains=dict(workerQuarter=min(worker/4,available),workerHalf=min(worker/2,available),
               workerLimit=available,scanHalf=times['scanMs']/2,fileHalf=file/2,
               oneClick=click*int(row['panelClicks']>0),
               combineFile=scenario['sensitivity']['combinedIfAvailable']-scenario['netMs'],
               review100=100*row['counts']['outputs'],removeRepair=scenario['repairMs'])
    require(gains['combineFile'] in (0,click) and gains['oneClick']<=scenario['panelInputMs']
            and gains['review100']<=scenario['reviewMs'],'Invalid motion charge')
    return gains


def added_facts(fields,credited,empty,c,name):
    """Recompute the manual bundle as a whole. Even a valid optional output can cost time."""
    rate=model.SCENARIOS[name]
    def manual(answered):
        rest=[q for q in fields if q['uid'] not in answered]
        return model._cost(*model._inputs(rest,c['chooser'] and not c['fileCredit'],name),rate)
    require(not empty&credited and empty<={q['uid'] for q in fields},'Ineligible field credit')
    return manual(credited)-manual(credited|empty)-len(empty)*rate.reviewMs


def open_facts(raw,graded,fields,c):
    if not graded['totals']['measured'] or not fields:
        return []
    snapshots=[index(raw[k]) for k in ('early','after')]
    if c['fileAttempt']:
        pdf=raw.get('pdf',{})
        if not all('fields' in pdf.get(k,{}) for k in ('early','late')):
            return []
        snapshots.extend(index(pdf[k]['fields']) for k in ('early','late'))
    holes={q['uid'] for q in graded['knownByField'] if q['required'] and q['status']=='blank'}
    return [q for q in fields if q['uid'] in holes and all(
            (v:=s.get(q['uid'])) and blank(v) and v['type']==q['type'] and
            v['required'] and not v.get('locked') and bool(v.get('combo'))==bool(q.get('combo'))
            for s in snapshots)]


def page(version,graded,cost,questions):
    require(graded['page_id']==cost['page_id'],'Wrong cost row')
    pid=graded['page_id']
    row={k:graded[k] for k in ('page_id','site','cohort','split')}
    if not cost['accessible']:
        require('totals' not in graded and pid not in questions,'Missing performance evidence')
        return row|dict(accessible=False)
    raw=read(OUT/('v'+version)/(pid+'.json'))
    replay=model.estimate(graded,raw,questions[pid],cost['times']['scanMs'],bundled_pdf=version!=OLD)
    require(all(cost[k]==v for k,v in replay.items()),'Cost model replay failed '+pid)
    fields,credited,c=model._inspect(graded,raw,questions[pid],version!=OLD)
    empty=open_facts(raw,graded,fields,c)
    gains={}
    for name in model.SCENARIOS:
        common=changes(cost,name)
        common['blankRequired']=added_facts(fields,credited,{q['uid'] for q in empty},c,name)
        require(common.keys()==MECHANICS.keys(),'Missing scenario')
        per_key={key:added_facts(fields,credited,{q['uid'] for q in empty if q['key']==key},c,name)
                 for key in sorted({q['key'] for q in empty})}
        baseline=cost['scenarios'][name]
        require(max(common.values())<=baseline['assistedMs'],'Counterfactual exceeded assisted time')
        gains[name]=dict(netMs=baseline['netMs'],gainMs=common,byMissingFact=per_key)
    return row|dict(accessible=True,started=cost['started'],measured=cost['measured'],
                    eligible=dict(Counter(q['key'] for q in empty)),strategy=gains)


def summarize(batch):
    group=[r for r in batch if r['accessible']]
    out=dict(draw=len(batch),accessible=len(group),started=sum(r['started'] for r in group),
             measured=sum(r['measured'] for r in group),eligibleFields=dict(sum(
                 (Counter(r['eligible']) for r in group),Counter())),strategy={})
    for name in model.SCENARIOS:
        rows=[r['strategy'][name] for r in group]
        def stats(values):
            baseline=[r['netMs'] for r in rows]
            outcome=[x+y for x,y in zip(values,baseline,strict=True)]
            return dict(additionalMs=dist(values),totalAdditionalMs=sum(values),
                        increased=sum(x>0 for x in values),decreased=sum(x<0 for x in values),
                        afterPositive=sum(x>0 for x in outcome),afterLoss=sum(x<0 for x in outcome))
        out['strategy'][name]=dict(
            baselineNetMs=dist(r['netMs'] for r in rows),
            baselinePositive=sum(r['netMs']>0 for r in rows),
            baselineLoss=sum(r['netMs']<0 for r in rows),
            models={k:stats([r['gainMs'][k] for r in rows]) for k in MECHANICS},
            byMissingFact={k:stats([r['byMissingFact'].get(k,0) for r in rows]) for k in out['eligibleFields']})
    return out


def run(version,verify):
    require(__debug__,'Assertions required')
    study=STUDIES/(version+'.json')
    timed=TIME[version]
    data=read(study)
    costs=read(timed)
    require(not data['developmentOnly'] and costs['inputs'][study.relative_to(ROOT).as_posix()]==digest_file(study),
            'Stale or incomplete study')
    _,questions=frozen(False)
    rows=[page(version,r,p[version],questions) for r,p in zip(data['rows'],costs['pairs'],strict=True)]
    require(len(rows)==len({r['page_id'] for r in rows})==584 and sum(r['accessible'] for r in rows)==573,
            'Incomplete opening set')
    cohorts={}
    for name,batch in groups(rows):
        result=cohorts[name]=summarize(batch)
        result['bySite']={site:summarize(part) for site,part in by_site(batch)}
        for strategy,out in result['strategy'].items():
            summary=costs['cohorts'][name]['applications'][version]['scenarios'][strategy]
            require(out['baselinePositive']==summary['positive'] and out['baselineLoss']==summary['negative'],
                    'Base savings differ')
    result=dict(archive=data['inputs']['archive'],timeModel=digest_file(timed),version=version,
                sources={p.relative_to(ROOT).as_posix():digest_file(p) for p in (
                    Path(__file__).resolve(),HERE/'opportunities.py',Path(model.__file__))},
                changes=MECHANICS,units='Modeled milliseconds per accessible opening. Changes are independent, '
                'non-additive and may be negative. No student observations or additional completion credit.',
                rows=rows,cohorts=cohorts)
    emit(DEST/('levers-'+version+'.json'),result,verify)
    print('Verified',version,'costs across all 584 openings')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',choices=VERSIONS)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    run(args.version,args.verify)
