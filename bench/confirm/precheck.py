"""Pin builds and inspect only blank forms before running a separate confirmation."""
import argparse
import asyncio
from collections import Counter
from pathlib import Path
import json
import sys
import attempts

from draw import HERE,ROOT,TABLE,INFO,require,rank
from extra import REVISIT,SOURCES
sys.path.insert(0,str(HERE.parent/'scale'))
import preflight as access
import key as answers
import run as cold
from grade import correct

OUT=ROOT/'results/confirm'
REGISTRATION=HERE/'plan.json'
QUESTIONS=HERE/'key.json'
CLOSED=HERE/'sealed.json'
REVIEW=HERE/'review.json'
RAW=OUT/'blank'
OLD='0.2.4'
MARKETS=('internship','graduate','returning')
UI_LIMIT=60
read=cold.read
digest=cold.digest_file
write=answers.save


def panel():
    """Mix visits in time but keep the three source populations separate in all estimates."""
    rows=read(TABLE)+read(REVISIT)
    require({r['market'] for r in rows}==set(MARKETS),'Unexpected population')
    for k in ('page_id','employer_id','listing_id','url'):
        require(len({r[k] for r in rows})==len(rows),'Repeated '+k)
    return sorted(rows,key=lambda r:rank('joint/visit/'+r['employer_id']))


def schedule(rows,candidate,phase):
    """Alternate first build within source and platform, including the partial UI sample."""
    require(phase in ('cold','panel'),'Unknown schedule')
    by=Counter()
    order={}
    for t in rows:
        pid=t['page_id']
        pair=(t['market'],t['site'])
        require(pid not in order and access.trusted(t['url']),'Duplicate opening or changed host')
        parity=int(rank(phase+'/first/'+('/'.join(pair)))[:8],16)%2
        order[pid]=[OLD,candidate] if (by[pair]+parity)%2==0 else [candidate,OLD]
        by[pair]+=1
    return order


def ui_sample(rows):
    # Round-robin across platforms to include rare boards. Rank entire employers before any run.
    from itertools import zip_longest
    from operator import itemgetter
    eligible=[r for r in rows if r['status']=='application']
    output=[]
    for market in MARKETS:
        groups=[]
        for site in sorted(set(map(itemgetter('site'),eligible))):
            group=[r for r in eligible if r['market']==market and r['site']==site]
            groups.append(sorted(group,key=lambda r:rank('ui/open/'+r['employer_id'])))
        output.extend([r for group in zip_longest(*groups) for r in group if r][:UI_LIMIT])
    return sorted(output,key=lambda r:rank('ui/visit/'+r['employer_id']))


