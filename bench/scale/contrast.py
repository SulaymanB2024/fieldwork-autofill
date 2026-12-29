"""Pair both cold versions on every originally sampled public opening."""
import argparse
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from study import OLD, NEW, STUDIES, analyze, by_site, dist, document_outcome, emit, groups, ratio, require
from run import digest_file

BOOT_DRAWS=4000
METRICS=('endToEnd','assistedEndToEnd','wholeBeforeFile','assumingResume','allKnown','requiredFacts',
         'productHeldRequired','productHanded','measured')


def pairs(baseline, candidate):
    old={r['page_id']:r for r in baseline}
    new={r['page_id']:r for r in candidate}
    require(len(old)==len(baseline) and len(new)==len(candidate) and set(old)==set(new),'Not a one-to-one panel')
    for pid,a in old.items():
        b=new[pid]
        common={k:a[k] for k in ('page_id','site','employer_id','cohort','split','preflight')}
        require(common.items()<=b.items(),pid+' changed sample metadata')
        require(('totals' in a)==('totals' in b),pid+' changed access')
        if 'totals' not in a:
            yield common|dict(accessible=False)
            continue
        before,after=Counter(a['totals']),Counter(b['totals'])
        for key in ['known','requiredKnown','required','needsResume','profileOnlyCeiling']:
            require(before[key]==after[key],pid+' '+key)
        left={f['uid']:f for f in a['knownByField']}
        right={f['uid']:f for f in b['knownByField']}
        require(left.keys()==right.keys() and len(left)==before['known'],pid+' keys')
        gained=[]; lost=[]
        for uid,x in left.items():
            y=right[uid]
            require(x['key']==y['key'] and x['required']==y['required'],pid+' attribute drift')
            if (x['status']=='correct')!=(y['status']=='correct'):
                (gained if y['status']=='correct' else lost).append(dict(uid=uid,key=y['key'],
                    required=y['required'],before=x['status'],after=y['status']))
        require(after['correct']-before['correct']==len(gained)-len(lost),pid+' correct difference')
        both=bool(before['measured'] and after['measured'])
        noNewIssues=(
            {(x['uid'],x['status']) for x in b['issues'] if x['status']!='blank'} <=
            {(x['uid'],x['status']) for x in a['issues'] if x['status']!='blank'} and
            after['reviewBlocked']<=before['reviewBlocked'])
        same=bool(both and before['correct'] and not gained and not lost and noNewIssues)
        yield common|dict(accessible=True,measuredBoth=both,sameVerifiedNoNewIssues=same,
            before={k:before[k] for k in METRICS},after={k:after[k] for k in METRICS},
            known=before['known'],requiredKnown=before['requiredKnown'],needsResume=before['needsResume'],
            deltaCorrect=after['correct']-before['correct'],
            deltaRequired=after['requiredCorrect']-before['requiredCorrect'],
            beforeWorker=a['workerMs'],afterWorker=b['workerMs'],
            status=[a['status'],b['status']],gained=gained,lost=lost,
            fileOutcomes=[(r['fileMode'] or 'none')+'/'+document_outcome(r) for r in (a,b)])


def probability(better,worse):
    n=better+worse
    if not n:return 1.0
    return min(1.0,2*sum(math.comb(n,k) for k in range(min(better,worse)+1))/(2**n))


def pct_points(n,d):
    return round(n*100/d,5) if d else None


def swaps(rows,k):
    transitions=Counter((r['before'][k],r['after'][k]) for r in rows)
    gain=transitions[(0,1)]; loss=transitions[(1,0)]
    return dict(n=len(rows),both=transitions[(1,1)],neither=transitions[(0,0)],
        gained=gain,lost=loss,changePP=pct_points(gain-loss,len(rows)),pairedBinomialP=probability(gain,loss))


def timings(rows):
    old=[r['beforeWorker'] for r in rows]
    new=[r['afterWorker'] for r in rows]
    changes=[b-a for a,b in zip(old,new,strict=True)]
    wins=sum(v<0 for v in changes)
    return dict(n=len(rows),beforeMs=dist(old),afterMs=dist(new),pairedDeltaMs=dist(changes),
                faster=wins,slower=sum(v>0 for v in changes),tied=changes.count(0),
                medianChangeFraction=ratio(median(new)-median(old),median(old)) if rows else None,
                totalChangeFraction=ratio(sum(changes),sum(old)))


