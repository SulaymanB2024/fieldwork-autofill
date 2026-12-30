"""The popup on a local copy of a named job site: appears by itself, fills with one press, attaches both files, never sends.

  python tests/popup.py [--shots DIR]
"""
import argparse, asyncio, json, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parents[1]
lab = {'__file__': str(ROOT / 'tools/lab/open.py'), '__name__': 'lab_open'}
exec(compile((ROOT / 'tools/lab/open.py').read_text().rsplit('asyncio.run(main())', 1)[0], 'open.py', 'exec'), lab)
URL = 'https://jobs.lever.co/sample/apply'
PAGE = '''<!doctype html><title>Sample Co - Data Analyst Intern</title><body style="font:16px system-ui;max-width:640px;margin:40px auto">
<script type="application/ld+json">{"@type":"JobPosting","title":"Data Analyst Intern","hiringOrganization":{"name":"Sample Co"},"description":"<p>Build dashboards in SQL and Tableau.</p>"}</script>
<h1>Data Analyst Intern</h1><form onsubmit="window.sent=1;return false">
<p><label>First name <input name=first required></label><p><label>Last name <input name=last required></label><p><label>Email <input type=email name=email required></label>
<p><label>Resume <input type=file name=resume required></label><p><label>Cover Letter <input type=file name=cover></label>
<p><label>How did you hear about us? <select required name=source><option value="">Select<option>LinkedIn<option>Other</select></label>
<p><label>If other, please specify <input name=other></label>
<p><label>What is your favourite database and why? <textarea required name=why></textarea></label>
<div style="height:900px"></div><button type=submit style="position:relative;left:560px;width:200px">Submit application</button></form>'''
SEE = '''async id=>(await chrome.scripting.executeScript({target:{tabId:id},func:()=>{const p=globalThis.fieldworkPopup;if(!p?.host.isConnected)return null;
  const b=[...p.root.querySelectorAll('button')].map(e=>{const r=e.getBoundingClientRect();return [e.innerText||e.getAttribute('aria-label'),r.x+r.width/2,r.y+r.height/2]});
  const r=p.root.firstElementChild.getBoundingClientRect();return {view:p.state.view,small:p.state.small,text:p.root.firstElementChild.innerText,b,box:[r.x,r.y,r.right,r.bottom],letter:p.state.letter,wide:p.root.firstElementChild.scrollWidth>p.root.firstElementChild.clientWidth}}}))[0].result'''


async def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--shots'); a = ap.parse_args()
    ext = ROOT / 'extension'
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = await pw.chromium.launch_persistent_context(tmp, executable_path=str(lab['CHROME']), headless=True, ignore_default_args=['--disable-extensions'],
                viewport={'width': 1440, 'height': 900}, args=[f'--disable-extensions-except={ext}', f'--load-extension={ext}'])
            await ctx.route('https://**/*', lambda r: r.fulfill(status=200, content_type='text/html', body=PAGE))
            sw = ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
            tab = lambda page: sw.evaluate('u=>chrome.tabs.query({}).then(t=>t.find(x=>x.url===u).id)', page.url)

            async def wait(page, view, seconds=15):
                i = await tab(page)
                for _ in range(seconds * 10):
                    s = await sw.evaluate(SEE, i)
                    if s and s['view'] == view: return s
                    await asyncio.sleep(0.1)
                raise AssertionError(f'no {view}: {s}')

            async def press(page, s, name):
                x, y = next(b[1:] for b in s['b'] if b[0].startswith(name)); await page.mouse.click(x, y)

            async def shot(page, name):
                if a.shots: await page.wait_for_timeout(350); await page.screenshot(path=f'{a.shots}/{name}.png')
            page = await ctx.new_page(); await page.goto(URL)
            s = await wait(page, 'setup'); assert 'Add my details' in s['text']; await shot(page, 'setup')
            await page.close()
            await lab['load_person'](ctx, sw.url.split('/')[2], 'demo')
            for width in (1440, 390):
                page = await ctx.new_page(); await page.set_viewport_size({'width': width, 'height': 900 if width > 400 else 844}); await page.goto(URL)
                s = await wait(page, 'ready'); assert not s['wide'], s
                assert 'Data Analyst Intern at Sample Co' in s['text'] and 'Jordan_Testerly_Resume.pdf' in s['text'] and 'written for this job' in s['text'], s['text']
                assert await page.evaluate('[...document.forms[0].elements].every(e=>!e.value)'), 'filled before the press'
                # A script on the page cannot reach the card.
                assert await page.evaluate('[...document.documentElement.children].at(-1).shadowRoot===null&&typeof fieldworkPopup==="undefined"')
                await shot(page, f'ready-{width}')
                await press(page, s, 'Read or edit'); s = await wait(page, 'letter'); assert 'SQL and Tableau' in s['letter']; await shot(page, f'letter-{width}')
                await press(page, s, 'Use this letter'); s = await wait(page, 'ready')
                await press(page, s, 'Fill everything')
                await asyncio.sleep(0.25); await shot(page, f'filling-{width}')
                s = await wait(page, 'done', 30); await shot(page, f'done-{width}')
                got = await page.evaluate('Object.fromEntries([...document.forms[0].elements].filter(e=>e.name).map(e=>[e.name,e.files?e.files[0]?.name:e.value]))')
                assert got == {'first': 'Jordan', 'last': 'Testerly', 'email': 'jordan.testerly@example.com', 'resume': 'Jordan_Testerly_Resume.pdf', 'cover': 'Jordan_Testerly_Cover_Letter.pdf', 'source': 'Other', 'other': 'Internships.com', 'why': ''}, got
                assert 'Résumé and Cover letter attached' in s['text'] and '1 question needs you' in s['text'] and 'favourite database' in s['text'], s['text']
                await page.mouse.move(200, 500); await page.mouse.wheel(0, 3000); await page.wait_for_timeout(500)
                s = await wait(page, 'done'); r = await page.evaluate('(()=>{const r=document.querySelector("[type=submit]").getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]})()')
                b = s['box']; assert not (b[0] < r[2] and b[2] > r[0] and b[1] < r[3] and b[3] > r[1]), ('covers submit', b, r)
                assert not await page.evaluate('window.sent')
                if s['small']: await press(page, s, next(x[0] for x in s['b'])); s = await wait(page, 'done')
                await press(page, s, 'Close Fieldwork'); await page.wait_for_timeout(600)
                assert await sw.evaluate(SEE, await tab(page)) is None, 'came back after closing'
                await page.close()
            # Sites that are not on the list never see the card.
            page = await ctx.new_page(); await page.goto('https://example.com/apply'); await page.wait_for_timeout(1500)
            assert await page.evaluate('document.documentElement.children.length') == 2
            await ctx.close()
    print('PASS popup appears by itself on a job site, fills with one press, attaches both files, never sends or covers submit')
asyncio.run(main())