def enrollment(candidate):
    """Select by platform within each source and alternate order in every stratum."""
    require(__debug__ and candidate!=OLD,'Expected a distinct archived build and normal Python')
    builds={v:cold.config(v) for v in (OLD,candidate)}
    require(builds[OLD]['protocol']==builds[candidate]['protocol'],'Protocol drift')
    proof=ROOT/'results/release_qa'/candidate/'lock.json'
    require(read(proof)['sources']==builds[candidate]['source'],'Candidate missing QA')
    for name,d in read(proof)['reports'].items():
        require(digest(proof.parent/name)==d,'Archive QA report mismatch')
    require(digest(TABLE)==read(INFO)['sample_sha256'],'Sample mismatch')
    for source in (INFO,SOURCES):
        for name,d in read(source)['inputs'].items():
            require(digest(ROOT/name)==d,'Draw inputs changed')
    require(digest(REVISIT)==read(SOURCES)['samples'][REVISIT.name],'Returning group changed')
    rows=panel()
    schedule(rows,candidate,'cold')  # Validate the full draw before access.
    files=[proof,TABLE,INFO,REVISIT,SOURCES,HERE/'precheck.py',HERE/'pairs.py',HERE/'results.py',HERE/'attempts.py',
           HERE/'ui.py',HERE/'panel_trial.py',HERE/'identity_check.py',HERE/'adjudicate.py',
           HERE/'judges.py',HERE/'rubric.md',
           HERE.parent/'guard_receipt/guard_receipt.py',
           HERE.parent/'panel_time/panel_trials.py',HERE.parent/'panel_time/analyze.py',
           HERE.parent/'scale/student_time.py',HERE.parent/'time_saved/model.py',HERE.parent/'coverage/topics.py',
           HERE.parent/'scale/key.py',answers.BASE,HERE.parent/'scale/crosscheck.py',
           HERE.parent/'scale/study.py',HERE.parent/'scale/contrast.py',
           HERE.parent/'value/handoff.py',HERE.parent/'value/strategy_costs.py']
    return dict(baseline=OLD,candidate=candidate,archives={v:d['archive'] for v,d in builds.items()},
                inventory=access.RULE|dict(sample_sha256=cold.gold(rows)),protocol=cold.protocol(),
                files={p.relative_to(ROOT).as_posix():digest(p) for p in files},
                firstBuild='Alternate among eligible blank forms in draw order by market and site. Freeze before either build.',
                interruptions='Record each scheduled start before access. Missing results after interruption count '
                              'as unavailable with unknown exposure. Do not repeat that contact.',
                method='All jobs are new. Employers are new only for internship and graduate. Compare pairs in order, fresh profiles, '
                       'one at a time. Score missing or guarded attempts as zero and preserve inaccessible pages. '
                       'Report all three markets separately. Workday is outside this check.',
                timing=dict(limitPerMarket=UI_LIMIT,
                   design='Round-robin by platform among accessible applications. Both orders and both builds. '
                          'Panel action without attachments. Prefer matched outputs without new errors for speed. '
                          'Charge checking, corrections and unfilled fields in the net time model. No human timing.'))


def registered():
    plan=read(REGISTRATION)
    require(plan==enrollment(plan['candidate']),'Preregistration mismatch')
    return plan


def file(pid,attempt):
    return RAW/f'{pid}-{attempt}.json'


def check_identity(r,t,attempt):
    require(all(r.get(k)==v for k,v in t.items()) and r.get('attempt')==attempt,'Blank identity drift')
    if r['status']=='application':
        require(r['submitVisible'] and r['submitAttempts']==0 and access.trusted(r['resolved']) and
                200<=r['http']<300 and len(r['fields'])>=3,'Blank access drift')
    attempts.check(file(t['page_id'],attempt),dict(t,attempt=attempt),r)


async def collect():
    plan=registered()
    require(not CLOSED.exists(),'Already sealed')
    stopped=set()
    for path in RAW.glob('*.json'):
        row=read(path)
        if row.get('http')==429:
            stopped.add(row['site'])
    capacity=asyncio.Semaphore(plan['inventory']['concurrency'])
    gates={key:asyncio.Lock() for key in access.KEEP}
    async with access.async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chromium',headless=True,
                                         args=['--disable-background-networking','--disable-quic'])
        try:
            async def one(t):
                pid=t['page_id']
                async with gates[access.urlsplit(t['url']).hostname],capacity:
                    for n in (1,2):
                        path=file(pid,n)
                        if path.exists():
                            r=read(path)
                        else:
                            start,fresh=attempts.reserve(path,dict(t,attempt=n))
                            if t['site'] in stopped:
                                r=dict(t,attempt=n,status='rate_limit_deferred',fields=[])
                            elif not fresh:
                                r=dict(t,attempt=n,status='interrupted',fields=[])
                            else:
                                r=await access.visit(browser,t,n)
                            r.update(startedUTC=start,finishedUTC=cold.utc())
                            # Unneeded options can include employee names.
                            answers.public_rows([r])
                            write(path,r)
                        if r.get('http')==429:
                            stopped.add(t['site'])
                        check_identity(r,t,n)
                        print(pid,n,r['status'],len(r['fields']),flush=True)
                        if not access.eligible(r):
                            break
            await asyncio.gather(*(one(t) for t in panel()))
        finally:
            await browser.close()
    print('Blank applications',sum(r['status']=='application' for r in resolved()))


