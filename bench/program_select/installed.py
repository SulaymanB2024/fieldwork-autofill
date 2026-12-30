"""Offline installed proof for an explicit choice between two education records."""
import argparse
import asyncio
from pathlib import Path
import json
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'link_tray'),str(HERE.parent/'navigation')]
from stage import ROOT,BASE,prepare,digest,tree

HOST='https://fixture.invalid'
LABELS=dict(school='School',major='Field of study',degree='Degree',gpa='GPA out of 4.0')
PROFILE=dict(firstName='Ari',student=True,degreeLevel="Bachelor's",expectedGraduation='2029-05',education=[
    dict(school='Brookvale University',major='Physics',degree='Bachelor of Science',
         startDate='2025-08',endDate='2029-05',gpa='3.80',gpaScale='4.0'),
    dict(school='Alder College',major='Statistics',degree='Associate of Science',
         startDate='2023-09',endDate='2025-06',gpa='3.45',gpaScale='4.0')])
CASES=[
    ('first',4,0),('second',4,1),('keyboard',4,1),('wrapped',3,1),('short',2,0),('text',4,0),
    ('edit-before-undo',4,1),('preselected',4,0),('hidden',4,1),('hint',4,1),('gpa-scale',4,1),
    ('changed-label',4,1),('changed-option',4,0),('controlled-reset',4,1),('during-write',4,0)]
NO_OFFER={'preselected','hidden','hint','gpa-scale'}
STOP={'changed-label','changed-option','controlled-reset','during-write'}
RECEIPT='Education fields checked on the page.'
READ="""()=>({
 values:Object.fromEntries([...document.querySelectorAll('input:not([type=hidden]),select')].map(e=>
   [e.id,e.tagName==='SELECT'&&e.value?e.selectedOptions[0].textContent:e.value])),
 submitted:window.submitted,offline:!navigator.onLine,events:window.events.slice()
})"""


def markup(mode,size):
    html='<!doctype html><meta charset="utf-8"><form><fieldset><legend>Education</legend>'
    for k,caption in list(LABELS.items())[:size]:
        attrs=f'id="{k}" name="{k}" required'
        if mode=='hint' and k=='school':
            attrs+=' placeholder="Only the current school"'
        if mode=='gpa-scale' and k=='gpa':
            caption='GPA out of 5.0'
        if mode=='preselected' and k=='school':
            attrs+=' value="My answer"'
        if k=='degree' and mode!='text':
            control=(f'<select {attrs}><option value="">Select…</option>'
                     '<option value="b">Bachelor of Science</option><option value="a">Associate of Science</option>'
                     '<option value="arts">Bachelor of Arts</option></select>')
        else:
            control=f'<input {attrs}>'
        html+=f'<label>{caption}{control}</label>' if mode=='wrapped' else f'<label for="{k}">{caption}</label>{control}'
    if mode=='hidden':
        html+='<input type=hidden name=other>'
    html+='</fieldset></form><script>const mode='+json.dumps(mode)+';'
    return html+"""window.submitted=0;window.events=[];
      addEventListener('submit',e=>{e.preventDefault();submitted++},true);
      addEventListener('input',e=>{
        events.push(e.target.id);
        if(mode==='controlled-reset'&&e.target.id==='degree')e.target.selectedIndex=0;
        if(mode==='during-write'&&e.target.id==='school')document.querySelector('[for=major]').textContent='Previous major';
      },true);
    </script>"""


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def check(row,case):
    mode,size,index=case
    keys=list(LABELS)[:size]
    answers={k:PROFILE['education'][index][k] for k in keys}
    blank={k:'' for k in keys}
    if mode=='preselected':
        blank['school']='My answer'
    require(row['before']['values']==blank and row['before']['events']==[],'Unexpected prefill')
    require(row['offer']==(mode not in NO_OFFER),'Unexpected program availability')
    require(row['samePage'] and row['unchangedProfile'],'Unexpected navigation or storage change')
    for r in (row['before'],row['after'],row['late'],row['undo']):
        require(r['submitted']==0 and r['offline'],'Unexpected submission or online state')
        require(list(r['values'])==keys,'Changed control set')
    require(row['after']==row['late'],'Unstable write')
    if mode in NO_OFFER:
        require(row['before']==row['after']==row['undo'] and not row['confirmed'],'Unexpected activity')
        return
    require(row['noDefault'] and row['selectionOnly'] and row['trusted'],'Untrusted interaction, default or early write')
    require(row['preview']==list(answers.values()),'Incorrect choice preview')
    if mode in STOP:
        require(not row['confirmed'],'Misleading success after changed context')
        left=row['late']['values']
        emitted={'changed-label':0,'changed-option':0,'controlled-reset':3,'during-write':1}
        require(row['late']['events']==keys[:emitted[mode]],'Unexpected write before or after rejection')
        require(all(v in ('',answers[k]) for k,v in left.items()),'Cross-record write')
        limit={'changed-label':0,'changed-option':0,'controlled-reset':2,'during-write':1}[mode]
        require(all(not left[k] for k in keys[limit:]),'Continued after changed context')
        require(row['undo']['values']==blank,'Could not restore partial response')
    else:
        require(row['confirmed'] and row['late']['values']==answers and row['late']['events']==keys,
                'Incomplete or incorrect fill')
        if mode=='edit-before-undo':
            blank['major']='My new major'
        require(row['undo']['values']==blank,'Undo lost user edits or left untouched answers behind')


