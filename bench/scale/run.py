"""Cold installed-extension benchmark. Only pre-scored blank forms may start.
A second, network-off file action is observed independently of the product.
"""
import argparse
import asyncio
import base64
import hashlib
import json
import os
import re
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright

from preflight import PANEL, INV, SUBMIT, GUARD, KEEP, HERE, OUT, ROOT, load, trusted
from gates import ORIGINS, lookup
from fixture import PDF, PROFILE

SCRATCH = Path(os.environ.get('FIELDWORK_TEMP', ROOT / '.runtime/scale'))
PROBE = (HERE / 'observe.js').read_text().replace('ORIGINS', ' '.join(ORIGINS))
EXEC = (HERE / 'bridge.js').read_text()
WITNESS = (HERE / 'witness.js').read_text()
PERSON = json.loads(PROFILE.read_text())
PAYLOAD = PDF.read_bytes()
assert hashlib.sha256(PAYLOAD).hexdigest() == '1b81344c86d998138f5623397a8f93e7cba833e020ad8ba506a013593190705c'
# The sealed blank inventory never maps ordinal group values back through a
# static option order. Capture only the *checked* local label at readback time.
LIVE = INV.replace('if(picked)old.value.push(...ownValue);',
                   "if(picked){old.value.push(...ownValue);old.selected=option.slice(0,160)}").replace(
                       "if(group){groups.set(groupKey,r);",
                       "if(group){if(picked)r.selected=option.slice(0,160);groups.set(groupKey,r);")
assert LIVE.count('selected=option.slice(0,160)')==2
GRANTS = sorted('https://' + host + '/*' for host in KEEP)
OPTIONS = ['--disable-background-networking', '--disable-sync', '--disable-background-timer-throttling',
           '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
           '--disable-quic', '--no-first-run', '--disable-features=BackForwardCache', '--disable-breakpad']


def read(p):
    return json.loads(p.read_text())


def sha(v):
    return hashlib.sha256(v).hexdigest()


def digest_file(p):
    return sha(p.read_bytes())


def gold(v):
    return sha(json.dumps(v, sort_keys=True).encode())


def utc():
    return datetime.now(timezone.utc).isoformat()


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')


def ms(start):
    return round((time.perf_counter()-start)*1000)


def plain(xs):
    return [{k: v for k, v in x.items() if k not in ('choices','options','id')} for x in xs]


def partition(t):
    # One split for every opening of an employer. Predictions from holdout employers
    # are not consulted until both release candidates are frozen.
    seed = 'fieldwork-develop-v1/' + t['employer_id']
    return 'dev' if int(sha(seed.encode()), 16) % 5 == 0 else 'test'


def protocol():
    return {s: digest_file(HERE / s) for s in [
        'run.py','witness.js','observe.js','bridge.js','gates.py','inventory.js','preflight.py',
        'sample.json','sources.json','preflight-rule.json','fixture.py',PDF.name,'grade.py',
        '../fresh/profile.json','../fresh/geo_gate.py','../fresh/expanded_gate.py',
        '../edu/edu_gate.py','../live/guard.js','../fresh/score.py']}


def locked(n):
    label = f'{n:02d}'
    oracle = HERE / f'cohorts/{label}.json'
    blank = OUT / f'cohorts/{label}.json'
    path = HERE / f'cohorts/{label}.lock.json'
    if not path.is_file():
        return None
    lock = read(path)
    for k, p in dict(oracle=oracle, observations=blank, profile=PROFILE, inventory=HERE/'inventory.js',
                     preflight=HERE/'preflight.py', sample=HERE/'sample.json', guard=HERE.parent/'live/guard.js').items():
        assert lock[k+'_sha256'] == digest_file(p), k
    answers, observed = read(oracle), read(blank)
    assert [r['page_id'] for r in observed] == [t['page_id'] for t in PANEL[(n-1)*30:n*30]]
    active = [r for r in observed if r['status']=='application']
    assert set(answers) == {r['page_id'] for r in active}
    assert all(r['submitVisible'] and r['submitAttempts']==0 for r in active)
    return {r['page_id']:dict(oracle_sha256=gold(answers[r['page_id']]), cohort_sha256=digest_file(path),
                             sealedUTC=lock['sealedUTC'], resolved=r['resolved']) for r in active}


