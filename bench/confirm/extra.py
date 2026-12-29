"""Two supplemental samples. Never mix these with entirely unseen public employers."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

if __package__:
    from .draw import HERE,ROOT,HISTORY,TABLE,INFO,PINS,rank,dump,sha,previous,require,read_sources
else:
    from draw import HERE,ROOT,HISTORY,TABLE,INFO,PINS,rank,dump,sha,previous,require,read_sources

REVISIT=HERE/'new-roles.json'
ACCESS=HERE/'access.json'
SOURCES=HERE/'supplement.json'
N=100
read=lambda p:json.loads(p.read_bytes())


def job_id(target):
    """Treat old and new hostnames and language routes to the same role as one."""
    site,board,url=target
    path=unquote(urlsplit(url).path).lower().rstrip('/')
    if site=='Workday':
        leaf=path.rsplit('/',1)[-1]
        return site,board,leaf.split('_')[-1] if '_' in leaf else leaf
    return site,path.split('/')[3 if site=='Greenhouse' else 2]


def supplement(original,markets,history,reserved):
    graph=original+[r for market in PINS for r in markets[market]]
    families,known=previous.aliases(graph,history)
    held={families[k] for r in reserved for k in previous.keys(r,previous.target(r['url']))}
    prior=history+reserved
    seen={job_id(t) for r in prior if (t:=previous.target(r['url']))}
    ids={r.get('listing_id') for r in prior if r.get('listing_id')}
    excluded=Counter()
    bins=defaultdict(dict)
    for r in sorted(markets['internship'],key=lambda r:(rank('more/job/'+r['id']),r['url'])):
        if not previous.active(r) or not (target:=previous.target(r['url'])):
            continue
        site,board,url=target
        key=previous.norm(r['company_name'])
        if not key or not board:
            excluded['missingIdentity']+=1
            continue
        group=families[key]
        require(group==families[board],'Inconsistent family graph')
        if group in held:
            excluded['reservedForPublicConfirmation']+=1
            continue
        if job_id(target) in seen or r['id'] in ids:
            excluded['seenPosting']+=1
            continue
        workday=site=='Workday'
        if workday==(key in known):
            excluded['knownWorkdayEmployer' if workday else 'unseenPublicEmployer']+=1
            continue
        market='access' if workday else 'returning'
        if group in bins[market]:
            excluded['alternateAtGroup']+=1
            continue
        bins[market][group]=dict(site=site,board=board,employer=r['company_name'],title=r['title'],
               listing_id=r['id'],url=url,employer_id='U'+rank('family/'+group)[:16],wave=1,
               cohort='access' if workday else 'primary',market=market)
        seen.add(job_id(target))
        ids.add(r['id'])
    result={}
    for market,prefix,limit in [('returning','SR',None),('access','SWC',N)]:
        order=sorted(bins[market],key=lambda k:rank('more/group/'+market+'/'+k))
        result[market]=[bins[market][k]|dict(page_id=f'{prefix}{n:03}')
                        for n,k in enumerate(order[:limit],1)]
    all_rows=reserved+result['returning']+result['access']
    for code in ('listing_id','url','page_id','employer_id'):
        require(len(all_rows)==len({r[code] for r in all_rows}),'Repeated '+code)
    return result,dict(exclusions=dict(excluded),eligible={k:len(bins[k]) for k in result},
        selected={k:dict(Counter(r['site'] for r in rows)) for k,rows in result.items()})


def generate(cache):
    identities,markets,original=read_sources(cache,False)
    require(read(INFO)['sources']==identities and sha(TABLE.read_bytes())==read(INFO)['sample_sha256'],
            'Different index or public draw')
    history=[r for p in HISTORY for r in read(ROOT/'bench'/p)]
    rows,counts=supplement(original,markets,history,read(TABLE))
    print(counts)
    data={REVISIT:dump(rows['returning']),ACCESS:dump(rows['access'])}
    details=dict(counts=counts,selection='Pseudorandom order seeded by the confirmation draw. '
                 'Returning employers each supply one previously unused internship. '
                 'Workday uses one posting from each of up to 100 unseen employers for guest access only. '
                 'Do not pool either sample with the fresh employer study.',
                 inputs={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in (Path(__file__),TABLE,INFO)},
                 samples={p.name:sha(b) for p,b in data.items()})
    return data|{SOURCES:dump(details)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    for p,b in generate(args.cache).items():
        if args.verify or p.exists():
            require(b==p.read_bytes(),'Stale '+p.name)
        else:
            with p.open('xb') as f:
                f.write(b)
