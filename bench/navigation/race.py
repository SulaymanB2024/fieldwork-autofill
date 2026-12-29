"""Real tab changes at two controlled await points in isolated, offline Chromium."""
import argparse
import asyncio
import json
from pathlib import Path
import tempfile
from playwright.async_api import async_playwright
from browser import ROOT,HERE,READY,NEXT,setup,load_fixture,digest
from frames import TOP,CHILD,layout,CAPTURE

# Test-only delays. Do not log field IDs, URLs, profile objects or tab metadata.
WORKER="""early=>{
 globalThis.audit={reached:false,dispatch:[]};
 const run=chrome.scripting.executeScript.bind(chrome.scripting);
 chrome.scripting.executeScript=async job=>{
   audit.dispatch.push(job.files?'install':job.args?.[1]?.mode||'other');
   return run(job);
 };
 if(early){
   const get=chrome.tabs.get.bind(chrome.tabs);
   chrome.tabs.get=async id=>{
     chrome.tabs.get=get;
     const result=await get(id);
     audit.reached=true;
     await new Promise(resolve=>audit.release=resolve);
     return result;
   };
 }
}"""
PANEL="""early=>{
 window.commands=[];window.completed=false;window.paused=false;
 const send=chrome.runtime.sendMessage.bind(chrome.runtime);
 chrome.runtime.sendMessage=async msg=>{
   const options=msg.options;
   commands.push({mode:options.mode,scoped:!!options.guideToken,profile:Object.keys(msg.profile).length});
   const response=await send(msg);
   if(!early&&options.mode==='focus'){
     window.paused=true;
     await new Promise(resolve=>window.release=resolve);
   }
   if(options.mode==='cancel')window.completed=true;
   return response;
 };
 document.querySelector('[data-action=nextRequired]').click();
}"""


def check(early,row):
    f=row['observed']
    return (f['commands']==[dict(mode=m,scoped=True,profile=0) for m in ('focus','cancel')]
            and not f['advanced'] and f['differentTab'] and not f['hasOldData']
            and row['dispatch']==([] if early else ['focus'])
            and set(row['frames'])=={'top','child'} and
            all(d['offline'] and not d['focus'] and not d['settled'] and not d['writes'] and
                d['unchanged'] and d['submits']==0 for d in row['frames'].values()))


async def attempt(pw,tmp,early):
    ctx,build,(endpoint,app,ui,fixtures)=await setup(pw,tmp,ROOT/'extension')
    try:
        other=next(p for p in ctx.pages if p not in (app,ui))
        sw=ctx.service_workers[0]
        fixtures.update({TOP:layout('A'),CHILD:layout('B')})
        await load_fixture(app,TOP)
        child=app.frame(url=CHILD)
        await ui.goto(endpoint)
        await ui.wait_for_function(READY,polling=25)
        await ui.evaluate("()=>document.querySelector('[data-action=fill]').click()")
        await ui.wait_for_function(NEXT,polling=25)
        assert await app.locator('#name').input_value()=='Robin'
        assert await ui.evaluate('()=>data.fields.filter(manualRequired).length')==6
        if not early:
            for i in range(3):
                await app.locator('#q'+str(i)).fill('No')
        await app.evaluate('()=>document.activeElement?.blur()')
        await app.evaluate(CAPTURE)
        await child.evaluate(CAPTURE)
        await sw.evaluate(WORKER,early)
        await ui.evaluate(PANEL,early)
        if early:
            await sw.evaluate("""()=>new Promise(resolve=>{
              const check=()=>audit.reached?resolve(true):setTimeout(check,10);
              check();
            })""")
        else:
            await ui.wait_for_function('()=>paused')
        await other.bring_to_front()
        await ui.wait_for_function('()=>completed && tab?.url!=='+json.dumps(TOP),timeout=5000)
        if early:
            await sw.evaluate('()=>audit.release()')
        else:
            await ui.evaluate('()=>release()')
        await ui.wait_for_function('()=>!guiding')
        await app.wait_for_timeout(150)
        result=dict(dispatch=await sw.evaluate('()=>audit.dispatch'),
                    observed=await ui.evaluate("""url=>({commands,advanced:!!guideAfter,
                      differentTab:!!tab&&tab.url!==url,hasOldData:!!data})""",TOP),
                    frames=dict(top=await app.evaluate('()=>finish()'),child=await child.evaluate('()=>finish()')))
        assert app.url==TOP and child.url==CHILD and ui.url==endpoint
        result['passed']=check(early,result)
        print('PASS' if result['passed'] else 'FAIL','before dispatch' if early else 'between sends',
              result if not result['passed'] else '',flush=True)
        return build,result
    finally:
        await ctx.close()


def scripts():
    return {n:digest(HERE/n) for n in ('browser.py','frames.py','race.py')}


async def run(path):
    if not __debug__ or path.exists():
        raise ValueError('Use a fresh output path and normal Python')
    rows={}
    async with async_playwright() as pw:
        for early in (True,False):
            with tempfile.TemporaryDirectory() as tmp:
                build,result=await asyncio.wait_for(attempt(pw,Path(tmp),early),60)
                if rows:
                    assert build==before
                before=build
                rows['lookup' if early else 'between']=result
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x') as out:
        json.dump(dict(build=build,checks=rows,scripts=scripts()),out,sort_keys=True,indent=2)
    assert all(r['passed'] for r in rows.values())


def verify(path):
    data=json.loads(path.read_text())
    assert __debug__ and scripts()==data['scripts']
    ext=ROOT/'extension'
    assert data['build']['sources']=={p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}
    assert set(data['checks'])=={'lookup','between'}
    for name,row in data['checks'].items():
        assert row['passed'] and check(name=='lookup',row)
    print('Verified both tab-switch races')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--out',type=Path)
    group.add_argument('--verify',type=Path)
    options=cli.parse_args()
    if options.verify:
        verify(options.verify)
    else:
        asyncio.run(run(options.out))
