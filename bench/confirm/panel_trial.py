"""Run the original paired click path with extra checks of timing and completion.

Forked from bench/panel_time/panel_trials.py because its original protocol is
immutable. Network policy and the waits on either side of Fill stay the same.
"""
import time
from urllib.parse import urlsplit
from bench.panel_time.panel_trials import (OPTIONS,GUARD,PERSON,PROBE,LIVE,SUBMIT,
    PANEL_READY,PREVIEW_CLOCK,UI_TIMING,lookup,load,trusted,plain,ms)

# An enabled Scan can appear for a moment before startup inspection.
# Use the same completed-scan condition in both builds. A genuine terminal
# Scan without Fill is retained as no_fill_action.
PANEL_DONE = """()=>typeof lastAction!=='undefined'&&lastAction==='scan'&&
    !busy&&(""" + PANEL_READY + """)()"""

FINISH="""()=>({
  rendered:!!document.querySelector('#summary .summary')&&/filled/i.test(document.querySelector('#summary h1')?.textContent||''),
  settled:!busy&&lastAction==='fill'&&Array.isArray(data?.fields),
  cancelled:data?.cancelled===true,interrupted:data?.interrupted===true,
  submissionBlocked:data?.blockedSubmission===true,errors:data?.errors?.length??null
})"""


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
            await ui.wait_for_function(PANEL_DONE,polling=25,timeout=24000)
        except Exception:
            r['startup']=await ui.evaluate("()=>({actions:document.querySelector('#actions')?.innerText,loaded:document.readyState,heading:document.querySelector('h1')?.innerText})")
            raise
        ready=await ui.evaluate(UI_TIMING)
        if not ready or not await ui.locator('#actions [data-action=fill]').is_enabled():
            r['status']='no_fill_action'
            return
        r['scanMs']=round(await ui.evaluate('()=>window.elapsedPreview'))
        r['scanWithDriverMs']=ms(start)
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
        evidence=r['conclusion']=await ui.evaluate(FINISH)
        r['renderedResult']=evidence['rendered']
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
        healthy=(evidence['settled'] and not evidence['cancelled'] and not evidence['interrupted']
                 and not evidence['submissionBlocked'] and evidence['errors']==0 and
                 all(r[k]['online'] and r[k]['submitEvents']==0 for k in ('earlyReview','afterReview')))
        r['status']='ran' if (audit['samePage'] and not audit['attempts'] and r['renderedResult']
                              and audit['fillClicks']==1 and healthy) else 'invalid_run'
    finally:
        phase='close'
        try:
            await ctx.set_offline(True)
        finally:
            await ctx.close()
