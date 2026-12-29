"""Compare real panel gestures and direct native keyboard entry on one offline form."""
import argparse
import asyncio
from contextlib import AsyncExitStack
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests'),str(HERE.parent/'navigation')]
from choices_ui import FORM,OBSERVE
from bench.time_saved.model import SCENARIOS

PREV='0.3.2'
NEW='0.3.3'
ARMS=('previous','pointer','mixed','keyboard','native')
PATTERNS=('yny','nyn')
# Odd-size Williams design. Every ordered carryover occurs twice per response pattern.
REPEATS=10
TITLES=['Are you legally','Do you need','Will you require']
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
URL='http://localhost/decision-task'
CAPTURE="""()=>{
  const time=()=>Math.round(performance.now()*100)/100;
  window.ev={trusted:true,gestures:[],wait:[],started:0};
  function begin(e,action){
    if(!e.isTrusted)ev.trusted=false;
    ev.gestures.push(action);
    if(action!=='Tab'){
      ev.started++;
      const start=time();
      const observer=new MutationObserver(()=>{
        if(!busy&&!document.querySelector('#actions [data-action=cancel]')&&
           !document.querySelector('#rescan').disabled){
          observer.disconnect();ev.wait.push(Math.round(100*(time()-start))/100);
        }
      });
      observer.observe(document.querySelector('#actions'),{childList:true,subtree:true});
    }
  }
  document.addEventListener('keydown',e=>{
    if(e.key==='Tab'||/^[yn]$/.test(e.key))begin(e,e.key)
  },true);
  document.addEventListener('click',e=>{
    if(e.target.closest('[data-action^="decide:"]'))begin(e,'click');
  },true);
}"""
POINT="""([title,letter])=>{
 const cards=[...document.querySelectorAll('article')].filter(x=>x.querySelector('h3')?.textContent.startsWith(title));
 if(cards.length!==1)throw Error('Unclear prompt');
 const value=letter==='y'?'Yes':'No';
 const b=cards[0].querySelector('[data-action^="decide:"][data-action$=":'+value+'"]');
 b.scrollIntoView({block:'center',behavior:'instant'});
 const r=b.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
 if(!b.contains(document.elementFromPoint(x,y)))throw Error('Inaccessible answer');
 return [x,y]
}"""
FINAL="""async()=>({
  ...ev,
  ok:!busy&&lastAction==='fill'&&!data?.errors?.length&&!data?.cancelled&&!data?.blockedSubmission&&
    !data?.interrupted&&!data?.blocked?.length&&data?.fields?.filter(x=>x.status==='filled').length===3,
  stored:!!(await chrome.storage.local.get('memory')).memory?.length
})"""


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def schedule(repeats):
    for rep in range(repeats):
        for shift in range(2):
            pattern=PATTERNS[(shift+rep)%2]
            base=[0,1,4,2,3]
            if rep>=5:
                base.reverse()
            for i in base:
                yield rep,pattern,ARMS[(i+rep)%5]


def key_path(pattern):
    return ['Tab',pattern[0],'Tab','Space' if pattern[1]=='y' else 'ArrowRight','Tab']+(
        ['Tab'] if pattern[2]=='n' else [])+['Space']


def gestures(pattern,arm):
    if arm=='native':
        return [' ' if k=='Space' else k for k in key_path(pattern)]
    if arm in ('pointer','previous'):
        return ['click']*3
    return (['click'] if arm=='mixed' else ['Tab',pattern[0]])+['Tab',pattern[1],'Tab',pattern[2]]


def check(pattern,arm,r):
    first,now,later=pattern
    before=r['before']
    trace=['auth','s'+now,'t'+later]
    expected={'trace':trace,'submits':0,'offline':True,'selection':first,'radio':trace[1],
              'toggles':[trace[2]],'touchedOther':False}
    require(before==dict(expected,trace=[],selection='',radio='',toggles=[]),'Non-blank form')
    require(r['early']==r['late']==expected,'Answer changed or another control was touched')
    action=r['action']
    require(action['trusted'] and action['gestures']==gestures(pattern,arm),'Gesture path changed')
    require(action['ok'] and not action['stored'],'Failed rescan, guard or memory check')
    need=0 if arm=='native' else 3
    require(action['started']==len(action['wait'])==need and
            all(0<t<45000 for t in action['wait']),'Unexpected action clock')


