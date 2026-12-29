"""Isolated Chromium measurement of preview scheduling and form discovery."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from playwright.async_api import async_playwright

from workload import (ROOT,HERE,BASE,ARMS,REPEATS,CLOCK,PROFILE,SCENARIOS,require,
                      digest,schedule,summarize,case,accepted)

NAV=HERE.parent/'navigation'
sys.path.insert(0,str(NAV))
from browser import HOST,setup,load_fixture

ZIP=ROOT/'versions'/(BASE+'.zip')
LOCK=ROOT/'results/release_qa'/BASE/'lock.json'
PAGE="""<script>
window.sentinel={focus:[],inputs:[],changes:[],submits:0,otherActions:0};
for(const [event,name] of [['focus','focus'],['input','inputs'],['change','changes']])
  addEventListener(event,e=>{if(e.target instanceof Element)sentinel[name].push(e.target.id||'unknown')},true);
addEventListener('submit',e=>{e.preventDefault();sentinel.submits++},true);
for(const event of ['click','keydown','drop'])addEventListener(event,()=>sentinel.otherActions++,true);
</script>"""
READ="""()=>({...sentinel,offline:!navigator.onLine,password:!!document.querySelector('[type=password]')?.value,
  values:Object.fromEntries([...document.querySelectorAll('input:not([type=password])')].map(e=>[e.id,e.value]))})"""
PREVIEW="""()=>({
 ...window.previewTrace,
 warning:!!document.querySelector('#warning').textContent,
 cards:[...document.querySelectorAll('#review article')].map(card=>[
    card.querySelector('h3').textContent,card.querySelector('.status').classList[1]]),
 engine:(data?.fields||[]).map(f=>[f.label,f.status])
})"""
RESULT="""()=>({...window.previewTrace,
 cleanReceipt:!!data&&!busy&&lastAction==='fill'&&!problem&&!data.errors.length&&
   !data.cancelled&&!data.blockedSubmission&&!data.interrupted&&!document.querySelector('#warning').textContent,
 filledCount:data?.fields.filter(f=>f.status==='filled').length||0})"""


def scripts():
    files=[HERE/name for name in ('run.py','workload.py','variants.cjs','observe.js')]
    files.extend([NAV/'browser.py',NAV/'protocol.py'])
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def identity(ext):
    return {f.relative_to(ext).as_posix():digest(f) for f in ext.rglob('*') if f.is_file()}


def stage(folder):
    proof=json.loads(LOCK.read_bytes())
    require(proof['version']==BASE,'Wrong archive')
    sources={}
    for arm in ARMS:
        root=folder/arm
        with ZipFile(ZIP) as z:
            require(all(n.startswith('extension/') and '..' not in Path(n).parts for n in z.namelist()),'Unexpected path')
            z.extractall(root)
        ext=root/'extension'
        require(identity(ext)==proof['sources'],'Archive changed')
        for choice,file in (('startup','panel.js'),('inventory','engine.js')):
            if arm not in (choice,'both'):
                continue
            target=ext/file
            body=subprocess.check_output(['node',HERE/'variants.cjs',choice],input=target.read_bytes())
            require(target.read_bytes()!=body,'No change for '+choice)
            target.write_bytes(body)
        sources[arm]=ext
    return sources


def summary_of_builds(sources):
    return {k:identity(p) for k,p in sources.items()}


async def attempt(state,arm,name,rep):
    endpoint,app,ui,fixtures=state
    link=HOST+'/start/'+name+'/'+str(rep)
    html,_=case(name)
    fixtures[link]=html+PAGE
    await ui.goto('about:blank')
    await load_fixture(app,link)
    await ui.goto(endpoint,wait_until='domcontentloaded',timeout=18000)
    await ui.wait_for_function('()=>window.previewTrace?.previewMs!=null',timeout=45000,polling=25)
    r=await ui.evaluate(PREVIEW)
    r['initial']=await app.evaluate(READ)
    permitted=SCENARIOS[name][0]=='fill' and r['button']=='fill'
    if permitted:
        # Clock code never sends a command to an application control.
        await ui.evaluate("()=>document.querySelector('#actions [data-action=fill]').click()")
        await ui.wait_for_function('()=>window.previewTrace.actionMs!==null',timeout=45000,polling=25)
        r.update(await ui.evaluate(RESULT))
    await app.wait_for_timeout(350)
    r['final']=await app.evaluate(READ)
    r['samePage']=app.url==link and ui.url==endpoint
    r['arm']=arm
    r['passed']=accepted(name,r)
    return r


def verify(path):
    doc=json.loads(path.read_bytes())
    require(doc['repeats']==REPEATS and doc['base']==BASE,'Pilot or changed base')
    require(doc['scripts']==scripts() and doc['archive']==digest(ZIP) and doc['lock']==digest(LOCK),'Input drift')
    require(set(doc['browser'])==set(ARMS) and len(set(doc['browser'].values()))==1,'Browser differs')
    with tempfile.TemporaryDirectory() as tmp:
        require(doc['sources']==summary_of_builds(stage(Path(tmp))),'Changed test arm')
    require(summarize(doc)==doc['summary'],'Evidence differs')
    print(json.dumps(doc['summary']['all'],indent=2))


async def run(path,repeats):
    require(__debug__ and not path.exists(),'Use a fresh output path and normal Python')
    doc=dict(repeats=repeats,base=BASE,archive=digest(ZIP),lock=digest(LOCK),
             scripts=scripts(),clock=CLOCK,offline=True,browser={},groups=[])
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        sources=stage(folder/'arms')
        doc['sources']=summary_of_builds(sources)
        async with async_playwright() as pw,AsyncExitStack() as resources:
            sessions={}
            for arm,target in sources.items():
                directory=folder/arm
                directory.mkdir()
                ctx,build,state=await setup(pw,directory,target)
                resources.push_async_callback(ctx.close)
                require(build['sources']==doc['sources'][arm],'Unexpected install')
                doc['browser'][arm]=build['browser']
                await ctx.service_workers[0].evaluate('profile=>chrome.storage.local.set({profile})',PROFILE)
                await state[2].add_init_script(path=HERE/'observe.js')
                sessions[arm]=state
            for i,name,order in schedule(repeats):
                group=dict(repeat=i,case=name,order=order,attempts=[])
                doc['groups'].append(group)
                for arm in order:
                    try:
                        r=await asyncio.wait_for(attempt(sessions[arm],arm,name,i),timeout=110)
                    except Exception as e:
                        r=dict(arm=arm,passed=False,error=type(e).__name__)
                        if repeats<REPEATS:
                            print(str(e)[:200],flush=True)
                    group['attempts'].append(r)
                    print(i,name,arm,r.get('previewMs'),r.get('actionMs'),r.get('error',''),
                          'PASS' if r['passed'] else 'FAIL',flush=True)
        require(doc['scripts']==scripts() and doc['sources']==summary_of_builds(sources),'Changed experiment')
    doc['summary']=summarize(doc)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:
        json.dump(doc,stream,sort_keys=True,indent=2,allow_nan=False)
    print('Measured',doc['summary']['all']['matched'],'complete sets out of',len(doc['groups']))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out',type=Path)
    mode.add_argument('--verify',type=Path)
    cli.add_argument('--pilot',action='store_true')
    ns=cli.parse_args()
    if ns.verify:
        verify(ns.verify)
    else:
        asyncio.run(run(ns.out,1 if ns.pilot else REPEATS))
