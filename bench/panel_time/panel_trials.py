"""Paired side-panel timings. Never advance, upload, autosave or submit.

The actual panel document runs its normal startup and click path. It is opened in
an inactive extension-origin tab beside the selected employer tab, because Chromium
headless does not expose native toolbar chrome as a Playwright locator.
"""
import argparse
import asyncio
import itertools
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

LOCAL=Path(__file__).resolve().parent
sys.path.insert(0,str(LOCAL.parent/'scale'))
from run import (ROOT,OUT,HERE,SCRATCH,PANEL,PERSON,OPTIONS,GRANTS,GUARD,PROBE,LIVE,SUBMIT,
                 lookup,load,trusted,locked,plain,archive,config,ms,sha,utc,read,dump,digest_file,partition)

REPORT=ROOT/'results/panel_time'
OLD,NEW='0.2.4','0.3.0'
SIZES={'Greenhouse':24,'Ashby':24,'Lever':12}
SEED='fieldwork-toolbar-crossover-2026-12-29-v1'
PANEL_READY="""()=>document.querySelector('#rescan:not(:disabled)') &&
   !document.querySelector('[data-action=cancel]') &&
   !!document.querySelector('#actions [data-action=fill],#actions [data-action=scan]')"""
# Observe only the controls of the extension. The ATS receives no timing hooks.
PREVIEW_CLOCK="""(() => {
  if(location.protocol!=='chrome-extension:'||location.pathname!=='/panel.html')return;
  const observer=new MutationObserver(()=>{
    if(document.querySelector('#actions [data-action=fill]:not(:disabled)')&&
       document.querySelector('#rescan:not(:disabled)')){
      window.elapsedPreview=performance.now();
      observer.disconnect();
    }
  });
  observer.observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled']})
})();"""
UI_TIMING="""()=>{
  const button=document.querySelector('#actions [data-action=fill]');
  window.clickCount=0;
  if(!button)return false;
  button.addEventListener('click',()=>{
    ++window.clickCount;
    const t=performance.now();
    const observer=new MutationObserver(()=>{
      if(!document.querySelector('[data-action=cancel]')&&!button.isConnected&&
         document.querySelector('#rescan:not(:disabled)')){
        window.elapsedAction=performance.now()-t;
        observer.disconnect();
      }
    });
    observer.observe(document.querySelector('#actions'),{subtree:true,childList:true});
  },{capture:true,once:true});
  return true
}"""


def choose():
    eligible={k:m for i in range(1,12) for k,m in locked(i).items()}
    groups=[]
    for site,n in SIZES.items():
        pool=[t for t in PANEL if t['site']==site and t['cohort']=='primary' and t['page_id'] in eligible]
        ranked=sorted(pool,key=lambda t:sha((SEED+'/'+t['employer_id']).encode()))
        assert len(ranked)>=n
        groups.append([dict(page_id=t['page_id'],site=site,order=[OLD,NEW] if i%2==0 else [NEW,OLD],
                            split=partition(t),**eligible[t['page_id']]) for i,t in enumerate(ranked[:n])])
    plan=[t for batch in itertools.zip_longest(*groups) for t in batch if t]
    assert len(plan)==len(set(x['page_id'] for x in plan))==60
    return dict(method='Alternating version order within each site, consecutive attempts, one browser at a time',
                seed=SEED,counts=SIZES,plan=plan)


def locked_plan():
    return {'runner':digest_file(Path(__file__)), 'plan':digest_file(LOCAL/'plan.json'),
            'archives':{v:config(v) for v in [OLD,NEW]}}


