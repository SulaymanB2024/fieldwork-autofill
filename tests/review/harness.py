"""Load the real extension in headless Chromium against offline fixture pages.

Nothing leaves the machine: the browser is offline and every request is either
answered from a local string or aborted. All identities are invented.
"""
import json
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
EXT = Path(os.environ.get('FIELDWORK_EXTENSION', ROOT / 'extension'))
HOSTS = ['http://localhost/*', 'http://127.0.0.1/*', 'https://boards.greenhouse.io/*',
         'https://workforcenow.adp.com/*', 'https://acme.wd5.myworkdayjobs.com/*']

PROFILE = {
    'firstName': 'Morgan', 'lastName': 'Avery', 'email': 'morgan@example.org',
    'phone': '+1 617 555 0142', 'phoneCode': '+1', 'city': 'Boston', 'state': 'MA',
    'country': 'United States', 'location': 'Boston, MA',
    'experience': [
        {'company': 'Current Labs', 'jobTitle': 'Research Assistant', 'location': 'Boston, MA',
         'startDate': '2025-09', 'current': True},
        {'company': 'Older Cafe', 'jobTitle': 'Barista', 'location': 'Denver, CO',
         'startDate': '2023-05', 'endDate': '2024-08'},
        {'company': 'Oldest Camp', 'jobTitle': 'Counselor', 'location': 'Provo, UT',
         'startDate': '2021-06', 'endDate': '2021-08'}],
}
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'


class Lab:
    def __init__(self, ctx, sw):
        self.ctx, self.sw, self.pages = ctx, sw, {}

    async def page(self, html, url='http://localhost/form'):
        """Open a fixture. `html` is served for exactly this URL."""
        self.pages[url] = html
        page = await self.ctx.new_page()
        page.set_default_timeout(15000)

        async def serve(route):
            body = self.pages.get(route.request.url)
            if body is None or route.request.method != 'GET':
                return await route.abort()
            await route.fulfill(content_type='text/html', body='<!doctype html>' + body)
        await page.route('**/*', serve)
        await page.goto(url)
        await page.bring_to_front()
        return page

    async def tab(self, page):
        return await self.sw.evaluate(
            "async url=>(await chrome.tabs.query({})).filter(t=>t.url===url).at(-1).id", page.url)

    async def run(self, page, profile, **opts):
        tab = await self.tab(page)
        return await self.sw.evaluate('([t,p,o])=>fieldworkRun(t,p,o)', [tab, profile, opts])

    async def fill(self, page, profile=PROFILE, **opts):
        """Scan, then fill the reviewed preview, exactly as the panel does."""
        scan = await self.run(page, profile, mode='scan', targetURL=page.url, **opts)
        preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
        return scan, await self.run(page, profile, mode='fill', targetURL=page.url,
                                    preview=preview, **opts)

    async def panel(self):
        ui = await self.ctx.new_page()
        ui.set_default_timeout(15000)
        await ui.goto(self.sw.url.rsplit('/', 1)[0] + '/panel.html')
        return ui

    async def store(self, **values):
        await self.sw.evaluate('v=>chrome.storage.local.set(v)', values)

    async def stored(self, key):
        return await self.sw.evaluate('async k=>(await chrome.storage.local.get(k))[k]', key)

    async def reset(self):
        await self.sw.evaluate('chrome.storage.local.clear()')
        pages = self.ctx.pages
        keep = await self.ctx.new_page()
        for page in pages:
            await page.close()
        self.pages.clear()
        return keep


@asynccontextmanager
async def lab():
    tmp = Path(tempfile.mkdtemp(prefix='fieldwork-review-'))
    try:
        ext = tmp / 'extension'
        shutil.copytree(EXT, ext)
        manifest = json.loads((ext / 'manifest.json').read_text())
        # Tests cannot click the toolbar icon, so grant only the fixture hosts.
        manifest['host_permissions'] = HOSTS
        (ext / 'manifest.json').write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                str(tmp / 'browser'), channel='chromium', headless=True,
                ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}', f'--load-extension={ext}'])
            await ctx.set_offline(True)
            sw = ctx.service_workers[0] if ctx.service_workers else \
                await ctx.wait_for_event('serviceworker', timeout=30000)
            try:
                yield Lab(ctx, sw)
            finally:
                await ctx.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def by_label(result, label):
    return next(f for f in result['fields'] if f['label'] == label)
