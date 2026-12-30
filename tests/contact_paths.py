"""Synthetic contact and existing answer regression cases in installed Chrome."""
import asyncio
from html import escape
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/contact_paths'))
URL='http://localhost/demo/contacts'
PROFILE=dict(firstName='Robin',email='home@sample.invalid',schoolEmail='college@sample.invalid',
             phone='+1 (202) 555-0127',phoneCode='+1',phoneCountry='United States',
             city='Cambridge',state='MA',country='United States',student='Yes',education=[{}])
WATCH="""<script>
window.events=[];window.submits=0;
addEventListener('submit',e=>{e.preventDefault();submits++},true);
addEventListener('input',e=>{events.push(e.target.dataset.k||'other')},true);
</script>"""
READ="""()=>({
  values:Object.fromEntries([...document.querySelectorAll('[data-k]')].map(e=>[e.dataset.k,
    e.type==='radio'?e.checked:e.value])),
  events:[...events],submits,offline:!navigator.onLine,here:location.pathname
})"""


def text(k,label,kind='text',attrs=''):
    return (f'<div><label for="{k}">{escape(label)}</label>'
            f'<input data-k="{k}" id="{k}" type="{kind}" {attrs}></div>')


def radios(attrs):
    return ('<fieldset><legend>Are you a student?</legend>'
            '<label><input data-k="yes" name="enrollment" type="radio" value="yes">Yes</label>'
            f'<label><input data-k="no" name="enrollment" type="radio" value="no" {attrs}>No</label></fieldset>')


