"""Run the original guarded worker or panel with fixed, consecutive pairs."""
import argparse
import asyncio
import attempts
from pathlib import Path
import tempfile
from zipfile import ZipFile
from playwright.async_api import async_playwright

from precheck import OUT,CLOSED,RAW,REGISTRATION,cold,digest,read,registered,seal,require,ui_sample,write

TRIALS=OUT/'trials'
PANEL=OUT/'panel'


def prepare(root,version,target):
    archive=cold.archive(version)
    require(digest(archive)==target,'Package changed')
    with ZipFile(archive) as z:
        require(all(n.startswith('extension/') and '..' not in Path(n).parts for n in z.namelist()),
                'Unexpected archive name')
        z.extractall(root)
    ext=root/'extension'
    path=ext/'manifest.json'
    data=read(path)
    require(data['version']==version and not data.get('host_permissions'),'Unexpected installed version')
    data['host_permissions']=cold.GRANTS
    import json
    path.write_text(json.dumps(data))
    return ext


def limited(r):
    return (r.get('http')==429 or any(x.get('status')==429 for k in ('city','education')
                                     for x in r.get('audit',{}).get(k,[])))


def filename(r,version,phase='cold'):
    require(phase in ('panel','cold'),'Unknown phase')
    return (PANEL if phase=='panel' else TRIALS)/('v'+version)/(r['page_id']+'.json')


def metadata(row,questions,version,plan,phase='cold'):
    return dict(page_id=row['page_id'],employer=row['employer'],site=row['site'],market=row['market'],
                expectedUrl=row['resolved'],oracle_sha256=cold.gold(questions),
                sealed_sha256=digest(CLOSED),plan_sha256=digest(REGISTRATION),
                split='returning' if row['market']=='returning' else 'test',
                version=version,archive=plan['archives'][version],phase=phase)


def verify(raw,expected,previous):
    require(expected.items()<=raw.items(),'Observation identity changed')
    require(previous<=raw['startedUTC']<=raw['finishedUTC'],'Unexpected chronology')
    if raw.get('started'):
        require(raw.get('resolved')==raw['expectedUrl'] and raw.get('browser'),'Unrecognized page or client')
    a=raw.get('audit',{})
    require(not raw.get('started') or (a.get('sealed') and a.get('initialSubmitEvents')==0),
            'Missing guard')
    require(not a.get('fileResponses') and
            (raw.get('pdf',{}).get('mode') not in ('browser','extension') or a.get('offline')),
            'Unexpected file response or missing offline status')
    return raw['finishedUTC']


def visits(plan,blank,questions,phase):
    rows=blank if phase=='cold' else ui_sample(blank)
    order=read(CLOSED)['coldOrder' if phase=='cold' else 'uiOrder']
    for r in rows:
        pid=r['page_id']
        if pid not in questions:
            continue
        for version in order[pid]:
            yield r,version,filename(r,version,phase),metadata(r,questions[pid],version,plan,phase)


def start():
    # A 429 on either blank visit closes further attempts for that platform.
    stopped={row['site'] for p in RAW.glob('*.json') if limited(row:=read(p))}
    return read(CLOSED)['sealedUTC'],stopped


def audit_order(plan,blank,questions,phase,previous,stopped):
    paths=set()
    for r,version,path,expected in visits(plan,blank,questions,phase):
        raw=read(path)
        attempts.check(path,expected,raw)
        previous=verify(raw,expected,previous)
        paths.add(path)
        require((r['site'] in stopped)==(raw['status']=='rate_limit_deferred'),'Rate limit mismatch')
        if limited(raw):
            stopped.add(r['site'])
    folder=PANEL if phase=='panel' else TRIALS
    attempts.inventory(folder,paths)
    return previous,stopped


async def collect(phase):
    plan=registered()
    blank,questions=seal(True)
    previous,stopped=start()
    if phase=='panel':
        previous,stopped=audit_order(plan,blank,questions,'cold',previous,stopped)
        import panel_trial
    else:
        require(phase=='cold','Unexpected study')
    signature=digest(REGISTRATION),digest(CLOSED)
    cold.SCRATCH.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cold.SCRATCH) as tmp:
        builds={v:prepare(Path(tmp)/v,v,d) for v,d in plan['archives'].items()}
        async with async_playwright() as pw:
            for r,version,path,expected in visits(plan,blank,questions,phase):
                if path.exists():
                    raw=read(path)
                else:
                    require(signature==(digest(REGISTRATION),digest(CLOSED)),'Registration changed')
                    when,fresh=attempts.reserve(path,expected)
                    raw=expected|dict(status='not_started',startedUTC=when)
                    if r['site'] in stopped:
                        raw['status']='rate_limit_deferred'
                    elif not fresh:
                        raw.update(status='error',error='Interrupted',exposureUnknown=True)
                    else:
                        try:
                            with tempfile.TemporaryDirectory(dir=tmp,ignore_cleanup_errors=True) as work:
                                args=(pw,Path(work),builds[version],r)
                                task=(cold.trial(*args,raw) if phase=='cold' else panel_trial.one(*args,r,raw))
                                await asyncio.wait_for(task,120)
                        except Exception as e:
                            raw.update(status='error',error=type(e).__name__)
                    raw.pop('fields',None)
                    raw['finishedUTC']=cold.utc()
                    # Use exclusive study writer via an adjacent temporary file.
                    write(path,raw)
                    print(r['page_id'],version,raw['status'],flush=True)
                attempts.check(path,expected,raw)
                previous=verify(raw,expected,previous)
                if limited(raw):
                    stopped.add(r['site'])
    registered()
    seal(True)
    last=audit_order(plan,blank,questions,'cold',*start())
    if phase=='panel':
        last=audit_order(plan,blank,questions,'panel',*last)
    require(last==(previous,stopped),'Study ended in an inconsistent state')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['cold','panel'])
    phase=parser.parse_args().phase
    with attempts.exclusive(OUT):
        asyncio.run(collect(phase))
