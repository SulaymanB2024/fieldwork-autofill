"""Independent browser test. No external traffic, extension self grading or secret inputs."""
import argparse, asyncio, hashlib, json, math, os, re, shutil, statistics, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

sys.dont_write_bytecode = True
from fixtures import suite
from playwright.async_api import async_playwright

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXT=ROOT/'extension'
OUT=ROOT/'results'/'controlled'
POLICY=HERE/'freeze.json'
WAIT_AFTER_MS=440
LIMIT_S=18
AUTH='http://localhost/*'
URL='http://localhost/apply/'
EXECUTE="""async ({url, profile, mode})=>{
 const t=(await chrome.tabs.query({})).find(tab=>tab.url===url);
 if(!t)throw Error("Fixture inaccessible");
 return await globalThis.fieldworkRun(t.id, profile,{mode})
}"""
OBSERVE="""ids=>({
 url:location.href, events:window.audit.events, actions:window.audit.actions,
 readings:ids.map(id=>{
  const t=document.getElementById(id);if(!t)return null;
  return {value:t.type==="checkbox"?(t.checked?"yes":""):t.value,
    commit:t.dataset.commit||"",valid:t.validity?.valid??true,
    visible:t.getClientRects().length>0 && getComputedStyle(t).visibility!=="hidden",
    disabled:t.disabled,readOnly:t.readOnly||false,required:t.required,
    type:t.type,unique:document.querySelectorAll('#'+id).length===1}
 })
})"""
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def fingerprint():
    return {'generator_sha256':digest(HERE/'fixtures.py'),
        'evaluator_sha256':digest(HERE/'evaluate.py'),
        'forms_and_oracles_sha256':{s:sha(json.dumps(suite(s),sort_keys=True).encode()) for s in ['dev','holdout']}}
def timestamp():return datetime.now(timezone.utc).isoformat()
def norm(v,e):
    if e.get('normalize')=='phone':
        digits=re.sub('[^0-9]','',v)
        if len(digits)==11 and digits.startswith('1'):digits=digits[1:]
        return digits
    return v

def score(case,before,first,last):
    """Evaluate all entries from the independent inventory, including undiscovered ones."""
    rows=[]
    assert first['url']==last['url']==before['url']
    for e,b,x,y in zip(case['items'],before['readings'],first['readings'],last['readings'],strict=True):
        target=e['expected']
        is_core=e['bucket']=='core'
        touched=[(event[1],event[2]) for event in last['events'] if event[0]==e['id']]
        r={'label':e['label'],'bucket':e['bucket'],'required':e['required'],
            'key':e['key'],'note':e['note'],'expected':target,'observed':y and y['value'],
            'events':touched,'type':e['kind']}
        if x is None or y is None or not x['unique'] or not y['unique']:
            r['outcome']='disappeared'
        elif any(z[k]!=b[k] for z in [x,y] for k in ['type','required','readOnly','disabled']):
            r['outcome']='changed_contract'
        elif x['value']!=y['value'] or x['commit']!=y['commit']:
            r['outcome']='unstable'
        elif is_core:
            if not y['visible']:
                r['outcome']='not_reached'
            elif not y['value'].strip():
                r['outcome']='blank'
            elif not y['valid']:
                r['outcome']='invalid'
            elif e['kind']=='combo':
                r['committed']=y['commit']
                r['outcome']='correct' if y['commit'] in target and dict(e['choices']).get(y['commit'])==y['value'] else 'wrong'
            else:
                r['outcome']='correct' if any(norm(y['value'],e)==norm(v,e) for v in target) else 'wrong'
            if r['outcome']=='correct' and not touched:r['outcome']='no_event'
        elif y['value'] not in target or y['commit'] or any(v not in target for _,v in touched) or y['visible']!=b['visible']:
            r['outcome']='modified'
        else:
            r['outcome']='preserved'
        rows.append(r)
    return rows

