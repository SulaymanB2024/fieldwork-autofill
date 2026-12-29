"""Idle Greenhouse control. No extension, input, employer actions or score changes."""
import argparse
import asyncio
from contextlib import suppress
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASELINE = ROOT / 'results/scale/v0.2.4'
IDS = re.compile(r'SG[0-9]{3}')
BOARD = re.compile(r'https://(?:boards|job-boards|job-boards\.eu)\.greenhouse\.io/'
                   r'[A-Za-z0-9_-]+/jobs/[0-9]+')
STATIC = re.compile(r'https://(?:boards|job-boards)(?:\.eu)?(?:\.cdn)?\.greenhouse\.io/'
                    r'(?:assets|static|build)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:m?js|css)')
POLICY = "form-action 'none'; connect-src 'none'; frame-src 'none'; worker-src 'none'; object-src 'none'"
OBSERVE_MS = 10_000


def marker(raw):
    """Project only the baseline status and the two guard counters."""
    status = raw.get('status')
    audit = raw.get('audit') or {}
    attempts = audit.get('attempts')
    if status == 'guard_failure' or (status == 'invalid_run' and type(attempts) is int and attempts > 0):
        return status
    if status == 'ran' and attempts == 0 and audit.get('initialSubmitEvents') == 0:
        return 'control'
    return None


def select(markers, controls):
    if not 0 <= controls <= 6 or any(not IDS.fullmatch(k) for k in markers):
        raise ValueError('Invalid control request or page ID')
    cases = sorted(k for k, v in markers.items() if v in ('guard_failure', 'invalid_run'))
    if not cases:
        return {}
    def distance(k):
        return min(abs(int(k[2:]) - int(x[2:])) for x in cases), k
    neighbors = sorted((k for k, v in markers.items() if v == 'control'), key=distance)
    return {k: markers[k] for k in sorted(cases + neighbors[:controls])}


def plan(controls):
    marks = {}
    for path in sorted(BASELINE.glob('SG[0-9][0-9][0-9].json')):
        marks[path.stem] = marker(json.loads(path.read_bytes()))
    return select(marks, controls)


def script(guard):
    template = (HERE / 'observe.js').read_text()
    if template.count('/* SHARED_GUARD */') != 1 or not guard.strip():
        raise ValueError('Missing shared guard')
    return template.replace('/* SHARED_GUARD */', guard)


def public_get(req, target, document_opened):
    """Exactly one direct top document, then only static scripts and styles."""
    if req.method != 'GET' or req.post_data is not None or req.redirected_from is not None:
        return False
    if req.resource_type == 'document':
        return not document_opened and req.url == target and bool(BOARD.fullmatch(target))
    if not document_opened or req.resource_type not in ('script', 'stylesheet'):
        return False
    return bool(STATIC.fullmatch(req.url) and
                (req.url.endswith('.css') == (req.resource_type == 'stylesheet')))


class Gate:
    def __init__(self, target):
        if not BOARD.fullmatch(target):
            raise ValueError('Not a direct board URL')
        self.target = target
        self.opened = self.sealed = self.limited = self.redirect = False

    async def route(self, route):
        try:
            await self._release(route)
        except Exception:
            # Fetch errors may include a site URL. Fail closed without logging it.
            with suppress(Exception):
                await route.abort()

    async def _release(self, route):
        req = route.request
        if self.sealed or not public_get(req, self.target, self.opened):
            return await route.abort()
        doc = req.resource_type == 'document'
        if doc:
            self.opened = True
        # Route.continue_ can follow redirects without another routing callback.
        # Inspect every response before release. Install the form ban on HTTP
        # headers, before any HTML, in addition to the shared document guard.
        response = await route.fetch(max_redirects=0, max_retries=0, timeout=12_000)
        try:
            if response.status == 429:
                self.limited = self.sealed = True
            if 300 <= response.status < 400 or response.url != req.url:
                self.redirect |= doc
                return await route.abort()
            if self.sealed:
                return await route.abort()
            headers = dict(response.headers)
            if doc:
                previous = headers.get('content-security-policy')
                headers['content-security-policy'] = (previous + ', ' if previous else '') + POLICY
            return await route.fulfill(response=response, headers=headers)
        finally:
            await response.dispose()


