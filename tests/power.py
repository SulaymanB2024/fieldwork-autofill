"""Run the installed MV3 panel offline. A click is never counted as a successful write."""
from pathlib import Path
import asyncio, hashlib, io, json, os, shutil, tempfile, time
from playwright.async_api import async_playwright, expect
from reportlab.pdfgen.canvas import Canvas
ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
def pdf():
    b=io.BytesIO()
    d=Canvas(b,invariant=True)
    for n,t in enumerate(['Morgan Example','demo@example.invalid','+1 617 555 0138','https://github.com/example-qa']):
        d.drawString(80,720-30*n,t)
    d.showPage();d.save()
    return b.getvalue()
async def main():
    checks={}
    expect.set_options(timeout=16000)
    with tempfile.TemporaryDirectory() as tmp, (EXT/'manifest.json').open() as src:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        m=json.load(src)
        m['host_permissions']=['http://localhost/*']
        (ext/'manifest.json').write_text(json.dumps(m))
        checks.update(version=m['version'],sources={str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(EXT.rglob('*')) if f.is_file()})
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'browser'),channel='chromium',headless=True,
                ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                await ctx.set_offline(True)
                if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=24000)
                sw=ctx.service_workers[0]
                ui,app=await ctx.new_page(),await ctx.new_page()
                ui.set_default_timeout(9000)
                app.set_default_timeout(9000)
                url='http://localhost/apply/firm'
                markup='<form><label>Showcase URL<input id=answer type=url></label><label>First Name<input id=name></label><label>Resume<input type=file id=resume></label></form>'
                await app.route('**/*',lambda rt:rt.fulfill(body=markup,content_type='text/html') if rt.request.url.startswith(url) and rt.request.method=='GET' else rt.abort())
                await app.goto(url+'?run=1')
                await app.bring_to_front()
                await ui.goto(sw.url.rsplit('/',1)[0]+'/panel.html')
                async def click(name):await ui.locator('[data-action="'+name+'"]').click()
                await click('setup')
                prop=lambda k:ui.locator('[data-prop="'+k+'"]').first
                await prop('firstName').fill('Morgan')
                await prop('email').fill('chosen@example.invalid')
                await ui.locator('#pdf').set_input_files({'name':'test.pdf','mimeType':'application/pdf','buffer':pdf()})
                await expect(prop('github')).to_have_value('https://github.com/example-qa',timeout=16000)
                await expect(prop('phone')).to_have_value('+1 617 555 0138')
                await expect(prop('email')).to_have_value('chosen@example.invalid')
                checks['pdfContactExtractionWithoutOverwrite']=True
                website='https://example.org'
                await prop('website').evaluate("e=>e.closest('details').open=true")
                await prop('website').fill(website)
                await click('save')
                field=app.locator('#answer')
                card=ui.locator('article').filter(has_text='Showcase URL')
                stored='async ()=>(await chrome.storage.local.get("memory")).memory?.[0]'
                async def rescan(n):
                    await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                    await app.goto(url+'?run='+str(n))
                    await app.bring_to_front()
                    await ui.locator('#rescan').click()
                    await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                    await expect(card).to_be_visible()
                checks['visits']=[]
                for n in [1,2]:
                    if n==2:await rescan(n)
                    await card.wait_for()
                    assert await field.input_value()==''
                    if await card.locator('summary').count():await card.locator('summary').click()
                    await card.locator('[data-link]').select_option('website')
                    await card.locator('[data-auto]').check()
                    await card.locator('[data-action^="apply:"]').click()
                    await expect(field).to_have_value(website)
                    await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                    await expect(ui.locator('#notification')).to_contain_text('confirmed')
                    await ui.wait_for_function("async n=>(await chrome.storage.local.get('memory')).memory?.[0]?.votes===n",arg=n,timeout=12000)
                    memory=await sw.evaluate(stored)
                    assert memory['votes']==n and memory['auto']
                    checks['visits'].append(dict(visit=n,confirmedManually=True,votes=memory['votes']))
                await rescan(3)
                assert await field.input_value()==''
                await click('fill')
                await expect(field).to_have_value(website)
                await expect(app.locator('#name')).to_have_value('Morgan')
                assert await app.locator('#resume').evaluate('e=>!e.files.length')
                checks['visits'].append(dict(visit=3,confirmedManually=False,learnedFill=True))
                await click('undo')
                await expect(field).to_have_value('')
                await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                assert not (await sw.evaluate(stored))['auto']
                await rescan(4)
                await click('fill')
                await expect(app.locator('#name')).to_have_value('Morgan')
                await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                await expect(field).to_have_value('')
                checks['visits'].append(dict(visit=4,confirmedManually=False,learnedFill=False,undoDemoted=True))
                await ui.locator('article').filter(has_text='Resume').locator('[data-action^="attach:"]').click()
                await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled",timeout=20000)
                name=await app.locator('#resume').evaluate('e=>e.files[0]?.name')
                assert name=='test.pdf'
                # No network is available. Test both mid-fill interception and cleanup.
                await app.goto(url+'?run=guard')
                await app.bring_to_front()
                await app.evaluate('''()=>{
                    window.submitEvents=0;
                    const f=document.querySelector('form');
                    f.addEventListener('submit',e=>{e.preventDefault();window.submitEvents++});
                    document.querySelector('#name').addEventListener('input',()=>f.requestSubmit(),{once:true});
                }''')
                protected=await sw.evaluate('''async url=>{
                    const t=(await chrome.tabs.query({active:true,currentWindow:true}))[0];
                    return await globalThis.fieldworkRun(t.id,{firstName:'Morgan'},{mode:'fill',targetURL:url});
                }''',app.url)
                assert protected['cancelled'] and protected['blockedSubmission']
                assert await app.evaluate('()=>window.submitEvents')==0
                assert await app.evaluate("()=>{document.querySelector('form').requestSubmit();return window.submitEvents}") == 1
                checks['submitEventBlockedDuringFillAndGuardRemovedAfterwards']=True
                checks.update(storedPdfOnlyAttachedOnExplicitClick=True,offline=True,browser=ctx.browser.version)
            except Exception:
                print('memory',await sw.evaluate("async ()=>(await chrome.storage.local.get('memory')).memory"),flush=True)
                print((await ui.locator('body').inner_text())[-590:],flush=True)
                raise
            finally:await ctx.close()
    out=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'results'/'power'))
    out.mkdir(parents=True,exist_ok=True)
    (out/(m['version']+'.json')).write_text(json.dumps(checks,indent=2)+'\n')
    print(checks['visits'])
if __name__=='__main__':asyncio.run(main())
