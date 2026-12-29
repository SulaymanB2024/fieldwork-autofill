"""Trace repeated observations without attributing change to unobserved events.

Only aggregates leave this module. '1' always indicates a locked success and
'0' preserves any missing or failed evidence as zero. A second bit string tracks
which attempts actually produced observations. The raw evidence is untouched.
"""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import argparse
import json
import hashlib

ROOT=Path(__file__).resolve().parents[2]
STUDIES=ROOT/'results/scale/analysis'
VERSIONS=('0.2.4','0.3.0','0.3.1')
KEYS=('endToEnd','assumingResume','allKnown','requiredFacts')
METADATA=('page_id','site','employer_id','cohort','split','preflight')
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def need(condition,message):
    if not condition:
        raise ValueError(message)


def bits(seq):
    return ''.join('1' if v else '0' for v in seq)


def match(versions):
    indices=[]
    for rows in versions:
        index={row['page_id']:row for row in rows}
        need(len(index)==len(rows),'Duplicated opening')
        if indices:
            need(index.keys()==indices[0].keys(),'Inventory drift')
        indices.append(index)
    for pid in sorted(indices[0]):
        seq=[index[pid] for index in indices]
        entry={key:seq[0][key] for key in METADATA}
        need(all(entry.items()<=r.items() for r in seq),'Changed opening metadata')
        if any('totals' not in r for r in seq):
            need(all(r['status']=='inaccessible' and 'totals' not in r for r in seq),'Changed access')
            yield entry|dict(accessible=False)
            continue
        # Per-opening study counters omit zero-valued entries.
        totals=[Counter(r['totals']) for r in seq]
        fields=[{f['uid']:f for f in r['knownByField']} for r in seq]
        for r,t,f in zip(seq,totals,fields,strict=True):
            need(len(f)==len(r['knownByField'])==t['known'] and fields[0].keys()==f.keys(),
                 'Duplicated or missing fact')
            need(sum(x['status']=='correct' for x in f.values())==t['correct'],'Wrong fact total')
            need(sum(bool(x['required']) for x in f.values())==t['requiredKnown'] and
                 sum(x['status']=='correct' and bool(x['required']) for x in f.values())==t['requiredCorrect'],
                 'Required fact count')
            need(t['measured'] in (0,1) and all(t[k] in (0,1) for k in KEYS),'Binary fields required')
            if not t['measured']:
                need(not t['correct'] and not any(t[k] for k in KEYS),'Unmeasured credit')
        events=[]
        for uid,first in fields[0].items():
            need(all((f[uid]['key'],f[uid]['required'])==(first['key'],first['required']) for f in fields),
                 'Question drift')
            events.append((first['key'],first['required'],bits(f[uid]['status']=='correct' for f in fields)))
        yield entry|dict(accessible=True,readings=bits(t['measured'] for t in totals),facts=events,
                         states={k:bits(t[k] for t in totals) for k in KEYS})


def paired(rows,i,j):
    def cell():
        return dict(gained=0,lost=0)
    by_key=defaultdict(cell)
    total={'all':cell(),'bothMeasured':cell(),'incompleteReadback':cell()}
    completed={'gained':Counter(),'lost':Counter()}
    required={'gained':0,'lost':0}
    for r in rows:
        both=r['readings'][i]==r['readings'][j]=='1'
        changed=[]
        for key,mandatory,state in r['facts']:
            if state[i]==state[j]:
                continue
            direction='gained' if state[j]=='1' else 'lost'
            total['all'][direction]+=1
            total['bothMeasured' if both else 'incompleteReadback'][direction]+=1
            if both:
                by_key[key][direction]+=1
            if mandatory:
                required[direction]+=1
                changed.append(key)
        flow=r['states']['endToEnd']
        if flow[i]!=flow[j]:
            direction='gained' if flow[j]=='1' else 'lost'
            category=('incompleteReadback' if not both else 'noChangedRequiredFacts' if not changed
                      else 'multipleChangedRequiredFacts' if len(changed)>1 else 'oneChangedRequiredFact/'+changed[0])
            completed[direction][category]+=1
    return dict(facts=total,required=required,byKeyBothRead=dict(by_key),
                completedTransitions={k:dict(c) for k,c in completed.items()})


