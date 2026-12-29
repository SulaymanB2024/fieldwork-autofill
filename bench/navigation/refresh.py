"""Check late response handling in installed Chromium with a synthetic local form."""
import argparse
import asyncio
import json
from pathlib import Path
import tempfile
from playwright.async_api import async_playwright
from browser import setup,load_fixture,digest,ROOT,HERE,HOST,NEXT,READY

URL=HOST+'/navigation/late'
FORM="""<!doctype html><meta charset=utf-8><form>
<label>First name<input required id=name></label>
<label id=ask for=auth>Are you legally authorized to work in Canada?</label>
<select id=auth required><option value="">Select</option><option value="n">No</option><option value="y">Yes</option></select>
<label>Project detail<input id=extra required></label></form>
<script>
window.events=[];window.submits=0;
addEventListener('submit',e=>{e.preventDefault();submits++},true);
addEventListener('input',e=>events.push(e.target.id),true)
</script>"""
HOLD="""([mode,reject])=>{
 window.late={requests:[],done:false,waiting:false,seen:[],initialEpoch:epoch};
 const send=chrome.runtime.sendMessage.bind(chrome.runtime),oldOperate=operate,oldNotify=notify;
 notify=(s,...args)=>{
   if(late.started)late.seen.push(s==='Old response failed'?'stale-error':'notice');
   return oldNotify(s,...args);
 };
 operate=async(...args)=>{
   try{return await oldOperate(...args)}
   finally{late.done=true}
 };
 chrome.runtime.sendMessage=async message=>{
   const which=message.options.mode;
   late.requests.push(which);
   const r=await send(message);
   if(which==='scan'){
     late.realReadback=r.fields.some(f=>f.label==='First name');
     // Starting an operation takes its own epoch even in the control arm.
     // Only changes after its scan was taken can invalidate the response.
     late.readbackEpoch=epoch;
     late.waiting=true;
     await new Promise(resolve=>late.release=()=>{late.started=true;resolve()});
     if(reject)throw Error('Old response failed');
   }
   return r;
 };
 const selector=mode==='undo'?'[data-action=undo]':'[data-choice] button[data-action$=":No"]';
 document.querySelector(selector).click();
}"""
READ="""()=>({submits,offline:!navigator.onLine,trace:[...window.events],
   blank:!document.querySelector('#name').value,
   correct:document.querySelector('#name').value==='Robin',
   answer:document.querySelector('#auth').value,
   extra:!!document.querySelector('#extra').value})"""
FINISH="""()=>({requests:late.requests,seen:late.seen,readback:late.realReadback,done:late.done,
   operationAdvance:late.readbackEpoch-late.initialEpoch,switched:epoch!==late.readbackEpoch,
   action:lastAction,hasData:!!data,oldCard:!!document.querySelector('#review article'),
   identity:profile.firstName==='Other'?'other':profile.firstName==='Robin'?'initial':'unknown',
   samePage:tab.url===locationOfTest,busy})"""
CASES={f'{act}-{cause}-{status}':(act,cause,status=='error') for act in ('decide','undo')
       for cause in ('tab','profile','control') for status in (('ok','error') if cause!='control' else ('ok',))}


def check(key,x):
    mode,cause,_=CASES[key]
    a=x['before']
    r=x['result']
    if (a!=x['after'] or a['extra'] or a['submits'] or not a['offline'] or
            r['operationAdvance']!=1 or not r['readback'] or r['busy'] or not r['done']):
        return False
    if mode=='decide':
        if not (a['correct'] and a['answer']=='n' and a['trace']==['name','auth']):
            return False
    elif not a['blank'] or a['answer'] or a['trace']!=['name','name']:
        return False
    if r['identity']!=('other' if cause=='profile' else 'initial') or r['samePage']!=(cause!='tab'):
        return False
    if cause=='control':
        return (r['requests']==[mode,'scan'] and r['seen']==['notice'] and not r['switched'] and
                r['hasData'] and r['oldCard'] and r['action']==('undo' if mode=='undo' else 'fill'))
    return (r['requests']==[mode,'scan','cancel'] and r['switched'] and not r['seen'] and
            not r['hasData'] and not r['oldCard'] and not r['action'])


async def attempt(key,ctx,state):
    endpoint,app,ui,fixtures=state
    other=next(p for p in ctx.pages if p not in (app,ui))
    mode,cause,rejected=CASES[key]
    await ui.goto('about:blank')
    fixtures[URL]=FORM
    await load_fixture(app,URL)
    sw=ctx.service_workers[0]
    await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'Robin'}})")
    await ui.goto(endpoint)
    await ui.wait_for_function(READY,polling=25)
    await ui.evaluate("()=>document.querySelector('[data-action=fill]').click()")
    await ui.wait_for_function(NEXT,polling=25)
    await ui.evaluate('url=>window.locationOfTest=url',URL)
    await ui.evaluate(HOLD,[mode,rejected])
    await ui.wait_for_function('()=>late.waiting',polling=25)
    original=await app.evaluate(READ)
    if cause=='tab':
        await other.bring_to_front()
        await ui.wait_for_function('()=>tab.url!==locationOfTest&&data===null&&!busy')
    elif cause=='profile':
        await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'Other'}})")
        await ui.wait_for_function("()=>profile.firstName==='Other'&&data===null&&!busy")
    await ui.evaluate('()=>late.release()')
    await ui.wait_for_function('()=>late.done',polling=25)
    await app.wait_for_timeout(120)
    assert ui.url==endpoint and app.url==URL
    evidence=dict(before=original,result=await ui.evaluate(FINISH),after=await app.evaluate(READ))
    evidence['passed']=check(key,evidence)
    print('PASS' if evidence['passed'] else 'FAIL',key,evidence if not evidence['passed'] else '',flush=True)
    return evidence


def scripts():
    return {p:digest(HERE/p) for p in ('browser.py','refresh.py')}


async def run(path,source):
    assert __debug__ and not path.exists()
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ctx,meta,state=await setup(pw,Path(tmp),source)
            try:
                checks={k:await asyncio.wait_for(attempt(k,ctx,state),70) for k in CASES}
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('x') as out:
                    json.dump(dict(build=meta,scripts=scripts(),checks=checks),out,indent=2,sort_keys=True)
            finally:
                await ctx.close()
    assert all(r['passed'] for r in checks.values())


def verify(path):
    data=json.loads(path.read_text())
    assert __debug__ and scripts()==data['scripts'] and data['checks'].keys()==CASES.keys()
    ext=ROOT/'extension'
    assert data['build']['sources']=={p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}
    for key,evidence in data['checks'].items():
        assert evidence['passed'] and check(key,evidence),key
    print('Verified',len(CASES),'delayed response cases')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'extension')
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--out',type=Path)
    group.add_argument('--verify',type=Path)
    a=p.parse_args()
    if a.verify:
        verify(a.verify)
    else:
        asyncio.run(run(a.out,a.source))
