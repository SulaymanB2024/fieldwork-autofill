"""Pin and choose one public application per unseen employer. No sites are visited."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from bench.scale import sample as previous

# Public byte identities resolved on GitHub before inspecting any new results.
PINS={
    'internship':('Summer2027-Internships','7efa130c1258a0debf4337409e89c2f1385d2854','6fc351c7c4b934ace46147e6e7c8c2477c0c9d33'),
    'graduate':('New-Grad-Positions','620e1b440356ece53575a1d342b9b92c38efae96','e46ce6e2e612c0fd3a7e1a74fa1dab36a6679bc4'),
}
SEED='fieldwork-student-confirmation-2026-12-29-v1'
LIMIT={'internship':120,'graduate':120}
HISTORY=(*previous.HISTORY,'scale/sample.json')
sha=previous.sha
rank=lambda value:sha((SEED+'/'+value).encode())
dump=previous.encode
TABLE=HERE/'sample.json'
INFO=HERE/'sources.json'


def require(ok,why):
    if not ok:
        raise ValueError(why)


def read_sources(cache,download):
    base=cache/'original.json'
    groups={}
    metadata={}
    for market,(repo,commit,blob) in PINS.items():
        url=f'https://raw.githubusercontent.com/SimplifyJobs/{repo}/{commit}/.github/scripts/listings.json'
        path=cache/(market+'.json')
        raw=read_file(path,url,download)
        # Match the exact blob known to GitHub independently of the transport.
        identity=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        require(identity==blob,'Public file does not match the selected commit')
        rows=json.loads(raw)
        require(isinstance(rows,list) and all(isinstance(r.get('url'),str) for r in rows),'Invalid source')
        metadata[market]=dict(repository='SimplifyJobs/'+repo,url=url,commit=commit,blob=blob,sha256=sha(raw),
                              rows=len(rows),visibleAndActive=sum(previous.active(r) for r in rows))
        groups[market]=rows
    original=read_file(base,previous.SOURCE,download)
    require(sha(original)==previous.DIGEST,'Original internship index changed')
    return metadata,groups,json.loads(original)


def read_file(path,url,download):
    if path.exists():
        return path.read_bytes()
    require(download,'Missing cached index')
    with urllib.request.urlopen(url,timeout=90) as response:
        require(response.status==200 and response.url==url,'Unexpected GitHub response')
        raw=response.read(85*1024*1024)
    json.loads(raw)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as output:
        output.write(raw)
    return raw


def select(markets,original,prior,limits=LIMIT):
    all_rows=original+[r for key in PINS for r in markets[key]]
    component,blocked=previous.aliases(all_rows,prior)
    used_ids={r.get('listing_id') for r in prior if r.get('listing_id')}
    used_urls={target[2] for r in prior if (target:=previous.target(r['url']))}
    seen=set()
    records=[]
    counts={}
    for market in PINS:
        totals=Counter()
        by_employer=defaultdict(list)
        urls=set()
        def score(r):
            return rank('opening/'+market+'/'+r['id']),r['url']
        for row in sorted(markets[market],key=score):
            if not previous.active(row):
                continue
            target=previous.target(row['url'])
            if not target or target[0] not in ('Greenhouse','Ashby','Lever'):
                continue
            site,board,url=target
            totals['activePublicRows']+=1
            key=previous.norm(row['company_name'])
            if not key or not board or previous.keys(row,target)&blocked:
                totals['seenOrUnidentifiedEmployer']+=1
                continue
            require(component[key]==component[board],'Identity graph mismatch')
            family=component[key]
            if row['id'] in used_ids or url in used_urls or family in seen:
                totals['earlierDraw']+=1
                continue
            if url in urls:
                totals['duplicateLink']+=1
                continue
            urls.add(url)
            by_employer[family].append((row,site,board,url))
        order=sorted(by_employer,key=lambda name:rank('group/'+market+'/'+name))
        totals['eligibleEmployerGroups']=len(order)
        chosen=order[:limits[market]]
        for family in chosen:
            row,site,board,url=by_employer[family][0]
            require(family not in seen and url not in used_urls and row['id'] not in used_ids,
                    'Sampling leaked a previous employer or posting')
            seen.add(family)
            used_urls.add(url)
            used_ids.add(row['id'])
            records.append(dict(employer=row['company_name'],title=row['title'],board=board,
                                site=site,listing_id=row['id'],url=url,employer_id='U'+rank('family/'+family)[:16],
                                cohort='primary',market=market,wave=1))
        totals['selected']=len(chosen)
        counts[market]=dict(totals)
    records.sort(key=lambda r:rank('visit/'+r['employer_id']))
    for i,row in enumerate(records,1):
        row['page_id']=f'SC{i:03}'
    for col in ('url','employer_id','page_id','listing_id'):
        require(len({r[col] for r in records})==len(records),'Duplicate '+col)
    return records,counts


def build(cache,download):
    info,markets,old=read_sources(cache,download)
    files=[ROOT/'bench'/f for f in HISTORY]
    prior=[r for f in files for r in json.loads(f.read_bytes())]
    records,counts=select(markets,old,prior)
    require(records,'No qualifying new employers')
    panel=dump(records)
    hashes={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in
            files+[Path(__file__),ROOT/'bench/scale/sample.py']}
    meta=dict(seed=SEED,limits=LIMIT,sample_sha256=sha(panel),sources=info,inputs=hashes,
              originalIndex=dict(url=previous.SOURCE,sha256=previous.DIGEST),
              counts=counts,platforms={k:dict(Counter(r['site'] for r in records if r['market']==k)) for k in PINS},
              policy='Prioritize internship employers. Exclude all connected prior identifiers, listing IDs and links. '
                     'One offering per employer. No replacements. Report markets separately.')
    return panel,dump(meta)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    require(not args.cache.resolve().is_relative_to(ROOT),'Keep full upstream files outside the repository')
    panel,metadata=build(args.cache,args.download)
    for path,raw in [(TABLE,panel),(INFO,metadata)]:
        if args.verify or path.exists():
            require(path.read_bytes()==raw,'Sealed draw changed')
        else:
            with path.open('xb') as f:
                f.write(raw)
    print('Pinned opening counts',json.loads(metadata)['counts'])


if __name__=='__main__':
    main()