def resolved():
    expected=set()
    items=[]
    for t in panel():
        pid=t['page_id']
        first=file(pid,1)
        r=read(first)
        expected.add(first)
        check_identity(r,t,1)
        if access.eligible(r):
            second=file(pid,2)
            expected.add(second)
            retry=read(second)
            check_identity(retry,t,2)
            if retry['status']=='application':
                r=retry
        items.append(r)
    attempts.inventory(RAW,expected)
    return items


def adjudicated(rows,review):
    """Every control receives a decision before either extension sees this sample."""
    covered=review['answers']
    defaults=review['requiredDefaults']
    eligible={r['page_id']:r['fields'] for r in rows if r['status']=='application'}
    require(set(covered)==set(defaults)==set(eligible),'Missing blind review')
    approvals={}
    for pid,fields in eligible.items():
        require(set(covered[pid])=={f['uid'] for f in fields},'Every question requires review')
        required=set()
        approvals[pid]={}
        for f in fields:
            uid=f['uid']
            saved=bool(f['value'] or f.get('selected'))
            require((covered[pid][uid]=='preserve')==saved,'Do not reclassify defaults')
            if not saved and f['type']=='file':
                require(covered[pid][uid]=='file','Do not reclassify a file')
            if saved and f['required']:
                required.add(uid)
                fact=defaults[pid].get(uid)
                if fact=='review':
                    continue
                require(fact in answers.VALUES and correct(
                    dict(f,key=fact,expected=answers.VALUES[fact]),f,dict(cityEvents=[],education=[])),
                    'Default does not match the locked profile')
                approvals[pid][uid]=f.get('selected') or f['value']
        require(set(defaults[pid])==required,'Default coverage changed')
    return answers.table(rows,covered),approvals


def seal(verify):
    from adjudicate import materialize,tasks
    import judges
    plan=registered()
    rows=resolved()
    reviewed=read(REVIEW)
    judges.verify(tasks(rows)[0],set(answers.VALUES),read(judges.PROOF),reviewed['decisions'])
    require(materialize(rows,reviewed['decisions'])==reviewed,'Blind review is inconsistent')
    inventory,approvals=adjudicated(rows,reviewed)
    require(inventory,'Nothing eligible')
    for k,questions in inventory.items():
        require(len(questions)==len({q['uid'] for q in questions}),k+' duplicate inventory identity')
        require(all(q['category'] in ('known','file','preserve','essay','review') for q in questions),
                'Unknown category')
    if verify:
        require(read(QUESTIONS)==inventory,'Key changed')
    else:
        write(QUESTIONS,inventory)
    sealed=(read(CLOSED)['sealedUTC'] if verify or CLOSED.exists() else cold.utc())
    lock=dict(sealedUTC=sealed,plan=digest(REGISTRATION),key=digest(QUESTIONS),review=digest(REVIEW),
              judgments=digest(judges.PROOF),
              approvedDefaults=approvals,
              coldOrder=schedule([r for r in rows if r['page_id'] in inventory],plan['candidate'],'cold'),
              uiOrder=schedule(ui_sample(rows),plan['candidate'],'panel'),
              blanks={p.name:digest(p) for p in sorted(RAW.iterdir()) if p.suffix in ('.json','.start')},
              denominators=dict(Counter(q['category'] for a in inventory.values() for q in a)))
    if verify:
        require(read(CLOSED)==lock,'Frozen observations changed')
    else:
        write(CLOSED,lock)
    print('Independent inventory',len(inventory),'of',len(rows),lock['denominators'])
    return rows,inventory


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['register','check','blank','seal','verify'])
    cli.add_argument('--candidate')
    args=cli.parse_args()
    if args.command=='register':
        require(args.candidate and not REGISTRATION.exists(),'Choose a build once')
        write(REGISTRATION,enrollment(args.candidate))
        registered()
    elif args.command=='check':
        registered()
    elif args.command=='blank':
        with attempts.exclusive(OUT):
            asyncio.run(collect())
    else:
        seal(args.command=='verify')
