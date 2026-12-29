"""Bound the first recorded guard signal by observation phase, offline and without regrading."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'scale'))
from study import OUT, ROOT, config, digest_file, emit, frozen, read, require

STAGES=('beforeWorker','firstReview','secondReview','fileFirstReview','fileSecondReview','final')


def counter(value):
    require(value is None or type(value) is int and value>=0,'Invalid guard counter')
    return value


def project(row):
    """Keep unknown values missing. Counts are cumulative, never sum across checkpoints."""
    audit = row.get('audit',{})
    pdf = row.get('pdf',{})
    started = row.get('started') is True
    initial = counter(audit.get('initialSubmitEvents')) if audit.get('sealed') else None
    points = dict(zip(STAGES, [
        initial,
        counter(row.get('earlyReview',{}).get('submitEvents')),
        counter(row.get('afterReview',{}).get('submitEvents')),
        counter(pdf.get('early',{}).get('review',{}).get('submitEvents')),
        counter(pdf.get('late',{}).get('review',{}).get('submitEvents')),
        counter(audit.get('attempts')),
    ],strict=True))
    events = audit.get('eventTypes')
    require(events is None or (isinstance(events,list) and set(events)<={'click','submit','requestSubmit','unknown'}),
            'Unexpected event kind')
    if started:
        require(initial==0, 'Worker started before a valid initial guard read')
    recorded = [v for v in points.values() if v is not None]
    complete = points['final'] is not None
    stable = recorded==sorted(recorded) and audit.get('samePage') is not False
    first = next((stage for stage,n in points.items() if n),None)
    if row['status']=='guard_failure':
        require(not started, 'Guard failure after start')
        classification = 'positiveBeforeStart' if initial else 'guardOrPageChangeBeforeStart'
    elif first:
        classification = 'positiveAfterStart' if started else 'positiveBeforeStart'
    elif not complete:
        classification = 'noFinalReading'
    else:
        classification = 'zeroAtRecordedChecks'
    return dict(page_id=row['page_id'],site=row['site'],status=row['status'],started=started,
                filePhase='pdf' in row, classification=classification, readings=points,
                firstPositive=first, samePage=audit.get('samePage'), ordered=stable,
                guardKinds=events, kindCountMatches=(len(events)==points['final']
                  if complete and events is not None else None),
                engineReported=row.get('diagnostic',{}).get('blockedSubmission'),
                fileEngineReported=pdf.get('blockedSubmission'), fileResponses=audit.get('fileResponses'))


def summarize(rows):
    return dict(attempts=len(rows), started=sum(r['started'] for r in rows),
        byObservation=dict(Counter(r['classification'] for r in rows)),
        firstPositive=dict(Counter(r['firstPositive'] for r in rows if r['firstPositive'])),
        missingFinal=sum(r['readings']['final'] is None for r in rows),
        positiveFinalCounters=sum((r['readings']['final'] or 0)>0 for r in rows),
        totalFromKnownFinalCounters=sum(r['readings']['final'] for r in rows if r['readings']['final'] is not None),
        kinds=dict(Counter(k for r in rows for k in (r['guardKinds'] or []))),
        filePhases=sum(r['filePhase'] for r in rows), fileResponses=sum(r['fileResponses'] or 0 for r in rows),
        engineReported=sum(r['engineReported'] is True for r in rows),
        fileEngineReported=sum(r['fileEngineReported'] is True for r in rows),
        changedPageOrCounterReset=sum(not r['ordered'] for r in rows),
        typeCountDisagreement=sum(r['kindCountMatches'] is False for r in rows))


def report(version, verify):
    require(__debug__,'Run with Python assertions')
    _,keys=frozen(False)
    require(len(keys)==573,'Opening inventory drift')
    data=OUT/('v'+version)
    lock=data/'lock.json'
    require(config(version)==read(lock), 'Package or runner drift')
    if version!='0.2.4':
        require(config(version)['source']==read(ROOT/'results/release_qa'/version/'lock.json')['sources'],
                'Candidate must be archived before inspecting results')
    paths=[data/(key+'.json') for key in sorted(keys)]
    require(set(paths)==set(data.glob('S*.json')), 'Not all trials are present')
    rows=[]
    for path in paths:
        raw=read(path)
        require(raw['page_id']==path.stem,'Page mismatch')
        rows.append(project(raw))
    summary=summarize(rows)
    require(summary['fileResponses']==0,'Response observed in the offline attachment phase')
    result=dict(version=version,summary=summary,
        byPlatform={site:summarize([r for r in rows if r['site']==site]) for site in sorted({r['site'] for r in rows})},
        limits=[
            'First positive identifies a checkpoint, never the responsible actor or form.',
            'The first post-start counter follows the worker, evaluator blur and at least 450 ms of waiting.',
            'The shared submit label can describe a search form, an application or a guarded method call.',
            'A preworker guard stop with zero initial count can be a later signal or navigation.',
            'Missing counters cannot establish zero events. The engine listener is installed after the page guard.',
            'All original failures retain zero credit. No scores are changed by this diagnostic.'],
        exceptions=[r for r in rows if r['classification']!='zeroAtRecordedChecks' or not r['ordered']
                    or r['kindCountMatches'] is False or r['engineReported'] or r['fileEngineReported']],
        inputs={p.relative_to(ROOT).as_posix():digest_file(p) for p in [Path(__file__),lock,*paths]})
    emit(ROOT/'results/idle'/('stages-'+version+'.json'),result,verify)
    print(version,summary['byObservation'],summary['firstPositive'],summary['kinds'],
          summary['missingFinal'],'without a final reading')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',choices=['0.2.4','0.3.0','0.3.1'])
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    report(args.version,args.verify)
