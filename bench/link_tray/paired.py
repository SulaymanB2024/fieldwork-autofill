"""Counterbalanced offline shortcut, no-save editor and direct clipboard comparisons."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
from statistics import median
import sys
import tempfile
import time
from stage import BASE,ROOT,HERE,digest,prepare

HOST='https://fixture.invalid'
ARMS=('editor','tray','paste','fetch')
PROFILE=dict(firstName='Lee',linkedin='https://network.example.invalid/in/lee',
             github='https://code.example.invalid/lee',website='https://studio.example.invalid/home',
             portfolio='https://studio.example.invalid/design/blue')
TASKS={'linkedin':'Professional profile URL','github':'Work examples URL',
       'website':'Your showcase link','portfolio':'Your gallery link'}
CYCLES=4
PANEL="""()=>{
  window.proof={trusted:true,gestures:[],count:0};
  for(const name of ['click','change'])addEventListener(name,e=>{
    const el=e.target;
    if(name==='change'){
      if(el.matches('select[data-link]')){
        proof.gestures.push('choose');proof.trusted&&=e.isTrusted;
      }
      return
    }
    if(el.closest('details.answer > summary'))proof.gestures.push('open');
    else if(el.matches('[data-remember]'))proof.gestures.push('forget');
    else if(el.closest('[data-action^="once:"],[data-action^="apply:"]')){
      proof.gestures.push('confirm');proof.count++;
      const start=performance.now();
      const observer=new MutationObserver(()=>{
        if(!busy&&!document.querySelector('#rescan').disabled&&
           document.querySelector('#notification').textContent==='Answer confirmed.'){
          proof.wait=Math.round(100*(performance.now()-start))/100;
          observer.disconnect();
        }
      });
      observer.observe(document.body,{subtree:true,childList:true,attributes:true});
    } else return;
    proof.trusted&&=e.isTrusted;
  },true);
}"""
OBSERVE="""()=>({
  ...stats,offline:!navigator.onLine,valid:target.validity.valid,answer:target.value,
  unchanged:document.querySelector('#other').value==='Leave alone',controls:document.forms[0].elements.length
})"""


def markup(key):
    return (f'<!doctype html><meta charset="utf-8"><form><label for=q1>{TASKS[key]}</label>'
            '<input id=q1 type=url placeholder="https://" autocomplete=url required>'
            '<label for=other>Other detail</label><input id=other value="Leave alone"></form>'
            """<script>
    const target=document.querySelector('#q1');
    window.stats={events:0,pastes:0,submitted:0,trustedPaste:false};
    let start;
    target.addEventListener('paste',e=>{
      stats.pastes++;stats.trustedPaste=e.isTrusted;start=performance.now()
    });
    target.addEventListener('input',e=>{
      stats.events++;if(start!=null)stats.pasteMs=Math.round(100*(performance.now()-start))/100;
    });
    addEventListener('submit',e=>{e.preventDefault();stats.submitted++},true);
    </script>""")


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def schedule(cycles):
    # Four-arm balanced Latin square. All orders per task.
    for n in range(cycles):
        for i,key in enumerate(TASKS):
            for offset in (0,1,3,2):
                yield [n,key,ARMS[(n+i+offset)%4]]


def validate(key,arm,row):
    require(row['before']=='','Target already occupied')
    r=row['action']
    native=arm in ('paste','fetch')
    for state in (row['early'],row['late']):
        require(state['valid'] and state['answer']==PROFILE[key] and state['unchanged'] and
                state['controls']==2 and state['events']==1 and state['submitted']==0 and
                state['pastes']==int(native) and state['trustedPaste']==native and state['offline'],
                'Unexpected effect on the application')
    require(row['early']==row['late'] and row['savedUnchanged'] and row['samePage'],'Unstable result or storage')
    require(0<=r['wait']<=20000 and r['wait']<=row['driverMs']+1,'Inconsistent clocks')
    if native:
        require(r==dict(wait=row['late']['pasteMs'],copied=arm=='fetch'),'Unexpected native result')
    else:
        events=['confirm'] if arm=='tray' else ['open','choose','forget','confirm']
        require(r['trusted'] and r['count']==1 and r['gestures']==events and r['verified'] and row['undo'],
                'Missing panel action, receipt, trusted input, or Undo')


async def trial(state,load_fixture,n,key,arm):
    endpoint,app,ui,fixtures=state
    ctx=app.context
    sw=ctx.service_workers[0]
    await ui.goto('about:blank')
    url=HOST+f'/{key}/{n}/{arm}'
    fixtures[url]=markup(key)
    await load_fixture(app,url)
    before=await app.locator('#q1').input_value()
    stored=await sw.evaluate('()=>chrome.storage.local.get(null)')
    require(stored=={'profile':PROFILE,'memory':[]},'Unexpected state before task')
    if arm in ('editor','tray'):
        await ui.goto(endpoint)
        await ui.wait_for_function("()=>typeof busy!=='undefined'&&!busy&&lastAction==='scan'&&data?.fields?.length===2",
                                   polling=20,timeout=6000)
        await ui.evaluate(PANEL)
        tray=ui.locator('.linkTray button')
        require(await tray.count()==(4 if arm=='tray' else 0),'Tray eligibility changed')
        start=time.monotonic()
        if arm=='editor':
            await ui.locator('details.answer > summary').click()
            select=ui.locator('select[data-link]')
            # A single trusted type-ahead key after focusing the native menu.
            await select.focus()
            await ui.keyboard.press(key[0])
            require(await select.input_value()==key,'Menu chose a different link')
            remember=ui.locator('[data-remember]')
            require(await remember.is_checked(),'Baseline memory default changed')
            await remember.click()
            button=ui.locator('[data-action^="apply:"]')
        else:
            button=ui.locator(f'[data-action^="once:"][data-action$=":{key}"]')
            require(await button.locator('bdi').text_content()==PROFILE[key],'Link preview mismatch')
        await button.click()
        await ui.wait_for_function('()=>proof.wait!=null',polling=15,timeout=6000)
        action=await ui.evaluate("""()=>({...proof,verified:!busy&&!data?.blockedSubmission&&
          !data?.cancelled&&!data?.interrupted&&!data?.errors?.length&&!data?.blocked?.length&&
          data.fields.filter(f=>f.status==='filled').length===1})""")
    else:
        # The browser is the disposable Chromium process. Only an explicitly seeded fictional
        # URL can be pasted. No clipboard reads or OS commands occur in this benchmark.
        await ctx.grant_permissions(['clipboard-write'],origin=HOST)
        await app.evaluate('value=>navigator.clipboard.writeText(value)',PROFILE[key] if arm=='paste'
                           else 'https://blank.example.invalid/')
        start=time.monotonic()
        if arm=='fetch':
            source=await ctx.new_page()
            try:
                await source.set_content('<input id=link readonly>')
                await source.bring_to_front()
                await source.locator('input').evaluate('(e,v)=>{e.value=v;e.focus()}',PROFILE[key])
                await source.keyboard.press('Control+a')
                await source.keyboard.press('Control+c')
            finally:
                await source.close()
            await app.bring_to_front()
        await app.locator('#q1').click()
        await app.keyboard.press('Control+v')
        await app.wait_for_function('()=>stats.pasteMs!=null',timeout=3500)
        action=dict(wait=await app.evaluate('stats.pasteMs'),copied=arm=='fetch')
    driver=round(1000*(time.monotonic()-start),2)
    await app.evaluate('()=>document.activeElement?.blur()')
    early=await app.evaluate(OBSERVE)
    await app.wait_for_timeout(320)
    late=await app.evaluate(OBSERVE)
    row=dict(before=before,action=action,driverMs=driver,early=early,late=late,
             samePage=app.url==url,savedUnchanged=await sw.evaluate('()=>chrome.storage.local.get(null)')==stored)
    if arm in ('editor','tray'):
        await ui.locator('[data-action=undo]').click()
        await ui.wait_for_function("()=>!busy&&lastAction==='undo'",timeout=6000)
        undo=await app.evaluate(OBSERVE)
        row['undo']=undo['answer']=='' and undo['unchanged'] and undo['submitted']==0 and \
            await sw.evaluate('()=>chrome.storage.local.get(null)')==stored
    validate(key,arm,row)
    return row


def files():
    paths=[Path(__file__),HERE/'stage.py',HERE/'sources.json',HERE/'link-tray.patch',
           HERE.parent/'navigation/browser.py',HERE.parent/'navigation/protocol.py']
    return {str(p.relative_to(ROOT)):digest(p) for p in paths}


def description(rows,cycles):
    require([r['assignment'] for r in rows]==list(schedule(cycles)),'Assignments changed')
    results={a:[] for a in ARMS}
    for r in rows:
        _,key,arm=r['assignment']
        validate(key,arm,r)
        results[arm].append(r['action']['wait'])
    stats={a:dict(n=len(t),medianMs=round(median(t),2),maxMs=max(t),totalMs=round(sum(t),2))
           for a,t in results.items()}
    # Include Playwright's overhead explicitly. Do not mix these times with the page event clocks.
    automated={a:round(median(r['driverMs'] for r in rows if r['assignment'][-1]==a),2) for a in ARMS}
    direct=[t-b for t,b in zip(results['tray'],results['paste'],strict=True)]
    diff=[t-b for t,b in zip(results['tray'],results['editor'],strict=True)]
    return dict(verified=len(rows),byArm=stats,driverWithAutomationMedianMs=automated,
                trayMinusEditorMedianMs=round(median(diff),2),
                trayMinusReadyClipboardMedianMs=round(median(direct),2),
                trayWaitLowerThanEditor=sum(x<0 for x in diff),
                metric='Final trusted activation to panel verification or paste event to native input. '
                       'A shorter native clock excludes verification. Retrieval time and human gestures are unmeasured.')


def verify(path):
    doc=json.loads(path.read_text())
    require(doc['scripts']==files() and doc['base']==digest(BASE) and doc['cycles']==CYCLES
            and not doc['pilot'],'Wrong build, scripts or sample')
    with tempfile.TemporaryDirectory() as tmp:
        from stage import tree
        original,prototype=prepare(Path(tmp),'link-tray')
        require([d['sources'] for d in doc['builds']]==[tree(original),tree(prototype)] and
                len({d['browser'] for d in doc['builds']})==1,'Installed sources changed')
    require(description(doc['rows'],CYCLES)==doc['summary'],'Summary changed')
    print(json.dumps(doc['summary']))


async def study(out,pilot):
    from playwright.async_api import async_playwright
    sys.path.insert(0,str(HERE.parent/'navigation'))
    import browser
    browser.HOST=HOST
    require(not out.exists(),'Choose an empty output path')
    cycles=1 if pilot else CYCLES
    doc=dict(scripts=files(),pilot=pilot,cycles=cycles,base=None if pilot else digest(BASE),builds=[],rows=[])
    async with async_playwright() as pw,AsyncExitStack() as stack:
        work=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        arms=prepare(work,'link-tray',ROOT/'extension' if pilot else BASE)
        states=[]
        for source in arms:
            dest=work/(source.name+'-installed')
            dest.mkdir()
            ctx,meta,state=await browser.setup(pw,dest,source)
            stack.push_async_callback(ctx.close)
            ctx.set_default_timeout(6000)
            await ctx.service_workers[0].evaluate('profile=>chrome.storage.local.set({profile,memory:[]})',PROFILE)
            doc['builds'].append(meta)
            states.append(state)
        for assignment in schedule(cycles):
            print(*assignment,flush=True)
            i=int(assignment[2]=='tray')
            row=await trial(states[i],browser.load_fixture,*assignment)
            doc['rows'].append(dict(assignment=assignment,**row))
    doc['summary']=description(doc['rows'],cycles)
    out.parent.mkdir(exist_ok=True,parents=True)
    with out.open('x') as f:
        json.dump(doc,f,indent=1)
    if not pilot:
        verify(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    outputs=parser.add_mutually_exclusive_group(required=True)
    outputs.add_argument('--verify',type=Path)
    outputs.add_argument('--out',type=Path)
    parser.add_argument('--pilot',action='store_true')
    args=parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        asyncio.run(study(args.out,args.pilot))