def group(rows,versions):
    observed=[r for r in rows if r['accessible']]
    def reduce_set(items):
        regular=Counter()
        strict=Counter()
        bykey=defaultdict(Counter)
        for row in items:
            for key,required,state in row['facts']:
                regular[state]+=1
                if required:
                    strict[state]+=1
                bykey[key][state]+=1
        return dict(openings=len(items),facts=dict(regular),requiredFacts=dict(strict),
                    factTypes={k:dict(c) for k,c in bykey.items()},
                    forms={k:dict(Counter(r['states'][k] for r in items)) for k in KEYS})
    common=[r for r in observed if '0' not in r['readings']]
    return dict(draw=len(rows),accessible=len(observed),accessFailures=len(rows)-len(observed),
                employers=len({r['employer_id'] for r in observed}),
                measured=dict(Counter(r['readings'] for r in observed)),
                full=reduce_set(observed),measuredEveryTime=reduce_set(common),
                changes={versions[i]+' to '+versions[j]:paired(observed,i,j)
                         for i,j in combinations(range(len(versions)),2)})


def report(versions,folder=STUDIES):
    paths=[folder/(v+'.json') for v in versions]
    sources=[json.loads(p.read_text()) for p in paths]
    need(all(doc['version']==v and not doc['developmentOnly'] for v,doc in zip(versions,sources,strict=True)),
         'Unexpected study')
    need(len({doc['inputs']['freeze'] for doc in sources})==1,'Different grading population')
    data=list(match([s['rows'] for s in sources]))
    results={}
    for name in ('primary','primary_test','primary_dev','repeat','repeat_test','repeat_dev','pooled'):
        part,_,sub=name.partition('_')
        batch=[r for r in data if name=='pooled' or r['cohort']==part and (not sub or r['split']==sub)]
        g=results[name]=group(batch,versions)
        g['bySite']={s:group([r for r in batch if r['site']==s],versions) for s in sorted({x['site'] for x in batch})}
        for i,doc in enumerate(sources):
            for target,original in [(g,doc['cohorts'][name])]+[
                (gg,doc['cohorts'][name]['bySite'][site]) for site,gg in g['bySite'].items()]:
                t=original['totals']
                need(original['accessible']==target['accessible'] and original['draw']==target['draw'],'Denominator')
                def success(counts):
                    return sum(n for path,n in counts.items() if path[i]=='1')
                full=target['full']
                need(success(target['measured'])==t['measured'],'Measurement drift')
                need(sum(full['facts'].values())==t['known'] and success(full['facts'])==t['correct'],'Facts')
                need(sum(full['requiredFacts'].values())==t['requiredKnown'] and
                     success(full['requiredFacts'])==t['requiredCorrect'],'Required facts')
                for k in KEYS:
                    need(success(full['forms'][k])==t[k],k)
    return dict(versions=versions,unit='Opening matched by page, fact matched by pinned inventory identifier',
                description='Each digit follows the version order. 1 is verified, 0 includes missing evidence. '
                            'In measured, 1 means an attempt produced a valid observation. '
                            'A changed required fact coinciding with completion is descriptive, not proof of causality.',
                sources={v:digest(p) for v,p in zip(versions,paths,strict=True)},cohorts=results)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=cli.parse_args()
    doc=report(VERSIONS)
    path=ROOT/'results/value/trajectories.json'
    body=json.dumps(doc,sort_keys=True,allow_nan=False,indent=2)+'\n'
    if args.verify or path.exists():
        need(path.read_text()==body,'Trajectories changed')
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('x') as fp:
            fp.write(body)
    print(doc['cohorts']['pooled']['full']['forms']['endToEnd'])