def summarize(rows):
    eligible=[r for r in rows if r['accessible']]
    measured=[r for r in eligible if r['measuredBoth']]
    same=[r for r in measured if r['sameVerifiedNoNewIssues']]
    facts=sum(r['known'] for r in eligible)
    required=sum(r['requiredKnown'] for r in eligible)
    diff=Counter()
    for r in eligible:
        for kind in ('gained','lost'):
            for change in r[kind]:
                diff[(kind,change['key'])]+=1
    swapsByKey={key:dict(gained=diff[('gained',key)],lost=diff[('lost',key)]) for key in sorted({k for _,k in diff})}
    byFile=Counter(' → '.join(r['fileOutcomes']) for r in eligible if r['needsResume'])
    rowsWithLoss=[r for r in eligible if r['lost']]
    bothDelta=sum(r['deltaCorrect'] for r in measured)
    return dict(draw=len(rows),accessible=len(eligible),measuredBoth=len(measured),
        metrics={k:swaps(eligible,k) for k in METRICS},
        gained=sum(len(r['gained']) for r in eligible),lost=sum(len(r['lost']) for r in eligible),
        knownChangePP=pct_points(sum(r['deltaCorrect'] for r in eligible),facts),
        requiredChangePP=pct_points(sum(r['deltaRequired'] for r in eligible),required),
        bothMeasuredKnownChangePP=pct_points(bothDelta,sum(r['known'] for r in measured)),
        formsBetter=sum(r['deltaCorrect']>0 for r in eligible),
        formsWorse=sum(r['deltaCorrect']<0 for r in eligible),
        formsWithAnyLoss=len(rowsWithLoss),
        equalCountDifferentAnswers=sum(bool(r['lost']) and r['deltaCorrect']==0 for r in eligible),
        slowerWithMoreFacts=sum(r['deltaCorrect']>0 and r['afterWorker']>r['beforeWorker'] for r in measured),
        fasterWithFewerFacts=sum(r['deltaCorrect']<0 and r['afterWorker']<r['beforeWorker'] for r in measured),
        fasterWithNoLostFacts=sum(not r['lost'] and r['afterWorker']<r['beforeWorker'] for r in measured),
        byKey=swapsByKey,requiredFileTransitions=dict(byFile),
        bothWorker=timings(measured),unchangedVerifiedWorker=timings(same),
        gainedPages=[r['page_id'] for r in eligible if not r['before']['endToEnd'] and r['after']['endToEnd']],
        lostPages=[r['page_id'] for r in eligible if r['before']['endToEnd'] and not r['after']['endToEnd']])


def intervals(rows,draws=BOOT_DRAWS):
    """Resample an employer (with the same two releases), within platform.

    Interval for field correctness is a ratio-of-sums across employer clusters.
    Sampling variation does not cover drift or scoring error.
    """
    eligible=[r for r in rows if r['accessible']]
    require(len({r['employer_id'] for r in eligible})==len(eligible),'Only one primary draw per employer')
    strata=[]
    for _,group in by_site(eligible):
        strata.append([(r['known'],r['deltaCorrect'],r['requiredKnown'],r['deltaRequired'],
                 r['after']['endToEnd']-r['before']['endToEnd'],r['after']['requiredFacts']-r['before']['requiredFacts'])
                 for r in group])
    rng=random.Random(2026122903)
    values=defaultdict(list)
    for _ in range(draws):
        sample=[item for group in strata for item in rng.choices(group,k=len(group))]
        total,correct,required,required_correct,whole,facts=map(sum,zip(*sample))
        for name,d,n in [('known',correct,total),('requiredKnown',required_correct,required),
                         ('endToEnd',whole,len(sample)),('requiredFacts',facts,len(sample))]:
            if n:values[name].append(pct_points(d,n))
    def bounds(series):
        series.sort()
        return [series[math.ceil(len(series)*p)-1] for p in (.025,.975)]
    return {k:bounds(v) for k,v in values.items()}


def paired_summary(observations):
    result={}
    for name,group in groups(observations):
        detail=summarize(group)
        detail['bySite']={s:summarize(r) for s,r in by_site(group)}
        if name in ('primary','primary_test','primary_dev'):
            detail['changeCi95PP']=intervals(group)
        result[name]=detail
    return result


def run(check):
    versions={}
    for version in (OLD,NEW):
        report,audit=analyze(version)
        emit(STUDIES/(version+'.json'),report,True)
        emit(STUDIES/('audit-'+version+'.json'),audit,True)
        versions[version]=report
    observations=list(pairs(versions[OLD]['rows'],versions[NEW]['rows']))
    report=dict(method=dict(baseline=OLD,candidate=NEW,change='after minus before',
        timing='Sequential cold runs. Use counterbalanced panel and fixture trials for matched latency.',
        bootstrap=dict(seed=2026122903,n=BOOT_DRAWS,units='primary employer, paired within platform'),
        uncertainty='Descriptive intervals conditional on the observed employers and access. No correction for multiplicity.'),
        sources={v:digest_file(STUDIES/(v+'.json')) for v in versions}|{'script':digest_file(Path(__file__))},
        cohorts=paired_summary(observations),pairs=observations)
    emit(STUDIES/'paired.json',report,check)
    for c in ('primary_test','primary','repeat'):
        r=report['cohorts'][c]
        print(c,r['accessible'],'change in known field percentage points',r['knownChangePP'],
              'locally complete gains/losses',r['metrics']['endToEnd']['gained'],r['metrics']['endToEnd']['lost'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    run(parser.parse_args().verify)