async def one(pw,tmp,ext,t,meta,r):
    ctx=await pw.chromium.launch_persistent_context(str(tmp/'profile'),channel='chromium',headless=True,
        viewport={'width':1440,'height':1040},service_workers='block',accept_downloads=False,
        ignore_default_args=['--disable-extensions'],args=OPTIONS+[
            f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    audit=r['audit']=dict(initialSubmitEvents=0,attempts=0,blocked=0,sealed=False,allowedCities=0,
                          allowedEducation=0,city=[],education=[],fileResponses=0)
    phase='blank'
    table={}

    async def route(rt):
        req=rt.request
        if req.method=='GET' and req.url.startswith(target.rsplit('/',1)[0]+'/') and req.frame==ui.main_frame:
            return await rt.continue_()
        if phase=='blank':
            if req.resource_type=='document' and (req.method!='GET' or not trusted(req.url)):
                return await rt.abort()
            if req.resource_type in ('image','media','font'):
                return await rt.abort()
            return await rt.continue_()
        if phase=='facts':
            family=await lookup(req)
            if family in ('city','education'):
                key='allowedCities' if family=='city' else 'allowedEducation'
                if audit[key]<(6 if family=='city' else 8) and phase=='facts':
                    table[req]=family
                    audit[key]+=1
                    return await rt.continue_()
        audit['blocked']+=1
        return await rt.abort()

    def record(resp):
        if resp.request in table:
            audit[table[resp.request]].append(dict(host=urlsplit(resp.url).hostname,status=resp.status))
    try:
        ctx.on('response',record)
        await ctx.add_init_script(GUARD)
        await ctx.route_web_socket('**/*',lambda ws:ws.close())
        if not ctx.service_workers:
            await ctx.wait_for_event('serviceworker',timeout=20000)
        worker=next(x for x in ctx.service_workers if x.url.startswith('chrome-extension://'))
        target=worker.url.rsplit('/',1)[0]+'/panel.html'
        # Place the same synthetic profile into extension storage before the visit.
        # No document is stored. There is no content script at page load.
        await worker.evaluate('p=>chrome.storage.local.set({profile:p})',PERSON)
        pg=ctx.pages[0]
        ui=await ctx.new_page()
        await ui.add_init_script(PREVIEW_CLOCK)
        await ui.set_viewport_size({'width':368,'height':940})
        await ctx.route('**/*',route)
        await pg.bring_to_front()
        r['browser']=ctx.browser.version
        r['status']=await load(pg,t,r)
        r.pop('fields',None)
        if r['status']!='application':
            return
        url=pg.url
        if not trusted(url) or r['resolved']!=meta.get('resolved',r['resolved']) or len(ctx.pages)!=2:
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
        await ui.goto(target,wait_until='domcontentloaded',timeout=16000)
        try:
            await ui.wait_for_function(PANEL_READY,polling=25,timeout=24000)
        except Exception:
            r['startup']=await ui.evaluate("()=>({actions:document.querySelector('#actions')?.innerText,loaded:document.readyState,heading:document.querySelector('h1')?.innerText})")
            raise
        ready=await ui.evaluate(UI_TIMING)
        r['scanWithDriverMs']=ms(start)
        if not ready or not await ui.locator('#actions [data-action=fill]').is_enabled():
            r['status']='no_fill_action'
            return
        r['scanMs']=round(await ui.evaluate('()=>window.elapsedPreview'))
        if (pg.url!=url or len(ctx.pages)!=2 or ui.url!=target or
                await pg.evaluate('()=>window.testBlockedSubmissions')):
            r['status']='guard_failure'
            return
        r['started']=True
        start=time.perf_counter()
        # Exactly one click inside the extension UI. No site action buttons.
        await ui.locator('#actions [data-action=fill]').evaluate('btn=>btn.click()',timeout=9500)
        await ui.wait_for_function('()=>Number.isFinite(window.elapsedAction)',polling=25,timeout=38000)
        r['clickToResultMs']=ms(start)
        r['panelActionMs']=round(await ui.evaluate('()=>window.elapsedAction'))
        audit['fillClicks']=await ui.evaluate('()=>window.clickCount')
        r['renderedResult']=await ui.evaluate("()=>!!document.querySelector('#summary .summary') && /filled/i.test(document.querySelector('#summary h1')?.textContent||'')")
        r['machineMs']=r['scanMs']+r['panelActionMs']
        if ui.url!=target or pg.url!=url:
            r['status']='invalid_run'
            return
        await pg.evaluate('()=>document.activeElement?.blur()')
        for key,review,wait in [('early','earlyReview',450),('after','afterReview',1300)]:
            await pg.wait_for_timeout(wait)
            r[key]=plain(await pg.evaluate(LIVE))
            r[review]=await pg.evaluate('()=>reviewState()')
        r['observedMs']=ms(start)
        r['finalSubmitVisible']=bool(await pg.evaluate(SUBMIT))
        audit['samePage']=pg.url==url and ui.url==target and len(ctx.pages)==2
        audit['attempts']=await pg.evaluate('()=>window.testBlockedSubmissions')
        audit['cityEvents']=await pg.evaluate('()=>window.witnessedLocations')
        audit['eventTypes']=await pg.evaluate('()=>window.testGuardInitial')
        r['status']='ran' if audit['samePage'] and not audit['attempts'] and r['renderedResult'] and audit['fillClicks']==1 else 'invalid_run'
    finally:
        phase='close'
        try:
            await ctx.set_offline(True)
        finally:
            await ctx.close()


def unpack(root,version):
    with zipfile.ZipFile(archive(version)) as z:
        z.extractall(root)
    ext=root/'extension'
    file=ext/'manifest.json'
    m=read(file)
    assert m['version']==version
    m['host_permissions']=GRANTS
    file.write_text(json.dumps(m))
    return ext


async def run(args):
    SCRATCH.mkdir(parents=True,exist_ok=True)
    if args.pilot:
        out=args.pilot
        plan=[{'page_id':pid,'order':[OLD]} for pid in ['FA001','FL002','FG001']]
        sample={t['page_id']:t for t in read(HERE.parent/'fresh/sample.json')}
    else:
        assert read(LOCAL/'plan.json')==choose()
        plan=read(LOCAL/'plan.json')['plan']
        sample={t['page_id']:t for t in PANEL}
        out=REPORT
        lock=locked_plan()
        if (out/'lock.json').exists():
            assert read(out/'lock.json')==lock
        else:
            dump(out/'lock.json',lock)
    stopped=set()
    for path in out.glob('v*/*.json'):
        prior=read(path)
        if limited(prior):
            stopped.add(prior['site'])
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        root=Path(tmp)
        builds={v:unpack(root/v,v) for v in ([OLD] if args.pilot else [OLD,NEW])}
        async with async_playwright() as pw:
            for pair in plan:
                pid=pair['page_id']
                t=sample[pid]
                for v in pair['order']:
                    file=out/('v'+v)/(pid+'.json')
                    if file.exists():continue
                    r=dict(page_id=pid,site=t['site'],employer=t['employer'],version=v,startedUTC=utc(),split=pair.get('split'),
                           status='not_started',oracle_sha256=pair.get('oracle_sha256'))
                    if t['site'] in stopped:
                        r['status']='rate_limit_deferred'
                    else:
                        try:
                            with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as d:
                                await asyncio.wait_for(one(pw,Path(d),builds[v],t,pair,r),timeout=128)
                        except Exception as ex:
                            if args.pilot:
                                import traceback
                                traceback.print_exc(limit=4)
                            r.update(status='error',error=type(ex).__name__)
                    r.pop('fields',None)
                    r['finishedUTC']=utc()
                    if limited(r):
                        stopped.add(t['site'])
                    dump(file,r)
                    print(pid,v,r['status'],r.get('scanMs'),r.get('panelActionMs'),flush=True)
        if not args.pilot:
            assert lock==locked_plan()


def limited(r):
    return r.get('http')==429 or any(x.get('status')==429 for k in ['city','education'] for x in r.get('audit',{}).get(k,[]))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan',action='store_true')
    mode.add_argument('--pilot',type=Path)
    mode.add_argument('--run',action='store_true')
    args=parser.parse_args()
    if args.plan:
        dump(LOCAL/'plan.json',choose())
    else:
        asyncio.run(run(args))
