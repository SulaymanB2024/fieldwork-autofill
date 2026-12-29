"""Reconcile every sampled opening with the sealed rubric and independent checker.

The development command selects employers BEFORE opening trial files. Full runs
require an independently packaged candidate. Outputs are never overwritten.
"""
import argparse
import itertools
import json
import math
from collections import Counter, defaultdict
from statistics import mean, median
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT)]
import crosscheck
from run import OUT, PANEL, config, digest_file, partition, read
from grade import grade
from bench.coverage.topics import classify_form

OLD,NEW='0.2.4','0.3.0'
SITES=('Greenhouse','Ashby','Lever')
COHORTS=('primary','primary_test','primary_dev','repeat','repeat_test','repeat_dev','pooled')
FREEZE='667036fed12402f251f5eddb12435496034dee64718ee6bd1cfb653c77174c3c'
STUDIES=OUT/'analysis'
BASE_KEYS="""forms measured started correct known required requiredKnown requiredCorrect locations
locationCorrect allKnown requiredFacts wholeBeforeFile endToEnd assistedEndToEnd assumingResume
profileOnlyCeiling hasResume needsResume hasRequiredFile offered productHanded productHeld
productHeldRequired heldRequired browserHanded browserHeld postStable attemptedFile
attempts fileResponses cityRequests cityResponsesOK eduRequests eduResponsesOK reviewBlocked
failure_unexpected failure_incorrect_or_unverified failure_blank failure_unstable""".split()


def require(condition,why):
    if not condition:
        raise ValueError(why)


