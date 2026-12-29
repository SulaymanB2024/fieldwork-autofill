"""Offline native decisions and required-question navigation via the installed panel."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/guided'))
URL='http://localhost/application/check'
FORM="""<!doctype html><meta charset=utf-8>
<form>
<label>First name<input id=name required></label>
<label id=ask for=auth>Are you legally authorized to work in Canada?</label>
<select id=auth required><option value="">Select</option><option value="n">No</option><option value="y">Yes</option></select>
<fieldset><legend>Will you require visa sponsorship?</legend>
<label><input type=radio required name=group id=sy value=yes>Yes</label>
<label><input type=radio name=group id=sn value=no>No</label></fieldset>
<div><label>Are you willing to relocate? *</label><div>
<button type=button id=ty data-option=yes aria-pressed=false>Yes</button>
<button type=button id=tn data-option=no aria-pressed=false>No</button>
</div></div>
<label>Cover letter<textarea id=essay required></textarea></label>
<label>I consent to processing my information<input id=privacy required type=checkbox></label>
<label>Can you confirm you have a work permit?
<select id=attest required><option value="">Select</option><option>Yes</option><option>No</option></select></label>
<button type=submit>Submit application</button>
</form>
<script>
window.submits=0;
window.changes=[];
addEventListener('change',e=>changes.push(e.target.id),true);
addEventListener('submit',e=>{e.preventDefault();submits++},true);
for(const el of document.querySelectorAll('[data-option]'))el.onclick=()=>{
  for(const b of el.parentElement.children)b.setAttribute('aria-pressed',b===el?'true':'false');
};
</script>"""
READ="""()=>[document.querySelector('#name').value,document.querySelector('#auth').value,
   document.querySelector('input[type=radio]:checked')?.id||'',
   document.querySelector('[data-option][aria-pressed=true]')?.id||'',
   document.querySelector('#privacy').checked,document.querySelector('#attest').value]"""
EMPTY=['','','','',False,'']


async def suite(pw,folder):
    ext=folder/'extension'
    shutil.copytree(EXT,ext)
    m=json.loads((ext/'manifest.json').read_text())
    m['host_permissions']=['http://localhost/*']
    (ext/'manifest.json').write_text(json.dumps(m))
    ctx=await pw.chromium.launch_persistent_context(str(folder/'profile'),channel='chromium',
        headless=True,ignore_default_args=['--disable-extensions'],
        args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    checks=[]
    try:
        sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
        await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'Robin'},localSuggestions:true})")
        ui,app=await ctx.new_page(),await ctx.new_page()
        await ui.set_viewport_size({'width':315,'height':850})
        await app.route('**/*',lambda rt:rt.fulfill(content_type='text/html',body=FORM)
            if rt.request.url==URL and rt.request.method=='GET' else rt.abort())
        await app.goto(URL)
        await ctx.set_offline(True)
        await app.wait_for_function("()=>!navigator.onLine")
        await app.bring_to_front()
        await ui.goto(sw.url.rsplit('/',1)[0]+'/panel.html')
        async def click(action):
            await ui.locator('[data-action="'+action+'"]').click(timeout=20000)
        async def ready():
            await ui.wait_for_function("""()=>!document.querySelector('[data-action=cancel]') &&
              !document.querySelector('#rescan').disabled && !!document.querySelector('#actions button')""",
              polling=35,timeout=20000)
        async def decide(label,value):
            card=ui.locator('article').filter(has_text=label)
            await card.locator(f'[data-action^="decide:"][data-action$=":{value}"]').click(timeout=12000)
            await ready()
        async def assert_safe():
            assert await app.evaluate('()=>!navigator.onLine&&window.submits===0') and app.url==URL
            assert not await sw.evaluate("async()=> (await chrome.storage.local.get('memory')).memory?.length")
        async def reset():
            await assert_safe()
            await app.set_content(FORM)
            await ui.locator('#rescan').click()
            await expect(ui.locator('[data-action=fill]')).to_be_visible()
            await ready()
        await expect(ui.locator('[data-action=fill]')).to_be_visible()
        choices=ui.locator('[data-choice]')
        assert await choices.count()==3,await ui.locator('#review').inner_text()
        assert await ui.locator('[data-choice] button').count()==6
        assert not await ui.locator('[data-choice] :is(input,select,[aria-pressed=true])').count()
        assert await app.evaluate(READ)==EMPTY
        checks.append('three_unselected_pairs_no_attestations')
        await click('fill')
        await ready()
        assert await app.evaluate(READ)==['Robin',*EMPTY[1:]]
        assert await ui.evaluate('()=>document.documentElement.scrollWidth<=innerWidth')
        checks.append('ordinary_fill_does_not_answer_personal_decisions')
        await click('nextRequired')
        await expect(app.locator('#auth')).to_be_focused()
        assert await app.evaluate(READ)==['Robin',*EMPTY[1:]]
        checks.append('focus_without_write')
        await app.evaluate("document.querySelector('#name').value='Changed by site'")
        await decide('authorized','Yes')
        assert await app.evaluate(READ)==['Changed by site','y','','',False,'']
        await click('filter:all')
        assert 'Robin' not in await ui.locator('article').filter(has_text='First name').inner_text()
        checks.extend(['explicit_select','correction_invalidates_old_success'])
        await decide('visa sponsorship','No')
        assert await app.evaluate(READ)==['Changed by site','y','sn','',False,'']
        await decide('willing to relocate','Yes')
        assert await app.evaluate(READ)==['Changed by site','y','sn','ty',False,'']
        await assert_safe()
        checks.extend(['explicit_radio','explicit_toggle','no_learning'])
        await click('nextRequired')
        await expect(app.locator('#essay')).to_be_focused()
        await app.locator('#essay').fill('Written on the page')
        await click('nextRequired')
        await expect(app.locator('#privacy')).to_be_focused()
        assert await app.locator('#essay').input_value()=='Written on the page'
        assert not await app.locator('#privacy').is_checked()
        checks.append('guide_keeps_essay_and_leaves_consent_empty')
        await reset()
        await decide('authorized','No')
        assert (await app.evaluate(READ))[1]=='n'
        await click('undo')
        await ready()
        assert await app.evaluate(READ)==EMPTY
        checks.append('undo_native_decision')
        for label,script,answer in [
            ('manual_change',"document.querySelector('#auth').value='n'",'n'),
            ('wording_change',"document.querySelector('#ask').textContent='Are you authorized to work in Brazil?'",''),
            ('extra_option',"document.querySelector('#auth').add(new Option('Not sure','other'))",''),
            ('option_relabel',"document.querySelector('#auth').options[1].text='No, I agree'",''),
            ('new_help_text',"document.querySelector('#auth').setAttribute('aria-describedby','extra')",''),
            ('new_disabled',"document.querySelector('#auth').disabled=true",'')
        ]:
            await reset()
            await app.evaluate(script)
            await decide('authorized','Yes')
            assert await app.evaluate(READ)==['',answer,'','',False,''],label
            checks.append(label)
        await assert_safe()
        return dict(version=m['version'],offline=True,submitEvents=0,checks=checks,browser=ctx.browser.version,
                    sources={str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest()
                             for f in sorted(EXT.rglob('*')) if f.is_file()})
    finally:
        await ctx.close()


async def main():
    expect.set_options(timeout=16000)
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as folder:
            data=await suite(pw,Path(folder))
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/(data['version']+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    print('PASS',len(data['checks']),'guided panel actions and protections')


if __name__=='__main__':
    asyncio.run(main())