def examples():
    # Every scenario has one untouched, positive control to establish that
    # both Fill and Undo ran, including cases where other writes are refused.
    def case(body,filled,undone=None,*,setup='',between='',events=None,edited=None):
        target=dict(f0=PROFILE['firstName'],**filled)
        expected=dict(f0='',**(undone if undone is not None else dict.fromkeys(filled,'')))
        edits=sorted(events if events is not None else filled)
        return dict(html='<!doctype html><meta charset=utf-8>'+WATCH+'<form id=main>'+
            text('f0','First name')+body+'</form><form id=alt></form><script>'+
            'const focusTarget=document.querySelector("[data-k=f1]");'+setup+'</script>',
            filled=target,undone=expected,events=sorted(['f0',*edits]),between=between,edited=edited)
    yield 'email-pair',case(text('email','Personal email','email')+
        text('schoolEmail','Student email (required)','email')+
        text('confirmEmail','Confirm your university email','email'),
        dict(email=PROFILE['email'],schoolEmail=PROFILE['schoolEmail'],confirmEmail=PROFILE['schoolEmail']))
    yield 'phone-parts',case(text('phoneCode','Calling code','tel','autocomplete=tel-country-code')+
        text('phone','Mobile number','tel','autocomplete=tel-national')+
        text('f1','Telephone number including calling code','tel'),
        dict(phoneCode='+1',phone='2025550127',f1='+12025550127'))
    yield 'no-national-truncation',case(text('f1','Phone number without country code','tel')+
        text('f2','Phone number including country code','tel','maxlength="10"')+
        text('f3','Phone number','tel','autocomplete="tel-local-suffix"'),
        dict(f1='2025550127',f2='',f3=''),events=['f1'])
    yield 'different-owner',case('<fieldset><legend>Mentor</legend>'+
        text('f1','Your student email','email')+text('f2','Phone number with country code','tel')+'</fieldset>',
        dict(f1='',f2=''),events=[])
    yield 'existing-contact',case(text('f1','Your academic email','email','value="mine@test.invalid"'),
        dict(f1='mine@test.invalid'),dict(f1='mine@test.invalid'),events=[])
    for slug,title,kind,code in [
        ('relabel-email','Student email','email',"focusTarget.labels[0].textContent='Advisor email'"),
        ('relabel-phone','Phone number with country code','tel',"focusTarget.labels[0].textContent='Supervisor phone'"),
        ('change-format','Phone number','tel',"focusTarget.autocomplete='tel-national'"),
        ('change-form','City','text',"focusTarget.setAttribute('form','alt')"),
        ('readonly','City','text','focusTarget.readOnly=true'),
        ('shorter','City','text','focusTarget.maxLength=2'),
        ('focus-redirect','City','text',"document.querySelector('#f0').focus()"),
        ('new-question','City','text',"focusTarget.labels[0].textContent='School city'")]:
        yield 'focus-'+slug,case(text('f1',title,kind),dict(f1=''),events=[],
             setup="focusTarget.addEventListener('focus',()=>{"+code+"},{once:true})")
    yield 'site-restores',case(text('f1','City'),dict(f1='Earlier answer'),dict(f1='Earlier answer'),
        setup='focusTarget.oninput=()=>{focusTarget.value="Earlier answer"}')
    for name,change in [
        ('label',"focusTarget.labels[0].textContent='Town of birth'"),
        ('lock','focusTarget.readOnly=true'),
        ('form',"focusTarget.setAttribute('form','alt')")]:
        yield 'before-undo-'+name,case(text('f1','City'),dict(f1=PROFILE['city']),dict(f1=PROFILE['city']),
                                       between=change)
    yield 'real-edit',case(text('f1','City'),dict(f1=PROFILE['city']),dict(f1='My correction'),
                           edited='My correction')
    select=('<label for="f1">Country</label><select data-k="f1" id="f1"><option value="">Select</option>'
            '<option value="US">United States</option><option value="CA">Canada</option></select>')
    yield 'select-restore',case(select,dict(f1='US'))
    yield 'select-old-index',case(select,dict(f1='US'),dict(f1='US'),between="""
        const item=new Option("Employer default","changed");item.disabled=true;
        focusTarget.options[0].replaceWith(item)""")
    yield 'radio-restore',case(radios(''),{'yes':True,'no':False},{'yes':False,'no':False},events=['yes'])
    for slug,attrs in [('hidden','hidden'),('disabled','disabled'),('invisible','style="display:none"'),
                       ('aria','aria-disabled="true"')]:
        prior={'yes':False,'no':True}
        yield 'existing-radio-'+slug,case(radios('checked '+attrs),prior,prior,events=[])
    moved={'yes':False,'no':True}
    for slug,operation in [('reassigned',"no.name='new'"),('disabled','no.disabled=true'),
                           ('other-form',"no.setAttribute('form','alt')")]:
        yield 'radio-undo-'+slug,case(radios(''),moved,moved,events=['no'],
            setup="const no=document.querySelector('[data-k=no]')",between=operation)
    for slug,operation in [('name',"no.name='saved'"),('form',"no.setAttribute('form','alt')")]:
        attr='name=saved' if slug=='name' else 'form=alt name=enrollment'
        retained=f'<input type=radio hidden checked data-k=saved value=prior {attr}>'
        expected={'yes':False,'no':False,'saved':True}
        yield 'radio-prior-'+slug,case(radios('')+retained,expected,expected,events=[],
            setup="const no=document.querySelector('[data-k=no]');f0.oninput=()=>{"+operation+"}")
    for slug,label,expected in [
        ('city-and-state','Current location (city, state)','Cambridge, MA'),
        ('state-name','State (full name)','Massachusetts'),
        ('state-code','State abbreviation','MA'),
        ('canadian','Canadian province',''),
        ('postal','Please enter your city and postal code',''),
        ('other-country','State and country',''),
        ('office','Preferred office location','')]:
        yield 'place-'+slug,case(text('f1',label),dict(f1=expected),events=['f1'] if expected else [])
    yield 'place-heading',case('<section><h3>Relocation</h3>'+text('f1','City')+'</section>',dict(f1=''),events=[])
    yield 'place-help',case(text('f1','City',attrs='aria-describedby="purpose"')+
        '<small id="purpose">Choose a preferred office city</small>',dict(f1=''),events=[])
    yield 'place-changed-region',case(text('f1','State'),dict(f1=''),events=[],
        setup="focusTarget.onfocus=()=>focusTarget.setAttribute('aria-description','Canadian province')")
    for slug,label,opts,expected in [
        ('city-region','City',['Cambridge, MA','Cambridge, UK'],'a'),
        ('same-name','City',['Cambridge, ON, Canada','Cambridge, Massachusetts, US'],'b'),
        ('unqualified','City',['Cambridge','Cambridge, ME'],''),
        ('tie','Location',['Cambridge, Massachusetts','Cambridge, MA, USA'],''),
        ('province-conflict','Location',['Cambridge, MA, Canada','Cambridge, ON'],''),
        ('combined','City and state',['Cambridge, ME','Cambridge, MA'],'b'),
        ('state-menu','State',['Maryland (MD)','Massachusetts (MA)'],'b'),
        ('state-conflict','State',['MA (Maine)','GA'],''),
        ('state-tie','State',['Massachusetts','MA'],''),
        ('state-code-collision','State',['Massachusetts','Maine'],'')]:
        keys=['a','a' if slug=='state-code-collision' else 'b']
        choices=''.join(f'<option value="{k}">{escape(v)}</option>' for k,v in zip(keys,opts,strict=True))
        menu=(f'<label for="f1">{escape(label)}</label><select data-k="f1" id="f1">'
              f'<option value="">Select</option>{choices}</select>')
        yield 'place-'+slug,case(menu,dict(f1=expected),events=['f1'] if expected else [])


