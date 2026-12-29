"""Exercise cross-site learning using the real side panel and offline fixtures."""
import asyncio
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
EXT = Path(os.environ.get('FIELDWORK_EXTENSION', ROOT/'extension'))
OUTPUT = Path(os.environ.get('FIELDWORK_OUTPUT', ROOT/'.tmp/suggestions'))
URL_A='http://localhost/first'
URL_B='http://127.0.0.1/other'
URL_C='http://localhost/third'
PAGE = '<form><label>{}<input id="answer" type="url"></label><label>First name<input id="first"></label></form>'
SITE = 'https://example.org'


async def check(pw, tmp):
    ext=tmp/'extension'
    shutil.copytree(EXT,ext)
    manifest=json.loads((ext/'manifest.json').read_text())
    manifest['host_permissions']=['http://localhost/*','http://127.0.0.1/*']
    (ext/'manifest.json').write_text(json.dumps(manifest))
    ctx=await pw.chromium.launch_persistent_context(str(tmp/'browser'),channel='chromium',
        headless=True,ignore_default_args=['--disable-extensions'],
        args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    checks = []
    try:
        await ctx.set_offline(True)
        if not ctx.service_workers:
            await ctx.wait_for_event('serviceworker',timeout=30000)
        sw=ctx.service_workers[0]
        await sw.evaluate("async site=>chrome.storage.local.set({profile:{firstName:'Morgan',website:site}})",SITE)
        ui, app=await ctx.new_page(),await ctx.new_page()
        ui.set_default_timeout(20000)
        app.set_default_timeout(20000)
        async def fixture(rt):
            req=rt.request
            key=req.url.split('?')[0]
            if req.method!='GET' or key not in [URL_A,URL_B,URL_C]:
                return await rt.abort()
            title={URL_A:'Showcase URL',URL_B:'Please share your showcase link',URL_C:'Showcase URL'}[key]
            markup=PAGE.format(title)
            if req.url.endswith('=duplicate'):
                markup=markup.replace('</form>','<label>Showcase URL<input id="answer2" type="url"></label></form>')
            return await rt.fulfill(content_type='text/html',body=markup)
        await app.route('**/*',fixture)
        await app.goto(URL_A+'?v=1')
        await app.bring_to_front()
        await ui.goto(sw.url.rsplit('/',1)[0]+'/panel.html')
        card=ui.locator('article').filter(has_text='howcase')
        answer=app.locator('#answer')
        async def idle():
            await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled")
        async def rescan(site,n):
            await idle()
            await app.goto(site+'?v='+str(n))
            await app.bring_to_front()
            await ui.locator('#rescan').click()
            await expect(card).to_be_visible()
            await idle()
        async def current_memory():
            return await sw.evaluate("async ()=>(await chrome.storage.local.get('memory')).memory||[]")
        async def toggle(on):
            await ui.locator('#settings').click()
            control=ui.locator('#localSuggestions')
            assert (await control.is_checked()) != on
            await control.set_checked(on)
            await ui.wait_for_function("async v => (await chrome.storage.local.get('localSuggestions')).localSuggestions===v",arg=on)
            await ui.locator('#fillTab').click()
            await expect(card).to_be_visible()
            await idle()
        async def teach():
            if await card.locator('summary').count():
                await card.locator('summary').click()
            await card.locator('[data-link]').select_option('website')
            await card.locator('[data-remember]').check()
            await card.locator('[data-action^="apply:"]').click()
            await expect(answer).to_have_value(SITE)
            await idle()
        await expect(card).to_be_visible()
        await idle()
        assert not (await ui.locator('#localSuggestions').is_checked())
        await teach()
        assert 'ml' not in (await current_memory())[0]
        checks.append('off by default')
        await rescan(URL_A,2)
        await toggle(True)
        await teach()
        m=(await current_memory())[0]
        assert m['ml']['until'][0]==0 and m['ml']['until'][1]>0
        checks.append('no retroactive learning')
        suggest=card.locator('[data-action^="suggest:"]')
        await rescan(URL_B,3)
        await expect(suggest).to_have_count(0)
        await rescan(URL_A,4)
        await teach()
        await app.goto(URL_A+'?v=duplicate')
        await app.bring_to_front()
        await ui.locator('#rescan').click()
        await expect(card).to_have_count(2)
        await idle()
        for j in range(2):
            await expect(card.nth(j)).to_contain_text('Repeated question')
        await ui.locator('[data-action=fill]').click()
        await expect(app.locator('#first')).to_have_value('Morgan')
        await idle()
        await expect(answer).to_have_value('')
        await expect(app.locator('#answer2')).to_have_value('')
        checks.append('duplicate questions cannot share one association')
        await rescan(URL_B,5)
        await expect(suggest).to_be_visible()
        await ui.locator('[data-action="fill"]').click()
        await expect(app.locator('#first')).to_have_value('Morgan')
        await idle()
        await expect(answer).to_have_value('')
        checks.append('two-document transfer is review only')
        await suggest.click()
        await expect(card.locator('[data-value]')).to_have_value(SITE)
        await expect(answer).to_have_value('')
        for k in ('remember','auto'):
            assert not await card.locator(f'[data-{k}]').is_checked()
        await answer.evaluate("el=>el.setAttribute('aria-description','reference contact for a hiring manager')")
        await card.locator('[data-action^="apply:"]').click()
        await idle()
        await expect(answer).to_have_value('')
        assert len(await current_memory())==1
        checks.append('changed context cancels a stale reviewed suggestion')
        await rescan(URL_C,6)
        await suggest.click()
        await card.locator('[data-remember]').check()
        await card.locator('[data-action^="apply:"]').click()
        await expect(answer).to_have_value(SITE)
        await idle()
        assert (await current_memory())[0].get('ml')
        await ui.locator('[data-action="undo"]').click()
        await idle()
        await expect(answer).to_have_value('')
        m=(await current_memory())[0]
        assert 'ml' not in m and not m['votes'] and not m['auto']
        checks.append('undo revokes the last explicit confirmation')
        await rescan(URL_B,7)
        await expect(suggest).to_be_visible()
        await toggle(False)
        assert not any('ml' in m for m in await current_memory())
        await toggle(True)
        await expect(suggest).to_have_count(0)
        checks.append('turning off erases cross-site evidence')
        await ui.locator('#settings').click()
        ui.once('dialog',lambda d:d.accept())
        await ui.locator('#reset').click()
        await expect(ui.locator('[data-action=setup]')).to_be_visible()
        assert not await sw.evaluate('async()=>chrome.storage.local.get(null)')
        checks.append('delete removes profile and learning')
        return dict(version=manifest['version'],browser=ctx.browser.version,offline=True,passed=checks,
                    sources={str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest()
                             for f in sorted(EXT.rglob('*')) if f.is_file()})
    except Exception:
        print('Completed:',checks,flush=True)
        print((await ui.locator('body').inner_text())[-560:],flush=True)
        print((await current_memory())[:1],flush=True)
        raise
    finally:
        await ctx.close()


async def main():
    expect.set_options(timeout=25000)
    with tempfile.TemporaryDirectory() as tmp, (EXT/'manifest.json').open() as f:
        version=json.load(f)['version']
        async with async_playwright() as pw:
            result=await check(pw,Path(tmp))
    OUTPUT.mkdir(exist_ok=True,parents=True)
    (OUTPUT/(version+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(result['passed'])


if __name__=='__main__':
    asyncio.run(main())