async def one(state,case,load_fixture):
    mode,size,index=case
    endpoint,app,ui,fixtures=state
    sw=app.context.service_workers[0]
    await ui.goto('about:blank')
    url=HOST+'/'+mode
    fixtures[url]=markup(mode,size)
    await load_fixture(app,url)
    await ui.goto(endpoint)
    await ui.wait_for_function("()=>typeof busy!=='undefined'&&!busy&&lastAction==='scan'&&!!data?.fields",polling=20)
    radio=ui.locator('.program input[type=radio]')
    button=ui.locator('[data-action=program]')
    row=dict(case=list(case),before=await app.evaluate(READ),offer=await radio.count()==2,confirmed=False)
    require(row['offer']==(mode not in NO_OFFER),'Offer mismatch for '+mode)
    if row['offer']:
        row['noDefault']=await button.is_disabled() and not await ui.locator('.program input:checked').count()
        row['preview']=await ui.locator('.program-option').nth(index).locator('bdi').all_text_contents()
        await ui.evaluate("""()=>{
          window.actions=[];
          addEventListener('change',e=>{if(e.target.matches('.program input'))actions.push(e.isTrusted)},true);
          addEventListener('click',e=>{if(e.target.closest('[data-action=program]'))actions.push(e.isTrusted)},true)
        }""")
        if mode=='keyboard':
            await radio.nth(index).focus()
            await ui.keyboard.press('Space')
        else:
            await radio.nth(index).click()
        row['selectionOnly']=await button.is_enabled() and await app.evaluate(READ)==row['before']
        if mode=='changed-option':
            await app.evaluate("document.querySelector('#degree option[value=b]').textContent='Other'")
        if mode=='changed-label':
            await app.evaluate("document.querySelector('[for=major]').textContent='Previous major'")
        if mode=='keyboard':
            await ui.keyboard.press('Tab')
            require(await button.evaluate('b=>document.activeElement===b'),'Keyboard focus skipped commit')
            await ui.keyboard.press('Enter')
        else:
            await button.click()
        await ui.wait_for_function("()=>!busy&&!document.querySelector('#notification').hidden",polling=20)
        row['trusted']=await ui.evaluate('()=>actions')==[True,True]
        row['confirmed']=await ui.locator('#notification').inner_text()==RECEIPT
    row['after']=await app.evaluate(READ)
    await app.wait_for_timeout(360)
    row['late']=await app.evaluate(READ)
    if mode=='edit-before-undo':
        await app.locator('#major').fill('My new major')
        await app.locator('#major').blur()
        await app.wait_for_timeout(500)
    undo=ui.locator('[data-action=undo]')
    if await undo.count():
        await undo.click()
        await ui.wait_for_function("()=>!busy&&lastAction==='undo'",polling=20)
        await app.wait_for_timeout(150)
    row['undo']=await app.evaluate(READ)
    row['samePage']=app.url==url and ui.url==endpoint
    row['unchangedProfile']=await sw.evaluate('()=>chrome.storage.local.get(null)')=={'profile':PROFILE}
    check(row,case)
    return row


def files():
    sources=[Path(__file__),HERE/'sources.json',HERE/'program-select.patch',
             HERE.parent/'link_tray/stage.py',HERE.parent/'navigation/browser.py',
             HERE.parent/'navigation/protocol.py']
    return {str(p.relative_to(ROOT)):digest(p) for p in sources}


def summarize(rows):
    require([r['case'] for r in rows]==list(map(list,CASES)),'Plan mismatch')
    for r,c in zip(rows,CASES,strict=True):
        check(r,c)
    return dict(scheduled=len(rows),offered=sum(r['offer'] for r in rows),
                confirmed=sum(r['confirmed'] for r in rows),
                fields=sum(len(r['late']['values']) for r in rows if r['confirmed']),
                unconfirmedWithWrites=sum(not r['confirmed'] and bool(r['late']['events']) for r in rows),
                undos=sum(r['undo']['events']!=r['late']['events'] for r in rows))


def verify(path):
    doc=json.loads(path.read_text())
    require(not doc['pilot'] and doc['scripts']==files() and doc['archive']==digest(BASE),'Inputs changed')
    with tempfile.TemporaryDirectory() as tmp:
        _,prototype=prepare(Path(tmp),'program-select')
        require(doc['build']['sources']==tree(prototype),'Wrong installed sources')
    require(summarize(doc['rows'])==doc['summary'],'Inconsistent summary')
    print(json.dumps(doc['summary']))


async def run(out,pilot):
    import browser
    from playwright.async_api import async_playwright
    browser.HOST=HOST
    require(not out.exists(),'Use a fresh path')
    doc=dict(pilot=pilot,scripts=files(),archive=None if pilot else digest(BASE),rows=[])
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            _,prototype=prepare(work,'program-select',ROOT/'extension' if pilot else BASE)
            ctx,doc['build'],state=await browser.setup(pw,work/'installed',prototype)
            try:
                ctx.set_default_timeout(6500)
                await ctx.service_workers[0].evaluate('profile=>chrome.storage.local.set({profile})',PROFILE)
                for case in CASES:
                    print(*case,flush=True)
                    doc['rows'].append(await one(state,case,browser.load_fixture))
            finally:
                await ctx.close()
    doc['summary']=summarize(doc['rows'])
    out.parent.mkdir(exist_ok=True,parents=True)
    with out.open('x') as f:
        json.dump(doc,f,indent=1)
    if not pilot:
        verify(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify',type=Path)
    mode.add_argument('--out',type=Path)
    parser.add_argument('--pilot',action='store_true')
    args=parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        asyncio.run(run(args.out,args.pilot))