def archive(version):
    assert re.fullmatch(r'\d+\.\d+\.\d+', version)
    return ROOT / 'versions' / (version+'.zip')


def config(version):
    zpath = archive(version)
    with zipfile.ZipFile(zpath) as z:
        src = {k[10:]:sha(z.read(k)) for k in sorted(z.namelist()) if k.startswith('extension/') and not k.endswith('/')}
        assert json.loads(z.read('extension/manifest.json'))['version']==version
    return dict(version=version, archive=digest_file(zpath), source=src, protocol=protocol(),
                grants=GRANTS, experiment='cold-first-employers-offline-resume-v1')


async def observe_pdf(ctx, pg, worker, url, selections, r):
    pdf = r['pdf']
    if pg.url!=url or len(ctx.pages)!=1 or not await pg.evaluate('()=>!navigator.onLine && window.testBlockedSubmissions===0'):
        raise RuntimeError('Offline requirement')
    before = await pg.evaluate(LIVE)
    targets = [e for e in before if e.get('fileKind')=='resume']
    pdf.update(offers=len(selections), targets=len(targets))
    if len(targets)!=1 or targets[0].get('locked') or targets[0]['value']:
        pdf['mode']='no_unique_empty_resume'
        return
    q=targets[0]
    bound = await pg.evaluate(WITNESS, dict(filename=PDF.name, digest=sha(PAYLOAD), size=len(PAYLOAD), id=q['id']))
    if not bound['bound']:
        pdf['mode']='target_unbound'
        return
    pdf['uid']=q['uid']
    if len(selections)>1:
        pdf['mode']='ambiguous_offer'
        return
    start=time.perf_counter()
    if len(selections)==1:
        pdf['mode']='extension'
        resp=await worker.evaluate(EXEC, dict(profile=PERSON, url=url, selection=selections[0],
                                   file=dict(name=PDF.name,data=base64.b64encode(PAYLOAD).decode())))
        pdf.update(errors=resp['errors'], cancelled=resp['cancelled'], blockedSubmission=resp['blockedSubmission'])
    else:
        # Precisely one unambiguous resume input with no extension offer. This is
        # measured separately as file chooser assistance, never as a product write.
        pdf['mode']='browser'
        await pg.locator('input[type=file]').nth(bound['index']).set_input_files(str(PDF), timeout=4000)
    pdf['actionMs']=ms(start)
    for key, delay in [('early',450),('late',1300)]:
        await pg.wait_for_timeout(delay)
        pdf[key]=await pg.evaluate('()=>fileReadback()')
        pdf[key]['review']=await pg.evaluate('()=>reviewState()')
        pdf[key]['submitVisible']=bool(await pg.evaluate(SUBMIT))
        pdf[key]['fields']=plain(await pg.evaluate(LIVE))
    pdf['observedMs']=ms(start)