def emit(path,doc,check):
    content=json.dumps(doc,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n'
    if path.exists() or check:
        require(path.read_text()==content,f'Stale evidence at {path}')
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('x') as f:
            f.write(content)


def ratio(x,n):
    return round(x/n,6) if n else None


def dist(values):
    seq=sorted(x for x in values if x is not None)
    if not seq:return {'n':0,'median':None,'p90':None,'p95':None,'mean':None}
    return dict(n=len(seq),median=median(seq),mean=round(mean(seq),3),
                p90=seq[math.ceil(len(seq)*.9)-1],p95=seq[math.ceil(len(seq)*.95)-1],
                min=seq[0],max=seq[-1])


def wilson(k,n):
    if not n:return None
    z=1.959963984540054; p=k/n
    denom=1+z*z/n
    center=(p+z*z/(2*n))/denom
    radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/denom
    return [round(max(0,center-radius),6),round(min(1,center+radius),6)]


def frozen(development):
    require(__debug__, 'Run with Python assertions enabled')
    require(digest_file(HERE/'freeze.json')==FREEZE,'Unexpected inventory union')
    for file,digest in read(HERE/'freeze.json').items():
        require(digest_file(ROOT/file)==digest,file)
    if not development:
        # The benchmark may be reverified from a later feature branch. Compare
        # archived sources with the frozen QA tree, never depend on a local build.
        require(config(NEW)['source']==read(ROOT/'results/release_qa'/NEW/'lock.json')['sources'],
                'Candidate must be frozen before opening held-out trials')
    pre={r['page_id']:r for r in read(OUT/'preflight-resolved.json')}
    key=read(HERE/'key.json')
    require(set(pre)=={t['page_id'] for t in PANEL} and len(PANEL)==584,'Public sample identity')
    require(set(key)=={k for k,v in pre.items() if v['status']=='application'} and len(key)==573,
            'Accessible population')
    return pre,key


def groups(rows):
    for group in COHORTS:
        phase,_,split=group.partition('_')
        batch=[r for r in rows if phase=='pooled' or
               (r['cohort']==phase and (not split or r['split']==split))]
        if batch:
            yield group,batch


def by_site(rows):
    for site in SITES:
        batch=[r for r in rows if r['site']==site]
        if batch:yield site,batch


def exposure(t,observed):
    return {k:t[k] for k in ('page_id','site','employer','employer_id','cohort','wave')}|dict(
        split=partition(t),preflight=observed['status'],preflightAttempts=observed.get('submitAttempts',0))


def document_outcome(row):
    """A file event may be visible even if its control could not be scored."""
    result=row['fileResult']
    c=Counter(row['totals'])
    if c['attemptedFile']:
        if not c['measured']:return 'unmeasured'
        if result=='retained' and not (c['productHeld'] or c['browserHeld']):return 'unmatched'
    return result


def further_work(qs,answer,raw):
    c=Counter(answer['totals'])
    entries=classify_form(qs)
    mandatory=[]
    for q,info in zip(qs,entries,strict=True):
        if not q['required'] or q['category'] in ('known','preserve'):continue
        if q.get('fileKind')=='resume':continue
        topic=info['topic']
        mandatory.append(dict(uid=q['uid'],topic=topic,panel=info['panel'],flags=info['flags'],
                              category=q['category'],kind=info['kind']))
    # A single primary barrier for each accessible opening, with nonexclusive
    # flags below for engineering. This priority order never awards credit.
    if not c['measured']:reason='unmeasured'
    elif c['endToEnd']:reason='locallyComplete'
    elif mandatory:reason='needsAnswersOrOtherFiles'
    elif c['requiredKnown']>c['requiredCorrect']:reason='missedRequiredFact'
    elif c['assumingResume']:reason='resumeOrPostFileCheck'
    else:reason='editsValidationOrDrift'
    kinds=Counter(x['status'] for x in answer['issues'])
    categories=Counter(x['category'] for x in mandatory)
    audit=raw.get('audit',{})
    pdf=raw.get('pdf',{})
    diag=raw.get('diagnostic',{})
    stages=diag.get('stages') or []
    output=dict(
        blocker=reason,mandatoryBeyondProfile=mandatory,
        flags=dict(
            missedRequiredFact=c['requiredKnown']>c['requiredCorrect'],
            unresolvedRequiredFile=bool(c['hasRequiredFile'] and (not c['productHeldRequired'] or
                any(x['category']=='file' for x in mandatory))),
            mandatoryWriting=bool(categories['essay']),mandatoryReview=bool(categories['review']),
            otherFiles=bool(categories['file']),needsAnswersOrOtherFiles=bool(mandatory),
            profileResumeAndWritingCeiling=bool(c['required'] and all(x['category']=='essay' for x in mandatory)),
            uncertainKnown=bool(kinds['incorrect_or_unverified'] or kinds['unstable']),
            anyUnexpected=bool(c['failure_unexpected']),
            anyDrift=any(kinds[x] for x in ('missing_control','changed_requirement','unplanned_control','unplanned_change')),
            missingGuardReadback=bool(raw.get('started') and 'attempts' not in audit),
            blockedEvent=bool(audit.get('attempts') or audit.get('initialSubmitEvents') or audit.get('eventTypes')),
            cancelled=bool(diag.get('cancelled')),
        ),
        fileDetail=dict(offers=pdf.get('offers'),targets=pdf.get('targets'),mode=pdf.get('mode'),
            outcome=document_outcome(answer),attempted=bool(c['attemptedFile']),offline=bool(audit.get('offline')),
            requestsBlocked=audit.get('fileRequestsBlocked',0),
            required=bool(c['needsResume']),handoff=bool(c['productHanded']),retained=bool(c['productHeld']),
            requiredHandoff=bool(c['productHanded'] and c['needsResume'])),
        stageMs={k:sum(s.get(k,0) for s in stages) for k in ('discoveryMs','writeMs','geoMs','readbackMs')} if stages else {},
        error=raw.get('error'),browser=raw.get('browser'),startedUTC=raw['startedUTC'],finishedUTC=raw['finishedUTC'])
    require(bool(c['profileOnlyCeiling'])==bool(c['required'] and not mandatory),'Ceiling consistency')
    if c['endToEnd']:
        require(c['measured'] and c['profileOnlyCeiling'] and c['requiredKnown']==c['requiredCorrect'] and
                (not c['needsResume'] or c['productHeldRequired'] and c['postStable']), 'Invalid whole-form result')
    return output


def collect(version,*,development=False):
    pre,key=frozen(development)
    path=OUT/('v'+version)
    require(read(path/'lock.json')==config(version),'Release or protocol drift')
    rows=[]
    for t in PANEL:
        if development and partition(t)!='dev':continue
        k=t['page_id']
        base=exposure(t,pre[k])
        if k not in key:
            if not development:
                rows.append(base|dict(status='inaccessible',blocker='inaccessible'))
            continue
        file=path/(k+'.json')
        if development and not file.exists():continue
        raw=read(file)
        require(raw['page_id']==k and raw['split']==base['split'] and raw['site']==base['site'] and
                raw['employer']==base['employer'],f'{k} identity')
        if 'audit' not in raw:
            require(not raw.get('started'),f'{k} missing audit on a started trial')
            raw['audit']={}
        result=grade(raw,key[k])
        rows.append(base|result|further_work(key[k],result,raw))
    graded=[r for r in rows if 'totals' in r]
    audit=crosscheck.verify(version,graded,development_only=development)
    require(audit['ok'],f"Audit failed for {version} with {len(audit['findings'])} findings. First: {audit['findings'][:4]}")
    if not development:
        require(len(rows)==584 and len(graded)==573,'Incomplete sample')
    return rows,audit


def aggregate(rows):
    active=[r for r in rows if 'totals' in r]
    measured=[r for r in active if r['totals']['measured']]
    total=Counter({k:0 for k in BASE_KEYS})
    statuses=Counter()
    topics=defaultdict(Counter)
    known=defaultdict(Counter)
    problems=defaultdict(Counter)
    flags=Counter()
    for r in active:
        total.update(r['totals'])
        statuses.update(x['status'] for x in r['issues'])
        flags.update({k:int(v) for k,v in r['flags'].items()})
        for topic,items in itertools.groupby(sorted(r['mandatoryBeyondProfile'],key=lambda x:x['topic']),key=lambda x:x['topic']):
            questions=list(items)
            topics[topic].update(forms=1,questions=len(questions),
                conditional=sum('conditional' in item['flags'] for item in questions))
        for f in r['knownByField']:
            known[f['key']].update(n=1,correct=int(f['status']=='correct'),required=int(f['required']),
                                   requiredCorrect=int(f['required'] and f['status']=='correct'))
            if f['status']!='correct':known[f['key']][f['status']]+=1
        for issue in r['issues']:
            problems[issue['status']][issue.get('key','new')]+=1
    c=total
    require(c['forms']==len(active) and c['measured']==len(measured),'Summary grain')
    require(sum(v['n'] for v in known.values())==c['known'] and
            sum(v['correct'] for v in known.values())==c['correct'],'Question sums')
    require(c['fileResponses']==0,'A file response was observed')
    n=len(active)
    rate={k:ratio(c[k],n) for k in ('endToEnd','wholeBeforeFile','assistedEndToEnd','assumingResume',
          'profileOnlyCeiling','allKnown','requiredFacts','measured')}
    resumeForms=[r for r in active if r['totals']['hasResume']]
    attemptedOnResume=sum(r['totals']['attemptedFile'] for r in resumeForms)
    rate.update(known=ratio(c['correct'],c['known']),requiredKnown=ratio(c['requiredCorrect'],c['requiredKnown']),
        location=ratio(c['locationCorrect'],c['locations']),
        attemptedDocument=ratio(attemptedOnResume,c['hasResume']),
        productRetainedRequired=ratio(c['productHeldRequired'],c['needsResume']),
        fullDrawEndToEnd=ratio(c['endToEnd'],len(rows)),access=ratio(n,len(rows)),
        endToEndMeasured=ratio(c['endToEnd'],len(measured)))
    times={k:dist(r[k] for r in measured) for k in ('workerMs','observedMs','loadMs')}
    times['productFileMs']=dist(r['fileMs'] for r in measured if r['fileMode']=='extension')
    times['browserFileMs']=dist(r['fileMs'] for r in measured if r['fileMode']=='browser')
    times['workerPlusExtensionFileMs']=dist(r['workerMs']+(r['fileMs'] if r['fileMode']=='extension' else 0)
                                for r in measured if r['fileMode']!='extension' or r['fileMs'] is not None)
    times['completeRequiredActionsMs']=dist(r['workerMs']+(r['fileMs'] if r['totals']['needsResume'] else 0)
          for r in measured if r['totals']['endToEnd'] and (not r['totals']['needsResume'] or r['fileMs'] is not None))
    times['stages']=dict((k,dist(r['stageMs'].get(k) for r in measured))
                         for k in ('discoveryMs','writeMs','geoMs','readbackMs'))
    times['workerAtMostMs']={str(limit):sum(r['workerMs']<=limit for r in measured)
                             for limit in (250,500,1000,2000,3000,5000)}
    fileRows=[r for r in active if r['totals']['needsResume']]
    fileTable=Counter((r['fileMode'] or 'none')+'/'+document_outcome(r) for r in fileRows)
    docs=dict(required=len(fileRows),offered=sum(r['totals']['offered'] for r in fileRows),
              extensionHanded=sum(r['totals']['productHanded'] for r in fileRows),
              browserHanded=sum(r['totals']['browserHanded'] for r in fileRows),
              extensionHeld=sum(r['totals']['productHeld'] for r in fileRows),
              browserHeld=sum(r['totals']['browserHeld'] for r in fileRows),
              byActionAndResult=dict(fileTable),
              requestsBlocked=sum(r['fileDetail']['requestsBlocked'] for r in fileRows),
              retainedButUnstable=sum(r['totals']['productHeld'] and not r['totals']['postStable'] for r in fileRows),
              productComplete=sum(r['totals']['endToEnd'] for r in fileRows),
              chooserOnly=sum(r['totals']['assistedEndToEnd'] and not r['totals']['endToEnd'] for r in fileRows))
    require(docs['productComplete']==c['endToEnd']-c['wholeBeforeFile'],'Required PDF completions')
    require(docs['chooserOnly']==c['assistedEndToEnd']-c['endToEnd'],'Assistance split')
    require(docs['extensionHeld']+docs['browserHeld']==c['heldRequired'],'Required PDF retention')
    docIssues=Counter(document_outcome(r) for r in resumeForms)
    summary=dict(draw=len(rows),accessible=n,employers=len({r['employer_id'] for r in rows}),
        preflight=dict(Counter(r['preflight'] for r in rows)),preflightAttempts=sum(r['preflightAttempts'] for r in rows),
        status=dict(Counter(r['status'] for r in rows)),totals=dict(total),rates=rate,
        timing=times,knownByKey=dict(known),issues=dict(statuses),issuesByKey=dict(problems),
        flags=dict(flags),requiredResume=docs,anyResumeOutcomes=dict(docIssues),
        allFileRequestsBlocked=sum(r['fileDetail']['requestsBlocked'] for r in active),
        attemptedOnResume=attemptedOnResume,attemptedOutsideInventory=c['attemptedFile']-attemptedOnResume,
        firstBlocker=dict(Counter(r['blocker'] for r in rows)),mandatoryTopics=dict(topics),
        endToEndPages=[r['page_id'] for r in active if r['totals']['endToEnd']],
        macroKnown=dist(ratio(r['totals'].get('correct',0),r['totals']['known']) for r in active if r['totals'].get('known')),
        mandatoryBeyondProfile=dist(len(r['mandatoryBeyondProfile']) for r in active))
    if len({r['employer_id'] for r in rows})==len(rows):
        summary['localEndToEndWilson95']=wilson(c['endToEnd'],n)
    require(sum(summary['firstBlocker'].values())==len(rows),'Blocker totals')
    return summary


def summarize(rows):
    return {k:aggregate(group)|{'bySite':{s:aggregate(items) for s,items in by_site(group)}}
            for k,group in groups(rows)}


def analyze(version,development=False):
    rows,audit=collect(version,development=development)
    overall=summarize(rows)
    for key in ['primary','repeat','primary_test','primary_dev','pooled']:
        if key not in overall:continue
        s=overall[key]
        independent=audit['counts' if key=='pooled' else key]
        for name,count in s['totals'].items():
            require(count==independent.get(name,0),f'{key} / {name} reconciliation')
        require(s['draw']==independent['draw'],f'{key} total draw')
    return dict(version=version,developmentOnly=development,rows=rows,cohorts=overall,
                inputs=dict(archive=audit['archiveSha256'],trials=audit['trialDigestSha256'],freeze=FREEZE,
                           audit=digest_file(HERE/'crosscheck.py'),study=digest_file(Path(__file__)),
                           topics=digest_file(ROOT/'bench/coverage/topics.py'))),audit


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',choices=(OLD,NEW))
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--development',action='store_true')
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    report,audit=analyze(args.version,args.development)
    if not args.development:
        emit(STUDIES/(args.version+'.json'),report,args.verify)
        emit(STUDIES/('audit-'+args.version+'.json'),audit,args.verify)
    print(args.version,'development subset' if args.development else 'all openings',
          'reconciled',len(report['rows']),'audit warnings',len(audit['warnings']))
    for cohort in ('primary','primary_test','repeat'):
        if cohort in report['cohorts']:
            s=report['cohorts'][cohort]
            print(cohort,s['accessible'],'forms',s['totals']['correct'],'of',s['totals']['known'],'facts',
                  s['totals']['endToEnd'],'locally complete')


if __name__=='__main__':
    main()
