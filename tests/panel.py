"""Exercise the packaged side panel as an extension document beside a local test form.
The only installation difference is localhost approval using a disposable manifest.
"""
from pathlib import Path
import asyncio, json, os, shutil, sys, tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'/'controlled'))
import evaluate as ev
from playwright.async_api import expect

OUT=ROOT/'results'/'panel'
async def test():
    OUT.mkdir(parents=True,exist_ok=True)
    c=next(c for c in ev.suite('dev') if c['family']=='declarations')
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        folder=Path(work)/'extension'
        shutil.copytree(ev.EXT,folder)
        hashes={p.name:ev.digest(p) for p in folder.glob('*') if p.is_file()}
        manifest=folder/'manifest.json'
        m=json.loads(manifest.read_text())
        m['optional_host_permissions'].remove(ev.AUTH)
        m['host_permissions']=[ev.AUTH]
        manifest.write_text(json.dumps(m))
        async with ev.async_playwright() as pw:
            opts={'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {'channel':'chromium'}
            ctx=await pw.chromium.launch_persistent_context(str(Path(work)/'profile'),**opts,headless=True,
              ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={folder}',f'--load-extension={folder}'])
            try:
                await ctx.set_offline(True)
                if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=24000)
                worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension:'))
                panel=await ctx.new_page()
                panel.set_default_timeout(9000)
                await panel.set_viewport_size(dict(width=390,height=910))
                app=await ctx.new_page()
                url=ev.URL+'family'
                await app.route('**/*',lambda rt:rt.fulfill(body=c['html'],content_type='text/html; charset=utf-8')
                    if rt.request.url in [url,url+'-different'] and rt.request.method=='GET' else rt.abort())
                await app.goto(url)
                await app.bring_to_front()
                await panel.goto(worker.url.rsplit('/',1)[0]+'/panel.html')
                family=app.locator('#'+c['items'][1]['id'])
                card=panel.locator('article').filter(has_text=c['items'][1]['label'])
                try:
                    await panel.locator('[data-action=setup]').wait_for()
                    await panel.screenshot(path=OUT/'start.png')
                    await panel.locator('[data-action=setup]').click()
                    for k in ['firstName','lastName','email']:
                        await panel.locator('[data-prop="'+k+'"]').fill(c['profile'][k])
                    await panel.locator('[data-action=save]').click()
                    await card.locator('select').wait_for()
                    await panel.locator('#notification').wait_for(state='hidden')
                    await panel.screenshot(path=OUT/'review.png')
                    assert await card.locator('select').input_value()=='No'
                    assert await family.input_value()==''
                    await panel.locator('[data-action=fill]').click()
                    await panel.locator('[data-action=undo]').wait_for()
                    assert await family.input_value()==''
                    assert await card.locator('select').input_value()=='No'
                    warning=await panel.locator('#warning').inner_text()
                    assert 'unconfirmed' in warning.lower()
                    await card.locator('select').select_option(label='Yes')
                    assert await family.input_value()==''
                    await card.locator('[data-remember]').check()
                    await card.locator('[data-action^="apply:"]').click()
                    await expect(family).to_have_value('yes')
                    await expect(panel.locator('#notification')).to_contain_text('Answer confirmed')
                    after=await app.evaluate(ev.OBSERVE,[e['id'] for e in c['items']])
                    assert not after['actions']
                    assert [v['value'] for v in after['readings']]==[c['profile']['lastName'],'yes','','','','']
                    await panel.locator('[data-action=undo]').click()
                    await expect(family).to_have_value('')
                    await expect(card.locator('select')).to_have_value('Yes')
                    await app.goto(url+'-different')
                    await panel.locator('#rescan').click()
                    await expect(card.locator('select')).to_have_value('No')
                    await family.evaluate("e=>e.add(new Option('Other','other'))")
                    await card.locator('[data-action^="apply:"]').click()
                    await expect(panel.locator('#notification')).to_contain_text('question changed')
                    assert await family.input_value()==''
                    await panel.locator('#settings').click()
                    await panel.locator('[data-action^="delete:"]').click()
                    await expect(panel.locator('#saved')).to_contain_text('No saved answers')
                    assert await worker.evaluate('async ()=>(await chrome.storage.local.get("memory")).memory.length')==0
                    result=dict(checked_at=ev.timestamp(),source_hashes=hashes,version=ctx.browser.version,
                     method='Extension document at panel width next to foreground fixture. Preapproved localhost in disposable manifest. Offline.',
                     profile_created=True,suggestion='No',warning=warning,before_confirmation='',applicant_choice='Yes',
                     verified_choice=after['readings'][1]['value'],unrelated_edits=0,submit_attempts=0,
                     regression_checks=['native undo','same question memory','other scope isolation','changed options rejected','delete memory'])
                    (OUT/'panel.json').write_text(json.dumps(result,indent=2)+'\n')
                    print('PASS panel, profile, suggestion, edit, confirmation, undo, scope, stale menu and delete')
                except Exception:
                    print(await panel.locator('body').inner_text(),file=sys.stderr)
                    raise
            finally:
                await ctx.close()
if __name__=='__main__':asyncio.run(test())