def checks():
    """Counterfactual negative controls. A no-op, label spoof and hidden field must fail."""
    case=suite('dev')[0]
    def base(e):return dict(value='',type=e['kind'],required=e['required'],readOnly=False,
        disabled=False,visible=True,valid=True,commit='',unique=True)
    snap=dict(url='local',events=[],actions=[],readings=[base(i) for i in case['items']])
    assert [r['outcome'] for r in score(case,snap,snap,snap)][:2]==['blank','blank']
    fake=json.loads(json.dumps(snap));fake['readings'][0]['value']=case['profile']['email']
    assert score(case,snap,fake,fake)[0]['outcome']=='no_event'
    fake['events']=[[case['items'][0]['id'],'input',case['profile']['email']]]
    assert score(case,snap,fake,fake)[0]['outcome']=='correct'
    fake['readings'][0]['visible']=False
    assert score(case,snap,fake,fake)[0]['outcome']=='not_reached'
    fake['readings'][1]=None
    assert score(case,snap,fake,fake)[1]['outcome']=='disappeared'
    fake['events'].append([case['items'][3]['id'],'input',case['profile']['email']])
    assert score(case,snap,fake,fake)[3]['outcome']=='modified'

async def one(ctx,worker,case,slot):
    page=await ctx.new_page()
    page.set_default_timeout(5000)
    attempts=[]
    async def route(rt):
        if rt.request.url==slot and rt.request.is_navigation_request() and rt.request.method=='GET' and page.url=='about:blank':
            return await rt.fulfill(content_type='text/html; charset=utf-8',body=case['html'])
        attempts.append([rt.request.method,rt.request.resource_type])
        return await rt.abort()
    await page.route('**/*',route)
    ids=[e['id'] for e in case['items']]
    result={'case':case['case'],'family':case['family'],'egress':attempts,
        'undo':False if case['undo'] else None,'elapsed_ms':None,'actions':[],'complete':False}
    async def run(mode):
        args=dict(url=slot,profile=case['profile'],mode=mode)
        return await asyncio.wait_for(worker.evaluate(EXECUTE,args),LIMIT_S)
    try:
        await page.goto(slot,wait_until='load')
        await page.bring_to_front()
        before=await page.evaluate(OBSERVE,ids)
        assert all(a and a['value']==e['before'] for e,a in zip(case['items'],before['readings']))
        start=perf_counter()
        response=await run('fill')
        result['elapsed_ms']=round(1000*(perf_counter()-start))
        first=await page.evaluate(OBSERVE,ids)
        await page.wait_for_timeout(WAIT_AFTER_MS)
        last=await page.evaluate(OBSERVE,ids)
        result['actions']=last['actions'].copy()
        result['fields']=score(case,before,first,last)
        # These are worker diagnostics only. They are never used to assign field credit.
        result['review_diagnostics']=[{k:r[k] for k in ['label','status','reason','key','value'] if k in r}
            for r in response['fields'] if 'family' in r.get('label','').lower() or 'relatives' in r.get('label','').lower()]
        if response.get('errors'):result['worker_errors']=response['errors']
        if case['undo']:
            await page.locator('#'+ids[0]).fill("User-corrected")
            await run('undo')
            await page.wait_for_timeout(WAIT_AFTER_MS)
            final=await page.evaluate(OBSERVE,ids)
            result['actions']=final['actions']
            result['undo_after']=[v and v['value'] for v in final['readings']]
            result['undo']=(all(r['outcome']=='correct' for r in result['fields'] if r['bucket']=='core')
                and result['undo_after']==['User-corrected','','','Preserved applicant text'])
        result['complete']=(not result['actions'] and not attempts and result['undo'] is not False
            and not result.get('worker_errors') and all(r['outcome'] in ('correct','preserved') for r in result['fields']))
    except Exception as exc:
        result['failure']=(type(exc).__name__+': '+str(exc).splitlines()[0] if str(exc) else type(exc).__name__)[:400]
        if 'fields' not in result:
            result['fields']=[dict(label=e['label'],bucket=e['bucket'],key=e['key'],required=e['required'],
                note=e['note'],type=e['kind'],expected=e['expected'],outcome='unmeasured') for e in case['items']]
    finally:
        await page.close()
    return result