CASES=dict(examples())


def correct(name,row):
    c=CASES[name]
    if not row['filled'] or not row['undone']:
        return False
    for phase in ('filled','undone'):
        obs=row[phase]
        if (not obs['offline'] or obs['submits'] or obs['here']!='/demo/contacts' or
                obs['values']!=c[phase]):
            return False
    old,new=(row[k]['events'] for k in ('filled','undone'))
    return (sorted(old)==c['events'] and new[:len(old)]==old and
            new[len(old):].count('f0')==1 and not row['problem'] and row['unchanged'])


async def attempt(ctx,state,case,load_fixture,ready):
    endpoint,app,panel,fixtures=state
    await panel.goto('about:blank')
    fixtures[URL]=case['html']
    await load_fixture(app,URL)
    worker=ctx.service_workers[0]
    profile=case.get('profile',PROFILE)
    await worker.evaluate('x=>chrome.storage.local.set({profile:x,memory:[]})',profile)
    await panel.goto(endpoint)
    await panel.wait_for_function(ready,polling=25,timeout=6000)
    if await panel.evaluate('navigator.onLine'):
        await ctx.set_offline(False)
        await ctx.set_offline(True)
    async def operate(op):
        action=panel.locator('#actions [data-action='+op+']')
        assert await action.count()==1 and await action.is_enabled()
        await action.evaluate('b=>b.click()')
        await panel.wait_for_function('op=>!busy&&(problem||lastAction===op)',arg=op,polling=20,timeout=5500)
        await app.wait_for_timeout(80)
        return await app.evaluate(READ)
    before=await operate('fill')
    if case['between']:
        await app.evaluate('()=>{'+case['between']+'}')
    if case['edited']:
        await app.locator('#f1').fill(case['edited'])
    after=await operate('undo')
    saved=await worker.evaluate("()=>chrome.storage.local.get(['profile','memory'])")
    assert panel.url==endpoint and app.url==URL
    return dict(filled=before,undone=after,problem=bool(await panel.evaluate('problem')),
                unchanged=saved==dict(profile=profile,memory=[]))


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
                for name,c in CASES.items():
                    if name.startswith(('radio-undo-','radio-prior-')):
                        c=c|dict(profile=PROFILE|dict(student='No'))
                    row=await asyncio.wait_for(attempt(ctx,state,c,load_fixture,READY),35)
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
