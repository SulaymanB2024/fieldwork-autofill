"""Describe remaining work on the locked public forms. Never change their scores."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE.parent/'scale'),str(ROOT)]
from study import STUDIES, OLD, NEW, digest_file, read, emit, require, groups, dist, by_site

CURRENT='0.3.1'
VERSIONS=(OLD,NEW,CURRENT)
DEST=ROOT/'results/value'


def classify(row):
    entry={k:row[k] for k in ('page_id','cohort','split','site')}
    if 'totals' not in row:
        require(row['status']=='inaccessible','Unexpected missing trial')
        return entry|dict(status='inaccessible')
    c=Counter(row['totals'])
    if not c['measured']:
        require(not c['endToEnd'],'Unmeasured completion')
        return entry|dict(status='unmeasured')
    # Match the independent whole-form guard. A failure on an optional
    # control also precludes a clean handoff. Never rank it as a near miss.
    barriers=sorted({i['status'] for i in row['issues'] if i['status']!='blank'})
    if c['reviewBlocked'] or not c['required']:
        barriers.append('validationOrVisibility')
    if barriers:
        require(not c['endToEnd'],'A scored completion has outstanding alerts')
        return entry|dict(status='checkForm',barriers=barriers)
    gaps=row['requiredGaps']
    require(len(gaps)==len({g['uid'] for g in gaps}),'Duplicate required control')
    missing=[g['key'] for g in gaps if g['category']=='known']
    require(len(missing)==c['requiredKnown']-c['requiredCorrect'],'Known gap count')
    file_ids=[g['uid'] for g in gaps if g.get('fileKind')=='resume']
    require(bool(file_ids)==bool(c['needsResume']),'Required PDF count')
    tasks=row['mandatoryBeyondProfile']
    remaining={g['uid'] for g in gaps if g['category']!='known' and g['uid'] not in file_ids}
    require(remaining=={t['uid'] for t in tasks} and len(tasks)==len(remaining),'Review controls changed')
    outstanding=bool(file_ids and not (len(file_ids)==1 and c['productHeldRequired'] and c['postStable']))
    complete=not (tasks or missing or outstanding)
    require(complete==bool(c['endToEnd']), 'Local completion drift')
    require(bool(c['assumingResume'])==(not (tasks or missing) and len(file_ids)<=1),'PDF sensitivity drift')
    work=Counter(t['category'] for t in tasks)
    require(set(work)<={'file','essay','review'},'Unknown mandatory requirement')
    # A repeated prompt is still a separate interaction and can refer to a
    # distinct program or person. Never deduplicate to claim a shorter path.
    return entry|dict(status='complete' if complete else 'visibleGaps',
                     missingKeys=missing, outstandingResume=outstanding, resumeFields=len(file_ids),
                     tasks=dict(work), topics=[t['topic'] for t in tasks], panels=[t['panel'] for t in tasks],
                     total=len(missing)+len(tasks)+(len(file_ids) if outstanding else 0))


def count_if(rows,condition):
    return sum(1 for r in rows if condition(r))


def bands(rows):
    return {str(limit):count_if(rows,lambda r:r['total']<=limit) for limit in (0,1,2,3,5,10)}


def ranking(rows,key):
    if not rows:
        return []
    field_count=Counter(k for r in rows for k in r[key])
    forms=Counter(k for r in rows for k in set(r[key]))
    sole=Counter(r[key][0] for r in rows if r[key] and not r['outstandingResume']
                 and len(r[key])==r['total'] and len(set(r[key]))==1)
    return [dict(key=k,fields=field_count[k],forms=forms[k],onlyBarrierForms=sole[k])
            for k in sorted(forms,key=lambda k:(-sole[k],-forms[k],k))]


def aggregate(rows):
    census=Counter(r['status'] for r in rows)
    clean=[r for r in rows if r['status'] in ('complete','visibleGaps')]
    visible=[r for r in clean if r['total']]
    manual_only=[r for r in visible if not r['outstandingResume'] and not r['missingKeys']]
    review_only=[r for r in manual_only if set(r['tasks'])=={'review'}]
    unblocked=[r for r in clean if not r['tasks']]
    # These counts are mutually overlapping, separate single-variable
    # scenarios. They are inventory arithmetic with zero credit on failures.
    possible=dict(
        resumeAlwaysWorks=count_if(unblocked,lambda r:not r['missingKeys'] and r['resumeFields']<=1),
        allBlankFactsResolved=count_if(unblocked,lambda r:not r['outstandingResume']),
        both=count_if(unblocked,lambda r:r['resumeFields']<=1),
        onlyEssayDraftsAdded=census['complete']+count_if(manual_only,lambda r:set(r['tasks'])=={'essay'}),
        otherQuestionsAnswered=census['complete']+len(review_only))
    require(possible['both']>=max(possible['resumeAlwaysWorks'],possible['allBlankFactsResolved'])
            and all(census['complete']<=v<=len(clean) for v in possible.values()),'Invalid opportunity bounds')
    def bundle(r):
        return '+'.join(sorted([*r['tasks'].keys(),*(['resume'] if r['outstandingResume'] else []),
                                *(['known'] if r['missingKeys'] else [])]))
    by_bundle=Counter(map(bundle,visible))
    require(sum(by_bundle.values())+census['complete']==len(clean),'Bundle totals')
    return dict(draw=len(rows),accessible=len(rows)-census['inaccessible'],status=dict(census),
                alertsByForm=dict(Counter(b for r in rows for b in r.get('barriers',[]))),
                additionalControlsAmongClear=dist(r['total'] for r in clean),
                cumulativeClearIncludingComplete=bands(clean),
                combinations=dict(by_bundle),inventorySensitivity=possible,
                onlyUnansweredReview=dict(forms=len(review_only),cumulative=bands(review_only),
                                          countsByTopic=ranking(review_only,'topics')),
                fieldFamilies=ranking(visible,'missingKeys'),panels=ranking(visible,'panels'),
                topics=ranking(visible,'topics'))


def report(version):
    source=STUDIES/(version+'.json')
    inputs=read(source)
    require(inputs['version']==version and not inputs['developmentOnly'],'Full study required')
    rows=[classify(r) for r in inputs['rows']]
    require(len(rows)==len({r['page_id'] for r in rows})==584,'Missing openings')
    results={}
    for cohort,batch in groups(rows):
        result=aggregate(batch)
        expected=inputs['cohorts'][cohort]
        require(expected['draw']==result['draw'] and expected['accessible']==result['accessible'] and
                expected['totals']['endToEnd']==result['status'].get('complete',0) and
                expected['totals']['assumingResume']==result['inventorySensitivity']['resumeAlwaysWorks'],
                'Opening reconciliation failed '+cohort)
        result['bySite']={site:aggregate(group) for site,group in by_site(batch)}
        results[cohort]=result
    return dict(version=version,study=digest_file(source),code=digest_file(Path(__file__)),rows=rows,
                interpretation='Counts of visible requirements under a static form. A review is a decision '
                'for the applicant. Hypothetical removals cannot establish completion or site acceptance.',
                cohorts=results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',choices=VERSIONS)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=report(args.version)
    emit(DEST/('opportunities-'+args.version+'.json'),result,args.verify)
    block=result['cohorts']['primary_test']
    print(args.version,block['status'],block['inventorySensitivity'])


if __name__=='__main__':
    main()
