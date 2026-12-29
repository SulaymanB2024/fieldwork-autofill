"""Installed-panel regressions for profile, document and local editing lifetimes."""
import argparse
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

from playwright.async_api import async_playwright, expect


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'bench/scale/Morgan_Testwell_Resume.pdf'
URL = 'http://localhost/application'
OLD = dict(firstName='Alex', lastName='Test', email='first@example.invalid')
NEW = dict(firstName='Sam', lastName='Sample', email='other@example.invalid')
RESET = dict(profile=OLD, resumeRevision='one', resumeName=FILE.name,
             resume=dict(name=FILE.name, data=base64.b64encode(FILE.read_bytes()).decode()),
             memory=[dict(id='test', label='Nickname', value='Alex', time=1)])
HTML = """<!doctype html><meta charset="utf-8">
<form>
<label>First name<input id="given"></label>
<div class="file-upload" role="group" aria-labelledby="prompt" aria-required="true">
    <span class="upload-label" id="prompt">Resume / CV *</span>
    <div id="previous">TOKEN</div>
    <label for="cv">Attach</label><input type="file" id="cv" accept=".pdf" required>
</div>
<button type="submit">Submit</button>
</form>
<script>
window.probe={submits:0,files:[],values:[]};
addEventListener("submit",e=>{e.preventDefault(); probe.submits++},true);
addEventListener("change",e=>{if(e.target.type==="file")probe.files.push(e.target.files[0]?.name)},true);
addEventListener("input",e=>{if(e.target.id==="given")probe.values.push(e.target.value)},true);
</script>"""
EXISTING = {
    'filename': '<span>selected_resume.pdf</span>',
    'cachedDoc': '<a href="/attachment">Previously uploaded CV.docx</a>',
    'removeText': '<button type="button">Remove file</button>',
    'replace': '<button type="button">Replace résumé</button>',
    'hiddenAttachment': '<input type="hidden" name="resume_attachment_id" value="existing">',
    'existingNative': '',
    'late': '',
}
FREE = {
    'clean': '', 'instructions': 'Please attach a document. Accepted file types: .pdf, .docx',
    'unrelatedHidden': '<input type="hidden" name="token" value="123">',
    'emptyMarker': '<input type="hidden" name="resume_attachment_id">',
}


