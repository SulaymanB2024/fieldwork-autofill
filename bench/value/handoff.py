"""Paired, employer-clustered estimates of net effort under alternative student workflows."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import sys

ROOT=Path(__file__).resolve().parents[2]
if not __package__:
    sys.path.insert(0,str(ROOT))
from bench.value import strategy_costs as strategy
from bench.scale.grade import grade

OLD='0.2.4'
LATEST='0.3.3'
CANDIDATES=('0.3.0','0.3.1',LATEST)
OPTIONS={
    'ordinary':('ordinary','base'), 'ordinaryBrowser':('ordinary','ordinaryBrowser'),
    'ordinaryBrowserChecks':('ordinary','ordinaryBrowserChecks'),
    'fast':('fast','base'), 'fastChecks':('fast','shortcutChecks'),
    'power':('power','base'), 'powerChecks':('power','shortcutChecks'),
}
CHECKED_MIN=30


def need(ok,message):
    if not ok:
        raise ValueError(message)


def cluster_summary(keys,series):
    """Equal opening weight. Compute the residual sum within each employer before squaring."""
    need(len(series)==len(keys) and all(keys),'Missing employer identifiers')
    groups=Counter()
    for employer,x in zip(keys,series):
        need(type(x) in (int,float) and math.isfinite(x),'Non-numeric cost')
        groups[employer]+=x
    sizes=Counter(keys)
    n,g=len(series),len(groups)
    pos=sum(x>0 for x in series)
    neg=sum(x<0 for x in series)
    result=dict(n=n,employers=g,positive=pos,negative=neg,neutral=n-pos-neg,
                meanMs=None,medianMs=None,clusterSEMs=None,normal95Ms=None)
    if n:
        average=sum(series)/n
        result.update(meanMs=round(average,4),medianMs=round(median(series),4))
        if g>=CHECKED_MIN:
            var=sum((groups[k]-average*sizes[k])**2 for k in groups)*g/(g-1)/(n*n)
            if var>1e-12:
                se=math.sqrt(var)
                result.update(clusterSEMs=round(se,4),normal95Ms=[round(average+i*se,4) for i in (-1.96,1.96)])
    return result


def estimates(rows,versions,cleared=False):
    require_ids(rows)
    groups=[r['employer_id'] for r in rows]
    result={}
    for scope in strategy.SCOPES:
        out=result[scope]={}
        for key in OPTIONS:
            def value(r,v):
                net=r['savings'][v][scope][key]
                if not cleared:
                    return net
                rates=strategy.model.SCENARIOS[OPTIONS[key][0]]
                repair=r['operations'][v]
                # Text without a budgeted replacement must be focused and cleared.
                # Count an observed wrong-target file change once, keeping removal
                # and diagnosis on the target but dropping duplicate action triage.
                return (net-repair['clear'][scope]*(rates.clickMs+rates.keyMs)+
                        repair['duplicateFile']*(rates.clickMs+rates.reviewMs+rates.decisionMs))
            a,b=([value(r,v) for r in rows] for v in versions)
            out[key]={versions[0]:cluster_summary(groups,a),versions[1]:cluster_summary(groups,b),
                      'additional':cluster_summary(groups,[y-x for x,y in zip(a,b,strict=True)])}
    return result


def require_ids(rows):
    need(len(rows)==len({r['page_id'] for r in rows}) and
         all(r['page_id'] and r['site'] and r['employer_id'] for r in rows),'Missing or duplicate assignment')


def transitions(rows,versions):
    a,b=versions
    def change(k):
        return dict(Counter(str(int(r['operations'][a][k]))+str(int(r['operations'][b][k])) for r in rows))
    demand={k:sum(r['operations'][a]['manualMs'][k]!=r['operations'][b]['manualMs'][k] for r in rows)
            for k in strategy.model.SCENARIOS}
    def corrections(v):
        ops=[r['operations'][v] for r in rows]
        return dict(duplicateFile=sum(r['duplicateFile'] for r in ops),
                    clear={k:sum(r['clear'][k] for r in ops) for k in strategy.SCOPES})
    return dict(starts=change('started'),measured=change('measured'),manualDemandChanged=demand,
                fewerCredited=sum(r['operations'][a]['credited']>r['operations'][b]['credited'] for r in rows),
                moreCredited=sum(r['operations'][a]['credited']<r['operations'][b]['credited'] for r in rows),
                cleanup={v:corrections(v) for v in versions})


def block(rows,versions,scheduled=None):
    if scheduled is None:
        scheduled=len(rows)
    need(scheduled>=len(rows),'Scheduled count below observed')
    require_ids(rows)
    groups={s:[r for r in rows if r['site']==s] for s in sorted({r['site'] for r in rows})}
    return dict(included=len(rows),scheduled=scheduled,excluded=scheduled-len(rows),
                workflows=estimates(rows,versions),cleanupSensitivity=estimates(rows,versions,True),
                transitions=transitions(rows,versions),
                bySite={s:estimates(part,versions) for s,part in groups.items()},
                bySiteTransitions={s:transitions(part,versions) for s,part in groups.items()},
                bySiteCleanup={s:estimates(part,versions,True) for s,part in groups.items()})


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def operations(given,graded,raw,questions,bundled):
    model=strategy.model
    fields,credited,counts=model._inspect(graded,raw,questions,bundled)
    ops=dict(credited=counts['credited'],started=given['started'],measured=given['measured'],
             manualMs={k:s['manualMs'] for k,s in given['scenarios'].items()},
             duplicateFile=0,clear=dict.fromkeys(strategy.SCOPES,0))
    if not given['started']:
        return ops
    before=model._index(raw.get('before',[]))
    key=model._index(questions)
    snaps=[model._index(raw[k]) for k in ('early','after') if k in raw]
    pdf=raw.get('pdf',{})
    if counts['separateAttach']:
        post=[model._index(pdf[k]['fields']) for k in ('early','late') if 'fields' in pdf.get(k,{})]
        uid=pdf.get('uid')
        # Discount only with evidence of one persistent change to the same
        # file control during the separate attachment action.
        if (uid and uid in key and key[uid]['type']=='file' and key[uid].get('fileKind')!='resume'
                and uid not in credited and len(snaps)==len(post)==2
                and all(s.get(uid,{}).get('type')=='file' for s in [before,*snaps,*post])
                and not model._nonempty(before[uid])
                and all(model._state(before[uid])==model._state(s[uid]) for s in snaps)
                and model._nonempty(post[0][uid])
                and model._state(post[0][uid])==model._state(post[1][uid])):
            ops['duplicateFile']=1
        snaps+=post
    if not snaps:
        return ops
    eligible={q['uid'] for q in fields}
    for uid,q in key.items():
        if q['category']!='known' or uid in credited:
            continue
        b,f=before.get(uid),snaps[-1].get(uid)
        if (model._nonempty(b) or not model._nonempty(f) or
                model._repair(b,f,q)!=(2,0) or model._repair(b,f,dict(category='review'))!=(3,1)):
            continue
        ops['clear']['allEligible']+=int(uid not in eligible)
        ops['clear']['requiredOnly']+=int(uid not in eligible or not q['required'])
    need(ops['clear']['allEligible']<=ops['clear']['requiredOnly']<=counts['corrections'],
         'A cleanup adjustment cannot exceed the observed corrections')
    return ops


def score(pair,versions,questions,base,panel):
    result={k:pair[k] for k in ('page_id','employer_id','site','cohort','split')}
    result['savings']={}
    result['operations']={}
    result['evidence']={}
    pid=pair['page_id']
    need(pair['accessible'] and pid in questions,'Accessible inventory missing')
    for v in versions:
        given=pair[v]
        path=base/('v'+v)/(pid+'.json')
        raw=read(path)
        need(all(given[k]==result[k] for k in ('page_id','site','cohort','split','employer_id'))
             and raw['page_id']==pid and raw['site']==pair['site'] and raw.get('version',v)==v,
             'Conflicting page or build')
        need(not panel or (raw['status']=='ran' and 'pdf' not in raw
                          and raw['scanMs']==given['times']['scanMs']),'Missing direct click proof')
        if panel:
            raw=raw|dict(workerMs=raw['panelActionMs'])
        raw.setdefault('audit',{})
        graded=grade(raw,questions[pid])
        bundled=not panel and v!=OLD
        detail=strategy.score(graded,raw,questions[pid],given,bundled_pdf=bundled)
        result['operations'][v]=operations(given,graded,raw,questions[pid],bundled)
        result['savings'][v]={scope:{k:detail[scope]['strategy'][name]['netMs'][model]
                                      for k,(name,model) in OPTIONS.items()} for scope in strategy.SCOPES}
        result['evidence'][v]=digest(path)
        for name in ('ordinary','fast','power'):
            net=result['savings'][v]['allEligible'][name]
            need(net==given['scenarios'][name]['netMs'],'Base savings changed')
            need(given['started'] or net==0,'Unstarted time credit')
    return result


def reconcile(report,expected,versions):
    """Align the ordinary, fast and power base cases with the original signed estimates."""
    if not expected:
        need(report['included']==0,'No source for a nonempty estimate')
        return
    for s in ('ordinary','fast','power'):
        need(report['transitions']['manualDemandChanged'][s]==
             expected['additional']['scenarios'][s]['manualDemandChanged'],'Different manual work')
        for v in (*versions,'additional'):
            base=expected[v]['scenarios'][s]
            calc=report['workflows']['allEligible'][s][v]
            need(all(calc[k]==base[k] for k in ('positive','negative','neutral')) and
                 calc['n']==base['netMs']['n'] and calc['meanMs']==base['netMs']['mean'],
                 'Model aggregation mismatch')


def result(candidate,root=ROOT):
    need(candidate in CANDIDATES and __debug__,'Expected a candidate and assertions')
    out=root/'results'
    fresh=candidate==LATEST
    versions=OLD,candidate
    base=out/'confirm' if fresh else out/'scale'
    clicks=(base/'panel' if fresh else out/'recheck/panel' if candidate=='0.3.1' else out/'panel_time')
    cold=base/'trials' if fresh else base
    source=(base/'student-time.json' if fresh else out/'recheck/student-time.json' if candidate=='0.3.1'
            else out/'time_saved/scale.json')
    key=root/('bench/confirm/key.json' if fresh else 'bench/scale/key.json')
    costs=read(source)
    questions=read(key)
    files=[key,source,Path(__file__).resolve(),Path(strategy.__file__),root/'bench/time_saved/model.py',
           root/'bench/scale/grade.py',root/'bench/fresh/score.py']
    groups={}
    # Every accessible opening is included in the cold workload, even if unstarted.
    # Direct comparisons condition on a matched panel. Always retain the excluded count.
    if fresh:
        raw=read(base/'cold.json')
        files+=[base/'cold.json',base/'timing.json']
        need(costs['candidate']==raw['candidate']==candidate and costs['baseline']==raw['baseline']==OLD and
             costs['cold']==digest(base/'cold.json') and costs['timing']==digest(base/'timing.json'),
             'Wrong fresh comparison')
        need(set(costs['markets'])==set(raw['markets'])=={'graduate','internship','returning'},'Missing population')
        for k,r in costs['markets'].items():
            eligible={x['page_id'] for x in raw['markets'][k]['rows'][OLD] if 'totals' in x}
            paired=[p for p in r['pairedColdRows'] if p['accessible']]
            need((set(x['page_id'] for x in paired)==eligible) if r['withFiles'] else
                 (not paired and (not eligible or r['missingPreviewPlatforms'])),'Wrong fresh denominator')
            groups[k]=(paired,r['withFiles'],r['pairedPanelRows'],r['panelMatched'],
                       len(r['excludedFromMatched']),sorted(eligible),r['missingPreviewPlatforms'])
    else:
        need(all(digest(root/k)==v for k,v in costs['inputs'].items()),'Changed time inputs')
        pairs=[r for r in costs['pairs'] if r['accessible']]
        require_ids(pairs)
        need({r['page_id'] for r in pairs}==set(questions),'Missing primary or repeat cost')
        panel=costs['directPanel']
        need(panel['scheduled']==len(panel['pairs'])+len(panel['excluded']),'Unexplained omitted panel')
        for scope in ('pooled','primary','primary_test','repeat'):
            part,_,split=scope.partition('_')
            selected=[r for r in pairs if part=='pooled' or r['cohort']==part and (not split or r['split']==split)]
            direct=panel['pairs'] if scope=='pooled' else None
            groups[scope]=(selected,costs['cohorts'][scope],direct,
                           panel['report']['applications'] if direct else None,len(panel['excluded']),
                           [r['page_id'] for r in selected],[])
    cache={}
    def fetch(p,live):
        index=(p['page_id'],live)
        if index not in cache:
            cache[index]=score(p,versions,questions,clicks if live else cold,live)
        return cache[index]
    views={}
    for k,(pairs,model,panel,matched,excluded,ids,missing_preview) in groups.items():
        need(set(ids)<=set(questions) and len(ids)==len(set(ids)),'Inconsistent membership')
        view=views[k]=dict(accessible=len(ids),cold=None,panel=None,missingPreview=missing_preview)
        if model:
            need(model['accessible']==len(ids)==len(pairs),'Unexpected accessible count')
            view['cold']=block([fetch(r,False) for r in pairs],versions)
            reconcile(view['cold'],model['applications'],versions)
        if panel is not None:
            need({r['page_id'] for r in panel}<=set(ids),'Panel outside cold cohort')
            view['panel']=block([fetch(r,True) for r in panel],versions,len(panel)+excluded)
            reconcile(view['panel'],matched,versions)
    return dict(baseline=OLD,candidate=candidate,scenarios=OPTIONS,models=strategy.CASES,
                cohorts=views,evidence={('panel/' if ui else 'cold/')+p:r['evidence'] for (p,ui),r in cache.items()},
                inputs={str(p.relative_to(root)):digest(p) for p in files},
                method='Milliseconds saved per opening, positive is less work. Additional is paired candidate minus baseline. '
                       'Transitions name the baseline bit first. Cleanup sensitivity charges focus and deletion for '
                       'unreplaced text and avoids duplicate charges for one misplaced file. Primary costs remain fixed. '
                       'All accessible forms contribute to cold estimates. Direct estimates require a matched pair, no file. '
                       'Normal intervals use the employer-clustered standard error of the mean, conditional on model, '
                       'sample and estimated preview overhead. No human measurements. No intervals for fewer than '
                       '30 employer groups or a constant result. Estimates are descriptive, with no multiplicity correction.')


def run(version,verify):
    doc=result(version)
    path=ROOT/'results/value'/('handoff-'+version+'.json')
    data=(json.dumps(doc,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if not verify:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as f:
            f.write(data)
    need(path.read_bytes()==data,'Signed cost comparison changed')
    for k,v in doc['cohorts'].items():
        if v['cold']:
            x=v['cold']['workflows']['allEligible']['ordinaryBrowserChecks']['additional']
            print(k,x['n'],'checked browser mean delta and cluster interval',x['meanMs'],x['normal95Ms'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('version',choices=CANDIDATES)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=cli.parse_args()
    run(args.version,args.verify)
