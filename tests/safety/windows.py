"""Check panel state across concurrent updates using a second extension page."""
import argparse
import asyncio
import json
from pathlib import Path
import tempfile
import time

from playwright.async_api import async_playwright, expect

from profile import ROOT, URL, OLD, NEW, stage

NAMES = ['Documentation URL','Code samples','Lab URL']
LOCK = 'fieldwork-profile-edit'


async def suite(source):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        ext, version, sources = stage(source, folder)
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                str(folder / 'profile'), channel='chromium', headless=True, service_workers='block',
                ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}', f'--load-extension={ext}', '--disable-background-networking'])
            try:
                if not ctx.service_workers:
                    await ctx.wait_for_event('serviceworker', timeout=30000)
                sw = ctx.service_workers[0]
                ui, other, app = await ctx.new_page(), await ctx.new_page(), await ctx.new_page()
                endpoint = sw.url.rsplit('/',1)[0]+'/panel.html'
                # Use a passive extension resource as the concurrent writer. No application JS.
                await other.goto(sw.url.rsplit('/',1)[0]+'/manifest.json')
                await app.route('**/*', lambda rt: rt.fulfill(
                    body='<form><label>First name<input></label></form>',content_type='text/html')
                    if rt.request.url==URL and rt.request.method=='GET' else rt.abort())
                await app.goto(URL)
                await ctx.set_offline(True)
                await app.wait_for_function('()=>!navigator.onLine')
                await app.bring_to_front()
                ui.set_default_timeout(15000)
                results = {}
                items = [dict(id=str(i), scope='localhost', label=label, value='link-'+str(i),
                              expires=int(time.time()*1000)+86400000) for i,label in enumerate(NAMES)]
                async def store(**values):
                    await other.evaluate('x=>chrome.storage.local.set(x)',values)
                async def state():
                    return await other.evaluate('()=>chrome.storage.local.get(null)')
                async def reset():
                    await ui.goto('about:blank')
                    await other.evaluate('()=>chrome.storage.local.clear()')
                    await store(profile=OLD,memory=items[:2],localSuggestions=False)
                    await ui.goto(endpoint)
                    await expect(ui.locator('[data-action=fill]')).to_be_visible()
                    await ui.locator('#settings').click()
                    await expect(ui.locator('#saved h3')).to_have_count(2)
                async def lock():
                    await other.evaluate("""key=>new Promise(acquired=>{
                      navigator.locks.request(key,()=>new Promise(release=>{window.unlock=release;acquired()}))
                    })""", LOCK)
                async def release():
                    await other.evaluate('()=>window.unlock()')
                    await ui.wait_for_timeout(450)
                async def audit(name, ok):
                    assert not await app.evaluate('navigator.onLine')
                    assert not await app.locator('input').input_value()
                    results[name] = bool(ok)
                    print('PASS' if ok else 'FAIL', name, flush=True)

                await reset()
                await store(memory=[items[2],*items[:2]])
                await ui.wait_for_timeout(400)
                await ui.locator('#saved .card').filter(has_text=NAMES[0]).locator('button').click()
                await ui.wait_for_timeout(400)
                await audit('delete-stable-identity', (await state())['memory']==[items[2],items[1]])

                await reset()
                await lock()
                await ui.locator('#localSuggestions').check()
                await ui.wait_for_timeout(250)
                await store(memory=[items[2]])
                await release()
                saved = await state()
                await audit('concurrent-toggle', saved['memory']==[items[2]] and saved['localSuggestions'])

                await reset()
                await lock()
                await ui.locator('#saved .card').first.locator('button').click()
                await ui.wait_for_timeout(250)
                await store(memory=[items[2],*items[:2]])
                await release()
                await audit('concurrent-forget', (await state())['memory']==[items[2],items[1]])

                for action in ('forget','reset'):
                    await reset()
                    await lock()
                    ui.once('dialog', lambda d:d.accept())
                    await ui.locator('#'+action).click()
                    await ui.wait_for_timeout(300)
                    before = await state()
                    await store(profile=NEW,memory=[items[2]])
                    await release()
                    saved = await state()
                    await audit('different-person-'+action, before.get('profile')==OLD and
                                before.get('memory')==items[:2] and saved.get('profile')==NEW
                                and saved.get('memory')==[items[2]])
                await reset()
                await store(profile=NEW,memory=[items[2]])
                await ui.wait_for_timeout(500)
                visible = await ui.locator('#saved').inner_text()
                await audit('different-person-view', all(n not in visible for n in NAMES[:2]))
                await ui.locator('#settings').click()
                await ui.locator('#settings').click()
                ui.once('dialog', lambda d:d.accept())
                await ui.locator('#forget').click()
                await ui.wait_for_timeout(450)
                saved = await state()
                await audit('current-forget', saved.get('profile')==NEW and not saved.get('memory'))
                return dict(version=version, sources=sources, offline=True, browser=ctx.browser.version, checks=results)
            finally:
                await ctx.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'extension')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    assert __debug__ and not args.out.exists()
    report = asyncio.run(suite(args.source.resolve()))
    with args.out.open('x') as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write('\n')
    assert all(report['checks'].values()), [k for k,v in report['checks'].items() if not v]
