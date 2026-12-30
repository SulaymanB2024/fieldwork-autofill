"""Undo by student action on synthetic, same-origin, multi-document applications."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/frame-undo'))
URL='http://localhost/demo/parent'
CHILD='http://localhost/demo/embedded'
MORE='http://localhost/demo/late'
PROFILE={'firstName':'Robin','city':'Cambridge'}
CASES=['shared','top','child','top-edit','child-edit','top-late','child-late',
       'top-remove-other','child-missing','child-changed','child-replaced','top-repeat']
SCREEN="""<!doctype html><meta charset="utf-8"><form>
<label for="x">@primary</label><input id=x>
<label for="y">@question</label><input id=y>
</form><script>
window.submits=0;
window.changes=[];
addEventListener('submit',e=>{submits++;e.preventDefault()},true);
addEventListener('input',e=>changes.push(e.target.id),true);
</script>"""
MAIN=SCREEN.replace('@primary','First name').replace('@question','Studio name')+(
    '<iframe id="child" name="child" height="220" width="500" src="'+CHILD+'"></iframe>')
SIDE=SCREEN.replace('@primary','City').replace('@question','Preferred medium')
READ="""()=>({x:x.value,y:y.value,offline:!navigator.onLine,changes:[...changes],submits})"""
REPLY="""async title=>{
  const card=[...document.querySelectorAll('#review article')].find(c=>c.querySelector('h3')?.textContent===title);
  if(!card)throw Error('No review card '+title);
  const details=card.querySelector('details');
  if(details)details.open=true;
  const field=card.querySelector('[data-value]');
  field.value='Ink';field.dispatchEvent(new Event('input',{bubbles:true}));
  card.querySelector('[data-remember]').checked=false;
  const b=card.querySelector('[data-action^="apply:"]');
  if(!b||b.disabled)throw Error('No available confirm button');
  await act(b.dataset.action,b);
}"""
ACTION="""async action=>{
  const b=document.querySelector('#actions [data-action='+action+']');
  if(!b||b.disabled)throw Error('Action unavailable '+action);
  await act(action,b);
}"""
REPORT="""()=>({undo:!!document.querySelector('#actions [data-action=undo]'),
  count:data?.undos||0,problem:!!problem,offline:!navigator.onLine,busy})"""


def correct(name,row):
    timeline=row['views']
    if row['saved']!=dict(profile=PROFILE,memory=[]) or not timeline:
        return False
    if any(not v['panel']['offline'] or v['panel']['busy'] or
           any(doc['submits'] or not doc['offline'] for doc in v['docs'].values()) for v in timeline):
        return False
    def values(i):
        return {k:(d['x'],d['y']) for k,d in timeline[i]['docs'].items()}
    def controls(i,n):
        p=timeline[i]['panel']
        return not p['problem'] and p['count']==n and p['undo']==bool(n)
    base=dict(top=('Robin',''),child=('Cambridge',''))
    blank=dict(top=('',''),child=('',''))
    if values(0)!=base or not controls(0,1):
        return False
    if name=='shared':
        return len(timeline)==2 and values(1)==blank and controls(1,0)
    focus=name.split('-')[0]
    target=base|{focus:(base[focus][0],'Ink')}
    if not controls(1,2) or values(1)!=target:
        return False
    if name in ('child-missing','child-changed','child-replaced'):
        expected=dict(top=base['top'])
        if name=='child-replaced':
            expected['child']=('','')
        if name=='child-changed':
            expected['child']=('Cambridge','Ink')
        return len(timeline)==3 and values(2)==expected and controls(2,0)
    if name=='top-remove-other':
        return len(timeline)==3 and values(2)==dict(top=base['top']) and controls(2,0)
    if name=='top-repeat':
        return (len(timeline)==6 and values(2)==base and controls(2,1) and values(3)==target and
                controls(3,2) and values(4)==base and controls(4,1) and values(5)==blank and controls(5,0))
    if name.endswith('late'):
        base['late']=blank['late']=('Student','')
    if name.endswith('edit'):
        other='top' if focus=='child' else 'child'
        base[other]=blank[other]=('Student','')
    return len(timeline)==4 and values(2)==base and controls(2,1) and values(3)==blank and controls(3,0)


async def attempt(ctx,state,name,load_fixture,ready):
    endpoint,app,ui,fixtures=state
    await ui.goto('about:blank')
    fixtures.update({URL:MAIN,CHILD:SIDE,MORE:SIDE})
    await load_fixture(app,URL)
    side=app.frame(name='child')
    await side.wait_for_selector('#x')
    worker=ctx.service_workers[0]
    await worker.evaluate('p=>chrome.storage.local.set({profile:p,memory:[]})',PROFILE)
    await ui.goto(endpoint)
    await ui.wait_for_function(ready,timeout=9000)
    if await ui.evaluate('navigator.onLine'):
        await ctx.set_offline(False)
        await ctx.set_offline(True)
    views=[]
    async def observe():
        await app.wait_for_timeout(75)
        pages={'top':app.main_frame,**{f.name:f for f in app.frames if f!=app.main_frame}}
        docs={k:await frame.evaluate(READ) for k,frame in pages.items()}
        views.append(dict(docs=docs,panel=await ui.evaluate(REPORT)))
    async def act(op):
        await ui.evaluate(ACTION,op)
        await observe()
    async def reply():
        await ui.evaluate(REPLY,'Studio name' if name.startswith('top') else 'Preferred medium')
        await observe()
    await act('fill')
    if name=='shared':
        await act('undo')
    else:
        await reply()
        if name.endswith('edit'):
            other=app if name.startswith('child') else side
            await other.locator('#x').fill('Student')
        if name.endswith('late'):
            await app.evaluate("""url=>{let f=document.createElement('iframe');f.name='late';f.src=url;
                         document.body.append(f)}""",MORE)
            await app.frame_locator('iframe[name=late]').locator('#x').fill('Student')
        if name in ('child-missing','top-remove-other'):
            await app.evaluate("()=>document.querySelector('iframe').remove()")
        if name=='child-changed':
            await side.evaluate("()=>history.pushState({},'','/demo/different')")
        if name=='child-replaced':
            await side.goto(CHILD)
        if name in ('child-missing','child-replaced','child-changed'):
            await ui.evaluate("()=>act('scan')")
            await observe()
        else:
            await act('undo')
            if name=='top-repeat':
                await reply()
                await act('undo')
            if name!='top-remove-other':
                await act('undo')
    assert ui.url==endpoint and app.url==URL
    saved=await worker.evaluate("()=>chrome.storage.local.get(['profile','memory'])")
    return dict(views=views,saved=saved)


async def run():
    from playwright.async_api import async_playwright
    sys.path.insert(0,str(ROOT/'bench/navigation'))
    from browser import setup,load_fixture,READY
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ctx,meta,state=await setup(pw,Path(tmp),EXT)
            try:
                await state[2].route('http*://**/*',lambda rt:rt.abort())
                data=dict(**meta,offline=True,checks={})
                for name in CASES:
                    print('Testing',name,flush=True)
                    row=await asyncio.wait_for(attempt(ctx,state,name,load_fixture,READY),45)
                    row['passed']=correct(name,row)
                    data['checks'][name]=row
                    print('PASS' if row['passed'] else 'FAIL',name,row if not row['passed'] else '',flush=True)
                return data
            finally:
                await ctx.close()


if __name__=='__main__':
    assert __debug__
    data=asyncio.run(run())
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/(data['version']+'.json')).open('x') as f:
        f.write(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    assert all(x['passed'] for x in data['checks'].values())