def stage(source, folder):
    ext = folder / 'extension'
    if source.is_file():
        with zipfile.ZipFile(source) as z:
            assert all(n.startswith('extension/') and '..' not in Path(n).parts for n in z.namelist())
            z.extractall(folder)
    else:
        shutil.copytree(source, ext)
    original = {p.relative_to(ext).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(ext.rglob('*')) if p.is_file()}
    manifest = json.loads((ext/'manifest.json').read_text())
    manifest['host_permissions'] = ['http://localhost/*']
    (ext/'manifest.json').write_text(json.dumps(manifest))
    return ext, manifest['version'], original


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
                ui, app = await ctx.new_page(), await ctx.new_page()
                endpoint = sw.url.rsplit('/',1)[0]+'/panel.html'
                ui.set_default_timeout(15000)
                results = {}
                async def intercept(route):
                    if route.request.method == 'GET' and route.request.url == URL:
                        return await route.fulfill(body=HTML.replace('TOKEN',''), content_type='text/html')
                    await route.abort()

                await app.route('**/*', intercept)
                await app.goto(URL)
                await ctx.set_offline(True)
                await app.wait_for_function('()=>!navigator.onLine')
                async def idle():
                    await ui.wait_for_function("""()=>document.querySelector('#rescan') &&
                      !document.querySelector('#rescan').disabled && !document.querySelector('[data-action=cancel]')""")
                async def reset(markup='', native=False):
                    await ui.goto('about:blank')
                    await sw.evaluate('async s=>{await chrome.storage.local.clear();await chrome.storage.local.set(s)}', RESET)
                    await app.set_content(HTML.replace('TOKEN',markup))
                    if native:
                        await app.locator('#cv').set_input_files(dict(name='old.pdf', mimeType='application/pdf',
                                                                      buffer=b'%PDF-1.7\nold\n'))
                        await app.evaluate('()=>{probe.files=[]}')
                    await app.bring_to_front()
                    await ui.goto(endpoint)
                    await expect(ui.locator('[data-action=fill]')).to_be_visible()
                    await idle()
                    assert not await app.evaluate('navigator.onLine')

                async def click(name):
                    await ui.locator('[data-action="'+name+'"]').click()
                    await idle()

                async def audit(label, passed):
                    await app.wait_for_timeout(450)
                    probe = await app.evaluate('()=>window.probe')
                    assert not probe['submits'] and not await app.evaluate('navigator.onLine')
                    results[label] = bool(passed)
                    print('PASS' if passed else 'FAIL', label, flush=True)

                for mode, markup in {**FREE, **EXISTING}.items():
                    await reset(markup, mode == 'existingNative')
                    combined = bool(await ui.locator('[data-action=fillPdf]').count())
                    expect_offer = mode in FREE or mode == 'late'
                    if mode == 'late':
                        await app.evaluate("()=>{previous.textContent='already-uploaded.pdf'}")
                    await click('fillPdf' if combined else 'fill')
                    await expect(app.locator('#given')).to_have_value(OLD['firstName'])
                    sent = await app.evaluate('()=>probe.files')
                    final = await app.evaluate("()=>cv.files[0]?.name||''")
                    expected = [FILE.name] if mode in FREE else []
                    await audit(mode, combined == expect_offer and sent == expected and
                                final == (FILE.name if expected else 'old.pdf' if mode == 'existingNative' else ''))

                for field, replacement in (('firstName','Sam'), ('email','new@example.invalid'),
                                           ('lastName','Last'), ('fullName','Other User')):
                    await reset()
                    await ui.locator('#profileTab').click()
                    await ui.locator(f'[data-prop="{field}"]').first.fill(replacement)
                    await click('save')
                    await expect(ui.locator('[data-action=fill]')).to_be_visible()
                    stored = await sw.evaluate('async()=>chrome.storage.local.get(["profile","resume","resumeName","resumeRevision"])')
                    await audit('save-'+field, stored['profile'].get(field) == replacement and
                            not any(stored.get(k) for k in ('resume','resumeName','resumeRevision')) and
                            not await ui.locator('[data-action=fillPdf]').count() and
                            FILE.name not in await ui.locator('body').inner_text())

                await reset()
                await ui.locator('#profileTab').click()
                await ui.locator('[data-prop="phone"]').first.fill('555-0110')
                await click('save')
                await expect(ui.locator('[data-action=fill]')).to_be_visible()
                await audit('phone-edit-keeps-file', bool(await ui.locator('[data-action=fillPdf]').count()))

                for mode in ('changed', 'reset', 'changedOtherFact'):
                    await reset()
                    # Hold an actual rendered button. Storage updates can race its click.
                    await ui.evaluate("""async p=>{
                      const button=document.querySelector('[data-action=fillPdf]');
                      if(p)await chrome.storage.local.set({profile:p});
                      else await chrome.storage.local.clear();
                      button.click();
                    }""", {'changed':NEW,'reset':None,'changedOtherFact':OLD|dict(city='Boston')}[mode])
                    await app.wait_for_timeout(900)
                    await idle()
                    got = await app.evaluate('()=>probe')
                    await audit('stale-'+mode, not (got['values'] or got['files']))

                await reset()
                await ui.locator('#profileTab').click()
                await ui.locator('[data-prop="firstName"]').first.fill('New')
                await sw.evaluate('p=>chrome.storage.local.set({profile:p})', NEW)
                await ui.locator('[data-action=save]').click()
                await app.wait_for_timeout(550)
                saved = await sw.evaluate('async()=>(await chrome.storage.local.get("profile")).profile')
                await audit('stale-save', saved == NEW)

                # The usual onboarding order is PDF first, then typing a name.
                # We should never require a second selection just to add a blank fact.
                state = 'async()=>chrome.storage.local.get(["profile","resume","resumeName","resumeRevision"])'
                async def choose_pdf(initial):
                    await ui.goto('about:blank')
                    await sw.evaluate('async s=>{await chrome.storage.local.clear();await chrome.storage.local.set(s)}',
                                      dict(profile=initial))
                    await app.bring_to_front()
                    await ui.goto(endpoint)
                    await idle()
                    await ui.locator('#profileTab').click()
                    await ui.locator('#pdf').set_input_files(FILE)
                    await expect(ui.locator('#resumeName')).to_contain_text(FILE.name, timeout=20000)

                await choose_pdf({})
                start = await sw.evaluate(state)
                await audit('selection-local-only', start == dict(profile={}))
                await ui.locator('[data-prop="firstName"]').first.fill('Morgan')
                await ui.locator('[data-prop="lastName"]').first.fill('Testwell')
                shown = await ui.locator('#resumeName').inner_text()
                await click('save')
                await expect(ui.locator('[data-action=fill]')).to_be_visible()
                stored = await sw.evaluate(state)
                owner = stored.get('profile',{})
                await audit('selection-add-blank', owner.get('firstName') == 'Morgan'
                            and owner.get('lastName') == 'Testwell' and owner.get('email')
                            and stored.get('resumeRevision') and stored.get('resumeName') == FILE.name
                            and stored.get('resume') == RESET['resume'])
                await audit('selection-shows-owner', 'Morgan Testwell' in shown and
                            bool(owner.get('email')) and owner['email'] in shown)
                for key, value in (('firstName','New'), ('email','new@example.invalid')):
                    await choose_pdf(OLD)
                    await ui.locator(f'[data-prop="{key}"]').first.fill(value)
                    await click('save')
                    await expect(ui.locator('#notification')).to_contain_text('Identity changed')
                    await audit('selection-switch-'+key, await sw.evaluate(state) == dict(profile=OLD))
                await ui.locator('#removeResume').click()
                await click('save')
                await expect(ui.locator('[data-action=fill]')).to_be_visible()
                stored = await sw.evaluate(state)
                await audit('selection-discard', not any(stored.get(k) for k in ('resume','resumeName','resumeRevision')) and
                            stored['profile']['email']=='new@example.invalid')
                await choose_pdf(OLD)
                await sw.evaluate('s=>chrome.storage.local.set(s)', RESET)
                await click('save')
                await expect(ui.locator('#notification')).to_contain_text('Another panel')
                same = await sw.evaluate(state)
                await audit('selection-stale-file', same.get('resumeRevision') == RESET['resumeRevision']
                            and same.get('profile') == OLD)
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