async def trial(p, folder, ext, t, r):
    ctx=await p.chromium.launch_persistent_context(
        str(folder/'profile'), channel='chromium', headless=True, viewport={'width':1440,'height':1040},
        accept_downloads=False, service_workers='block', ignore_default_args=['--disable-extensions'],
        args=OPTIONS+[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    phase='blank'
    audit=r['audit']=dict(sealed=False, blocked=0, city=[], education=[], initialSubmitEvents=0,
                          allowedCities=0, allowedEducation=0, fileResponses=0, fileRequestsBlocked=0)
    lookups={}

    def response(event):
        if phase=='file' and event.request not in lookups:
            audit['fileResponses']+=1
        if event.request in lookups:
            audit[lookups[event.request]].append(dict(host=urlsplit(event.url).hostname, status=event.status))

    async def route(rt):
        req=rt.request
        if phase=='blank':
            if req.resource_type=='document' and (req.method!='GET' or not trusted(req.url)):
                return await rt.abort()
            if req.resource_type in ('image','media','font'):
                return await rt.abort()
            return await rt.continue_()
        if phase=='facts':
            typ=await lookup(req)
            if typ in ('city','education'):
                count='allowedCities' if typ=='city' else 'allowedEducation'
                if audit[count] < (6 if typ=='city' else 8) and phase=='facts':
                    lookups[req]=typ
                    audit[count]+=1
                    return await rt.continue_()
        audit['blocked']+=1
        if phase=='file':
            audit['fileRequestsBlocked']+=1
        return await rt.abort()

    try:
        ctx.on('response', response)
        await ctx.add_init_script(GUARD)
        await ctx.route_web_socket('**/*',lambda ws:ws.close())
        await ctx.route('**/*',route)
        if not ctx.service_workers:
            await ctx.wait_for_event('serviceworker',timeout=18000)
        worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension://'))
        pg=ctx.pages[0]
        await pg.bring_to_front()
        r['browser']=ctx.browser.version
        r['status']=await load(pg,t,r)
        r.pop('fields',None)
        if r['status']!='application':
            return
        url=pg.url
        if not trusted(url) or r['resolved']!=r.get('expectedUrl',r['resolved']) or len(ctx.pages)!=1:
            r['status']='changed_page'
            return
        if any(w.url.startswith('http') for w in ctx.service_workers):
            raise ValueError('SiteWorker')
        phase='facts'
        audit['initialSubmitEvents']=await pg.evaluate(PROBE)
        audit['sealed']=True
        await pg.wait_for_timeout(250)
        r['before']=plain(await pg.evaluate(LIVE))
        if audit['initialSubmitEvents'] or await pg.evaluate('()=>window.testBlockedSubmissions') or pg.url!=url:
            r['status']='guard_failure'
            return
        start=time.perf_counter()
        r['started']=True
        result=await asyncio.wait_for(worker.evaluate(EXEC,dict(url=url,profile=PERSON)),timeout=33)
        r['workerMs']=ms(start)
        selections=result.pop('attachments')
        r['diagnostic']=result
        await pg.evaluate('()=>document.activeElement?.blur()')
        await pg.wait_for_timeout(450)
        r['early']=plain(await pg.evaluate(LIVE))
        r['earlyReview']=await pg.evaluate('()=>reviewState()')
        await pg.wait_for_timeout(1300)
        r['after']=plain(await pg.evaluate(LIVE))
        r['afterReview']=await pg.evaluate('()=>reviewState()')
        r['finalSubmitVisible']=bool(await pg.evaluate(SUBMIT))
        r['observedMs']=ms(start)
        audit['cityEvents']=await pg.evaluate('()=>window.witnessedLocations')
        audit['samePage']=pg.url==url and len(ctx.pages)==1
        audit['attempts']=await pg.evaluate('()=>window.testBlockedSubmissions')
        if (not audit['samePage'] or audit['attempts'] or result['errors'] or result['cancelled'] or
            result['blockedSubmission']):
            r['status']='invalid_run'
            return
        r['status']='ran'
        if any(x.get('fileKind')=='resume' for x in r['after']) or selections:
            phase='seal'
            await ctx.set_offline(True)
            phase='file'
            r['pdf']={'mode':'unavailable'}
            try:
                await asyncio.wait_for(observe_pdf(ctx,pg,worker,url,selections,r),timeout=13)
            except Exception as exc:
                r['pdf']['error']=type(exc).__name__
            audit['offline']=await pg.evaluate('()=>!navigator.onLine')
            audit['attempts']=await pg.evaluate('()=>window.testBlockedSubmissions')
            audit['samePage']=pg.url==url and len(ctx.pages)==1
            if audit['attempts'] or not audit['samePage'] or not audit['offline']:
                r['status']='invalid_run'
    finally:
        phase='seal'
        try:
            if r.get('started') and 'pg' in locals() and not pg.is_closed():
                audit['eventTypes']=await pg.evaluate('()=>window.testGuardInitial')
                audit['attempts']=await pg.evaluate('()=>window.testBlockedSubmissions')
            await ctx.set_offline(True)
        finally:
            await ctx.close()

async def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('version')
    ap.add_argument('--blocks',type=int,nargs='+',default=list(range(1,21)))
    ap.add_argument('--pilot',type=Path,help='Old development pages only. Writes outside the measured runs.')
    ap.add_argument('--split',choices=['dev','test','all'],default='all')
    ap.add_argument('--jobs',type=int,default=2,choices=[1,2,3])
    args=ap.parse_args()
    SCRATCH.mkdir(parents=True,exist_ok=True)
    target=args.pilot or OUT/('v'+args.version)
    zpath=archive(args.version)
    if not args.pilot:
        lock=config(args.version)
        if (target/'lock.json').exists():
            assert read(target/'lock.json')==lock
        else:
            dump(target/'lock.json',lock)
    sem=asyncio.Semaphore(args.jobs)
    per={s:asyncio.Semaphore(1) for s in ('Ashby','Greenhouse','Lever')}
    stop=set()
    for p in target.glob('S*.json'):
        old=read(p)
        if old.get('http')==429 or any(x['status']==429 for k in ('city','education') for x in old.get('audit',{}).get(k,[])):
            stop.add(old['site'])
    with tempfile.TemporaryDirectory(dir=SCRATCH) as td:
        root=Path(td)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(root)
        ext=root/'extension'
        path=ext/'manifest.json'
        manifest=read(path)
        assert manifest['version']==args.version
        manifest['host_permissions']=GRANTS
        path.write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            async def one(t,meta):
                key=t['page_id']
                site=t['site']
                out=target/(key+'.json')
                if out.exists():
                    return
                async with per[site],sem:
                    r=dict(page_id=key, site=site, employer=t['employer'], status='not_started', startedUTC=utc())
                    if meta:
                        assert meta['sealedUTC']<=r['startedUTC']
                        r.update(oracle_sha256=meta['oracle_sha256'],cohort_sha256=meta['cohort_sha256'],
                                 expectedUrl=meta['resolved'],split=partition(t))
                    if site in stop:
                        r['status']='rate_limit_deferred'
                    else:
                        try:
                            with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as session:
                                await asyncio.wait_for(trial(pw,Path(session),ext,t,r),timeout=120)
                        except Exception as e:
                            if args.pilot:
                                import traceback
                                traceback.print_exc(limit=4)
                            r.update(status='error',error=type(e).__name__)
                    r.pop('fields',None)
                    r['finishedUTC']=utc()
                    dump(out,r)
                    if r.get('http')==429 or any(x['status']==429 for k in ('city','education') for x in r.get('audit',{}).get(k,[])):
                        stop.add(site)
                    print(key, r['status'], r.get('error',''), flush=True)
            if args.pilot:
                pilot=read(HERE.parent/'fresh/sample.json')
                await asyncio.gather(*(one(t,None) for t in pilot if t['page_id'] in ('FG001','FA001','FL002','FG002','FA004','FL003')))
            else:
                for n in args.blocks:
                    assert 1<=n<=20
                    meta=locked(n)
                    if meta is None:
                        print(f'Block {n} not yet frozen. Stopping before any predictions.',flush=True)
                        break
                    assert protocol()==lock['protocol']
                    tasks=[one(t,meta[t['page_id']]) for t in PANEL if t['page_id'] in meta and args.split in ('all',partition(t))]
                    await asyncio.gather(*tasks)
                assert protocol()==lock['protocol']


if __name__=='__main__':
    asyncio.run(main())