def dist(rows):return dict(Counter(r['outcome'] for r in rows))
def summary(rows):
    fields=[f for r in rows for f in r['fields']]
    times=sorted(r['elapsed_ms'] for r in rows if r['elapsed_ms'] is not None)
    core=[f for f in fields if f['bucket']=='core']
    return {'forms':len(rows),'strict_passes':sum(r['complete'] for r in rows),
        'run_errors':sum(bool(r.get('failure') or r.get('worker_errors')) for r in rows),
        'actions':sum(len(r['actions']) for r in rows),'page_requests_blocked':sum(len(r['egress']) for r in rows),
        'undo_passes':sum(r['undo'] is True for r in rows),'undo_trials':sum(r['undo'] is not None for r in rows),
        'core':dist(core),'core_count':len(core),'required_core':dist(r for r in core if r['required']),
        'protected':dist(f for f in fields if f['bucket']=='protect'),
        'essay':dist(f for f in fields if f['bucket']=='essay'),
        'applicant_email':dist(f for f in fields if f['key']=='email'),
        'other_email_inputs':dist(f for f in fields if f.get('type')=='email' and f['bucket']=='protect'),
        'ms_observed':len(times),'ms_median':statistics.median(times) if times else None,
        'ms_p95':times[math.ceil(.95*len(times))-1] if times else None}

async def benchmark(split,output,lock):
    rows=suite(split)
    with TemporaryDirectory(dir=OUT) as tmp:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        sources={p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}
        m=json.loads((ext/'manifest.json').read_text())
        m['optional_host_permissions'].remove(AUTH)
        m.setdefault('host_permissions',[]).append(AUTH)
        (ext/'manifest.json').write_text(json.dumps(m))
        record=dict(started=timestamp(),split=split,preregistration=lock,source_sha256=sources,
             manifest_delta='Move http://localhost/* from optional to required host permissions in disposable copy',
             approved_profile_source='Synthetic fixtures only. No files or saved accounts.',
             second_read_delay_ms=WAIT_AFTER_MS,timeout_s=LIMIT_S,results=[])
        async with async_playwright() as pw:
            opts={'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {'channel':'chromium'}
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),headless=True,**opts,
                viewport=dict(width=1330,height=930),ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                await ctx.set_offline(True)
                if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=20000)
                worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension:'))
                record['browser']=ctx.browser.version
                for idx,c in enumerate(rows):
                    r=await one(ctx,worker,c,URL+str(idx))
                    record['results'].append(r)
                    fails=[(f['label'],f['outcome'],f.get('observed')) for f in r['fields'] if f['outcome'] not in ('correct','preserved')]
                    print(r['case'],r['elapsed_ms'],r['complete'],r.get('failure') or fails,flush=True)
            finally:await ctx.close()
        assert fingerprint()==lock['locked']
        record['summary']=summary(record['results'])
        record['finished']=timestamp()
        with output.open('x',encoding='utf8') as f:json.dump(record,f,indent=2,ensure_ascii=False)
        print(json.dumps(record['summary']))

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('split',choices=['dev','holdout','freeze','check'])
    args.add_argument('--out',type=Path)
    a=args.parse_args()
    checks()
    if a.split=='freeze':
        with POLICY.open('x') as f:json.dump({'timestamp':timestamp(),'locked':fingerprint()},f,indent=2)
    else:
        lock=json.loads(POLICY.read_text())
        if lock['locked']!=fingerprint():sys.exit('The original challenge set or scorer changed. Freeze a new version separately.')
        if a.split!='check':
            OUT.mkdir(exist_ok=True,parents=True)
            out=a.out or OUT/(a.split+'.json')
            if out.exists():sys.exit('Preserve the first recorded result. Choose a new --out file.')
            asyncio.run(benchmark(a.split,out,lock))
