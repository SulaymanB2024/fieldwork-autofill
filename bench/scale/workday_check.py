"""Public Workday reach + isolated first-screen facts, using the archived 0.2.4."""
from pathlib import Path
import os, asyncio, sys, json, tempfile, zipfile, hashlib, shutil, statistics
from collections import Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'results'/'scale'/'workday'
WD=ROOT/'bench'/'workday'
sys.path.insert(0,str(WD))
import discover,guest
TEMP=Path(os.environ.get('FIELDWORK_TEMP',ROOT/'.runtime/scale'))
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,o):
    with p.open('x') as f:json.dump(o,f,ensure_ascii=False,indent=1);f.write('\n')
assert sha(HERE/'sample.json')=='9eb1ddd2d5191b8759a1eb6d8d6f3110d5df954a1c277819200b99a6f3d82a46'
panel=[t for t in read(HERE/'sample.json') if t['site']=='Workday']
assert len(panel)==len({r['employer_id'] for r in panel})==60
def lock():
    return {str(p.relative_to(ROOT)):sha(p) for p in [HERE/'sample.json',HERE/'workday_check.py',WD/'guest.py',WD/'discover.py',WD.parent/'live/guard.js',WD.parent/'fresh/profile.json',ROOT/'versions/0.2.4.zip']}
def rows(attempt):
    return [read(p) for p in sorted(OUT.glob(attempt+'-SW*.json'))]
def rescan(status):return status in ['error','unconfirmed','http_error']
def resolved():
    first=rows('first');again=rows('retry')
    assert {r['page_id'] for r in first}=={t['page_id'] for t in panel}
    assert {r['page_id']for r in again}=={r['page_id']for r in first if rescan(r['status'])}
    return {x['page_id']:x for x in first+again}
async def run():
    TEMP.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'lock.json').exists():assert read(OUT/'lock.json')==lock()
    else:save(OUT/'lock.json',lock())
    os.environ.pop('WORKDAY_GUEST_ONLY',None)
    async with discover.async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking','--disable-sync','--disable-quic'])
        try:
            for attempt,limit in [('first',25),('retry',50)]:
                os.environ['WORKDAY_WAIT_SECONDS']=str(limit)
                for t in panel:
                    key=t['page_id']
                    path=OUT/(attempt+'-'+key+'.json')
                    if path.exists():continue
                    if attempt=='retry' and not rescan(read(OUT/('first-'+key+'.json'))['status']):continue
                    row=await discover.test(browser,t)
                    if row.get('error'):row['error']=row['error'].split(':')[0][:45]
                    save(path,row)
                    print(key,attempt,row['status'],row.get('elapsedMs'),flush=True)
        finally:await browser.close()
    guests=[x for x in resolved().values() if x['status']=='guest_form']
    os.environ.update(WORKDAY_WAIT_SECONDS='65',WORKDAY_GUEST_ONLY='1')
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        folder=Path(tmp)
        with zipfile.ZipFile(ROOT/'versions/0.2.4.zip') as z:z.extractall(folder)
        save(folder/'panel.json',panel)
        shutil.copyfile(WD/'guest.py',folder/'guest.py')
        guest.HERE=folder;guest.ROOT=folder;guest.OUT=OUT
        for t in guests:
            key=t['page_id'];path=OUT/('fill-'+key+'.json')
            if not path.exists():await guest.main(key,path.stem)
    save(OUT/'summary.json',score())
def score():
    assert read(OUT/'lock.json')==lock()
    access=resolved();trials=rows('fill')
    assert {t['page_id'] for t in trials}=={k for k,v in access.items() if v['status']=='guest_form'}
    assert not any(r.get('dataEntered') or r.get('filesProvided') or r.get('applicationSubmitted') for r in rows('first')+rows('retry'))
    with zipfile.ZipFile(ROOT/'versions/0.2.4.zip') as z:
        src={Path(k).name:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.endswith('.js')}
    for t in trials:
        assert t['source']==src and t['profile_digest']==sha(guest.PROFILE)
        assert t['scorer_digest']==sha(WD/'guest.py') and not t['issued_next']
        check=guest.score(t)
        for k,v in check.items():
            if k=='unplannedChanges':assert sorted(v)==sorted(t['score'][k])
            else:assert t['score'][k]==v
        if t['applicant_data_entered']:
            assert t['offline'] and t['sameDocument'] and not (t['newResponses'] or t['advanceAttempts'] or t['submitAttempts'])
    ok=[t for t in trials if t['status']=='ran']
    return dict(version='0.2.4',draw=len(panel),access=dict(Counter(t['status'] for t in access.values())),accessRetries=len(rows('retry')),
        guestAttempts=len(trials),firstStepsObserved=len(ok),eligibleFirstScreenFields=len(trials)*len(guest.EXPECT),
        correct=sum(x['score']['correct'] for x in ok),completeKnown=sum(x['score']['correct']==len(guest.EXPECT) and not x['score']['unplannedChanges'] for x in ok),
        unexpected=sum(len(x['score']['unplannedChanges'])for x in ok),
        medianWorkerMs=statistics.median(x['workerMs'] for x in ok) if ok else None,advanced=0,submitted=0,finalReviewRate=None,
        pages=[dict(page_id=k,employer=v['employer'],url=v['url'],status=v['status'])for k,v in access.items()],
        firstSteps=[{k:r.get(k) for k in ('page_id','status','score','workerMs')} for r in trials])
if __name__=='__main__':
    if '--run' in sys.argv:asyncio.run(run())
    result=score()
    assert result==read(OUT/'summary.json')
    print({k:v for k,v in result.items() if k not in ['pages','firstSteps']})