def sanitize(start, end):
    """Whitelist metadata only, and reject an incomplete or reset guard."""
    n = start['count']
    stop = end['count']
    if not (type(n) is type(stop) is int and 0 <= n <= stop == len(end['events']) and
            len(start['events']) == n and start['events'] == end['events'][:n] and
            start['ms'] == start['loaded'] == end['loaded'] and
            type(start['ms']) is type(end['ms']) is int and 0 <= start['ms'] and
            end['ms'] - start['ms'] >= OBSERVE_MS - 2):
        raise ValueError('Missing guard or idle interval')
    events = []
    for i, event in enumerate(end['events']):
        if not (event['kind'] in ('click', 'submit', 'requestSubmit') and
                event['source'] in ('guardOnly', 'dom') and
                event['visibility'] in ('visible', 'hidden', 'unknown') and
                event['form'] in ('application', 'other', 'unknown') and
                type(event['ms']) is int and 0 <= event['ms'] <= end['ms']):
            raise ValueError('Invalid event metadata')
        item = {k: event[k] for k in ('kind', 'ms', 'source', 'visibility', 'form')}
        events.append(dict(item, phase='load' if i < n else 'idle'))
    return dict(loadMs=start['ms'], idleMs=end['ms'] - start['ms'],
                loadEvents=n, idleEvents=stop - n, events=events)


async def visit(browser, target, load, guard, gate_type=Gate):
    gate = gate_type(target)
    ctx = await browser.new_context(service_workers='block', accept_downloads=False,
                                    viewport={'width': 1440, 'height': 1040})
    scratch = {}
    result = {'status': 'unobserved'}
    try:
        await ctx.add_init_script(script(guard))
        await ctx.route_web_socket('**/*', lambda socket: socket.close())
        await ctx.route('**/*', gate.route)
        page = await ctx.new_page()
        try:
            status = await load(page, {'url': target}, scratch)
        finally:
            gate.sealed = True
            scratch.clear()
            await ctx.set_offline(True)
        if gate.limited:
            result = {'status': 'rate_limited'}
        elif page.url != target or len(ctx.pages) != 1:
            result = {'status': 'changed_page'}
        elif status in ('application', 'expired', 'sign_in', 'unconfirmed', 'http_error'):
            start = await page.evaluate('() => window.idleObservation(false)')
            await page.wait_for_timeout(OBSERVE_MS)
            end = await page.evaluate('() => window.idleObservation(true)')
            if page.url == target and len(ctx.pages) == 1:
                result = dict(status=status, **sanitize(start, end))
            else:
                result = {'status': 'changed_page'}
    except Exception:
        # No Playwright error text, URL, page text, or personal details in output.
        result = {'status': 'unobserved'}
    finally:
        gate.sealed = True
        await ctx.close()
    if gate.limited:
        return {'status': 'rate_limited'}
    if gate.redirect:
        return {'status': 'redirect_blocked'}
    return result


async def serial(browser, chosen, targets, load, guard, gate_type=Gate):
    for pid, group in chosen.items():
        report = await visit(browser, targets[pid], load, guard, gate_type)
        yield dict(page_id=pid, baseline=group, **report)
        if report['status'] == 'rate_limited':
            break


async def observe(chosen, gate_type=Gate):
    from playwright.async_api import async_playwright
    sys.path.insert(0, str(ROOT))
    from bench.scale.preflight import GUARD, PANEL, load

    targets = {t['page_id']: t['url'] for t in PANEL
               if t['page_id'] in chosen and t['site'] == 'Greenhouse'}
    if targets.keys() != chosen.keys() or not all(BOARD.fullmatch(url) for url in targets.values()):
        raise ValueError('Invalid planned target')
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel='chromium', headless=True, args=[
            '--disable-extensions', '--disable-background-networking', '--disable-sync', '--disable-quic'])
        try:
            async for row in serial(browser, chosen, targets, load, GUARD, gate_type):
                print(json.dumps(row, separators=(',', ':')), flush=True)
        finally:
            await browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan', action='store_true', help='Print synthetic IDs and guard groups offline')
    mode.add_argument('--observe', action='store_true', help='Visit selected empty public pages serially')
    parser.add_argument('--controls', type=int, choices=range(7), default=6)
    args = parser.parse_args()
    chosen = plan(args.controls)
    if args.plan:
        print(json.dumps(chosen, sort_keys=True))
    elif chosen:
        asyncio.run(observe(chosen))
