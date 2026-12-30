"""Open the Fieldwork test browser: a visible Chromium window with its own permanent profile.

  python tools/lab/open.py              made-up applicant, sending switched off
  python tools/lab/open.py --real URL.. real profile, for signed-in sites such as Workday

The browser keeps running after this script ends. Logins stay in .runtime/lab/<mode>-browser.
"""
import argparse, asyncio, hashlib, json, shutil, subprocess, time, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
MAIN = Path(subprocess.check_output(['git', '-C', str(TREE), 'rev-parse', '--path-format=absolute', '--git-common-dir'], text=True).strip()).parent
LAB = MAIN / '.runtime/lab'
CHROME = next((MAIN / '.runtime/browsers').glob('chromium-*/chrome-mac-arm64/*.app/Contents/MacOS/*'))
FORM = 'https://job-boards.greenhouse.io/embed/job_app?for=brex&token=8935242002'


def test_copy(mode):
    """Same code as extension/, plus site access so no toolbar click is needed before the first scan."""
    out = LAB / f'{mode}-extension'
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(TREE / 'extension', out)
    m = json.loads((out / 'manifest.json').read_text())
    m['host_permissions'] = ['https://*/*']
    m['name'] = 'Fieldwork (test copy)'
    (out / 'manifest.json').write_text(json.dumps(m, indent=1))
    return out


def port_of(data):
    f = data / 'DevToolsActivePort'
    if not f.exists():
        return None
    port = f.read_text().split()[0]
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://127.0.0.1:{port}/json/version', timeout=2).read()
        return port
    except OSError:
        return None


def start(mode):
    data = LAB / f'{mode}-browser'
    data.mkdir(parents=True, exist_ok=True)
    port = port_of(data)
    if port:
        return port, False
    (data / 'DevToolsActivePort').unlink(missing_ok=True)
    exts = [str(test_copy(mode))]
    if mode == 'demo':
        shutil.copytree(HERE / 'guard', LAB / 'guard', dirs_exist_ok=True)
        exts.append(str(LAB / 'guard'))
    subprocess.Popen([str(CHROME), f'--user-data-dir={data}', '--remote-debugging-port=0', '--no-first-run',
                      '--no-default-browser-check', '--disable-features=DisableLoadExtensionCommandLineSwitch',
                      f'--disable-extensions-except={",".join(exts)}', f'--load-extension={",".join(exts)}',
                      '--window-size=1440,940', '--window-position=20,40', 'about:blank'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        time.sleep(0.5)
        port = port_of(data)
        if port:
            return port, True
    raise SystemExit('The test browser did not start.')


async def fieldwork_id(ctx, mode=None):
    for _ in range(40 if mode is None else 6):
        for w in ctx.service_workers:
            try:
                if (await w.evaluate('chrome.runtime.getManifest().name')).startswith('Fieldwork ('):
                    return w.url.split('/')[2]
            except Exception:
                pass
        await asyncio.sleep(0.5)
    # A sleeping worker isn't listed. Chrome derives an unpacked extension's id from its folder.
    out = LAB / 'demo-extension' if mode is None else LAB / f'{mode}-extension'
    ext = ''.join(chr(97 + int(c, 16)) for c in hashlib.sha256(str(out).encode()).hexdigest()[:32])
    page = await ctx.new_page()
    try:
        await page.goto(f'chrome-extension://{ext}/panel.html')
        return ext
    except Exception:
        raise SystemExit('Fieldwork did not load in the test browser.')
    finally:
        await page.close()


async def close_browser(b, ctx, port):
    """Chrome switches a reloaded test extension off, so new code needs a restart. Returns the tabs to reopen."""
    tabs = list(dict.fromkeys(p.url for p in ctx.pages if p.url.startswith('https://') and 'error=true' not in p.url))
    cdp = await b.new_browser_cdp_session()
    try:
        await cdp.send('Browser.close')
    except Exception:
        pass
    for _ in range(40):
        await asyncio.sleep(0.5)
        try:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://127.0.0.1:{port}/json/version', timeout=2).read()
        except OSError:
            await asyncio.sleep(1.5)
            return tabs
    raise SystemExit('The open test browser did not close. Quit it, then run this again.')


async def until(page, js, seconds=20):
    for _ in range(seconds * 5):
        if await page.evaluate(js):
            return
        await asyncio.sleep(0.2)
    raise SystemExit('Timed out waiting for ' + js)


async def load_person(ctx, ext, mode):
    """The demo browser always gets the complete made-up person, usual answers included. A real profile is loaded once."""
    demo = mode == 'demo'
    base = HERE / 'persona' if demo else MAIN / '.private/trial'
    profile = {k: v for k, v in json.loads((base / ('person.json' if demo else 'profile.json')).read_text()).items() if v != ''}
    ui = await ctx.new_page()
    await ui.goto(f'chrome-extension://{ext}/panel.html')
    if demo or not await ui.evaluate('chrome.storage.local.get("resumeName").then(x=>!!x.resumeName)'):
        await ui.evaluate('p=>chrome.storage.local.clear().then(()=>chrome.storage.local.set({profile:p}))' if demo else 'p=>chrome.storage.local.set({profile:p})', profile)
        await ui.reload()
        await ui.click('#profileTab')
        await ui.set_input_files('#pdf', str(next(base.glob('*.pdf'))))
        await until(ui, '!!pendingPdf')
        await ui.locator('[data-action="save"]').first.click()
        await until(ui, 'chrome.storage.local.get("resumeName").then(x=>!!x.resumeName)')
    await ui.close()


async def show_panel(ctx, ext, page):
    """Chrome only opens a side panel after a click, so send the request as one."""
    helper = await ctx.new_page()
    await helper.goto(f'chrome-extension://{ext}/panel.html')
    cdp = await ctx.new_cdp_session(helper)
    r = await cdp.send('Runtime.evaluate', {'userGesture': True, 'awaitPromise': True, 'returnByValue': True, 'expression':
        'chrome.windows.getCurrent().then(w=>w.id).then(id=>chrome.sidePanel.open({windowId:id})).then(()=>"open",e=>"failed: "+e.message)'})
    await helper.close()
    await page.bring_to_front()
    return r['result'].get('value')


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('urls', nargs='*')
    ap.add_argument('--real', action='store_true')
    ap.add_argument('--restart', action='store_true', help='restart an open --real browser to load new code; unsent form entries are lost')
    a = ap.parse_args()
    mode = 'real' if a.real else 'demo'
    port, fresh = start(mode)
    tabs = []
    async with async_playwright() as pw:
        if not fresh and (mode == 'demo' or a.restart):
            b = await pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
            tabs = await close_browser(b, b.contexts[0], port)
            port, fresh = start(mode)
        b = await pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
        ctx = b.contexts[0]
        ext = await fieldwork_id(ctx, mode)
        if not fresh:
            print('Already open with the code it started with. Add --restart to load new code.')
        await load_person(ctx, ext, mode)
        page = None
        for u in list(dict.fromkeys(tabs + (a.urls or [FORM]))):
            page = next((p for p in ctx.pages if p.url == u), None)
            if page:
                continue
            page = next((p for p in ctx.pages if p.url == 'about:blank'), None) or await ctx.new_page()
            await page.goto(u, wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(2500)
        print('Side panel:', await show_panel(ctx, ext, page))
    print(f'Test browser is open ({mode}). Form: {page.url}')

asyncio.run(main())