async def trial(states,arm,pattern,n,load_fixture,ready):
    # The native arm keeps Fieldwork closed. It never invokes a content script.
    endpoint,app,ui,fixtures=states[PREV if arm=='previous' else NEW]
    url=URL+'/'+arm+'/'+str(n)+'/'+pattern
    fixtures[url]=FORM
    await ui.goto('about:blank')
    await load_fixture(app,url)
    if arm!='native':
        await ui.goto(endpoint)
        await ui.wait_for_function(ready,polling=25)
        await ui.evaluate(CAPTURE)
    r=dict(before=await app.evaluate(OBSERVE))
    if arm=='native':
        await app.evaluate("""()=>{
          window.keylog=[];window.trusted=true;
          addEventListener('keydown',e=>{keylog.push(e.key);if(!e.isTrusted)trusted=false},true);
          document.getElementById('given').focus()
        }""")
        for key in key_path(pattern):
            await app.keyboard.press(key)
        r['action']=await app.evaluate("""()=>({gestures:keylog,trusted,wait:[],started:0,
          ok:[...document.querySelectorAll('#auth,#sy,#sn')].every(e=>e.validity.valid)&&
             document.querySelectorAll('[aria-pressed=true]').length===1})""")
        r['action']['stored']=await app.context.service_workers[0].evaluate(
            "async()=>!!(await chrome.storage.local.get('memory')).memory?.length")
    else:
        if arm=='keyboard':
            # Same favorable starting assumption as native. Focus is one Tab before the task.
            await ui.evaluate("""()=>{
              const card=[...document.querySelectorAll('article')].find(e=>e.querySelector('h3')?.textContent==='First name');
              card.querySelector('[data-action^="focus:"]').focus()
            }""")
        for j,letter in enumerate(pattern):
            if arm in ('pointer','previous') or (arm=='mixed' and j==0):
                point=await ui.evaluate(POINT,[TITLES[j],letter])
                await ui.mouse.click(*point)
            else:
                await ui.keyboard.press('Tab')
                focus=await ui.evaluate("()=>document.activeElement.querySelector('h3')?.textContent")
                require(focus and focus.startswith(TITLES[j]),'Review navigation missed intended question')
                await ui.keyboard.press(letter)
            await ui.wait_for_function('n=>ev.wait.length===n&&!busy',arg=j+1,polling=20,timeout=45000)
        r['action']=await ui.evaluate(FINAL)
    r['early']=await app.evaluate(OBSERVE)
    await app.wait_for_timeout(250)
    r['late']=await app.evaluate(OBSERVE)
    require(app.url==url,'Unexpected navigation')
    check(pattern,arm,r)
    return r


def summary(records,repeats):
    costs={}
    for (n,pattern,arm),r in zip(schedule(repeats),records,strict=True):
        require([n,pattern,arm]==r['condition'],'Trial order changed')
        check(pattern,arm,r)
        keys=r['action']['gestures']
        clicks=keys.count('click')
        wait=round(sum(r['action']['wait']),2)
        costs[n,pattern,arm]={'panelWaitMs':wait,'keys':len(keys)-clicks,'aimedClicks':clicks}|{
            k:round(wait+clicks*s.clickMs+(len(keys)-clicks)*s.keyMs,2) for k,s in SCENARIOS.items()}
    def middle(xs):
        return round(median(xs),2)
    out={}
    for arm in ARMS:
        paired={k:v for k,v in costs.items() if k[2]==arm}
        def column(key):
            return [v[key] for v in paired.values()]
        out[arm]=dict(n=len(paired),clicks=sorted(set(column('aimedClicks'))),keys=sorted(set(column('keys'))),
            medianPanelWaitMs=middle(column('panelWaitMs')),
            modeledMs={k:dict(median=middle(column(k)),medianPairedSavedVs={
                target:middle([costs[n,p,target][k]-v[k] for (n,p,_),v in paired.items()])
                for target in ('previous','pointer','native')}) for k in SCENARIOS})
    return out


def inputs():
    files=[Path(__file__).resolve(),ROOT/'tests/choices_ui.py',ROOT/'bench/navigation/browser.py',
           ROOT/'bench/navigation/protocol.py',ROOT/'bench/time_saved/model.py']
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


async def run(path,pilot):
    from playwright.async_api import async_playwright
    from browser import setup,load_fixture,READY
    require(not path.exists(),'Use a fresh path')
    doc=dict(records=[],scripts=inputs(),builds={},pilot=pilot,repeats=1 if pilot else REPEATS)
    async with async_playwright() as pw,AsyncExitStack() as active:
        directory=Path(active.enter_context(tempfile.TemporaryDirectory()))
        states={}
        for version in (PREV,NEW):
            folder=directory/version
            folder.mkdir()
            archive=ROOT/'versions'/(version+'.zip')
            source=ROOT/'extension' if pilot and version==NEW else archive
            ctx,meta,state=await setup(pw,folder,source)
            active.push_async_callback(ctx.close)
            doc['builds'][version]=meta
            states[version]=state
        for n,pattern,arm in schedule(doc['repeats']):
            print(n,pattern,arm,flush=True)
            row=await trial(states,arm,pattern,n,load_fixture,READY)
            doc['records'].append(dict(condition=[n,pattern,arm],**row))
    doc['summary']=summary(doc['records'],doc['repeats'])
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:
        json.dump(doc,f,indent=1)
    if not pilot:
        verify(path)


def verify(path):
    doc=read(path)
    require(doc['scripts']==inputs() and doc['repeats']==REPEATS and not doc['pilot'],'Source or design changed')
    for version in (PREV,NEW):
        build=doc['builds'][version]
        require(build['archive']==digest(ROOT/'versions'/(version+'.zip')) and build['version']==version
                and build['sources']==read(ROOT/'results/release_qa'/version/'lock.json')['sources'],'Build drift')
    require(len({b['browser'] for b in doc['builds'].values()})==1,'Browser drift')
    require(summary(doc['records'],REPEATS)==doc['summary'],'Summary changed')
    print(json.dumps(doc['summary']))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',action='store_true')
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--out',type=Path)
    group.add_argument('--verify',type=Path)
    args=p.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        asyncio.run(run(args.out,args.pilot))
