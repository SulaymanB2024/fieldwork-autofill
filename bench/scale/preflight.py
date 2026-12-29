"""Read-only blank form inventories. No applicant, extension, typing, clicks or uploads."""
import asyncio
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'results/scale'
TEMP = Path(os.environ.get('FIELDWORK_TEMP', ROOT / '.runtime/scale-preflight'))
KEEP = {'jobs.ashbyhq.com', 'job-boards.greenhouse.io', 'boards.greenhouse.io',
        'job-boards.eu.greenhouse.io', 'jobs.lever.co', 'jobs.eu.lever.co'}
INV = (HERE / 'inventory.js').read_text()
GUARD = (HERE.parent / 'live/guard.js').read_text()
SOURCE = json.loads((HERE / 'sources.json').read_text())
DATA = (HERE / 'sample.json').read_bytes()
if hashlib.sha256(DATA).hexdigest() != SOURCE['sample_sha256']:
    raise ValueError('Unexpected sample digest')
PANEL = [r for r in json.loads(DATA) if r['site'] != 'Workday']
SUBMIT = r"""() => {
  const valid=/^(?:submit (?:(?:your|my|this) )?application|submit now|submit|envoyer (?:ma |votre |la )?candidature|soumettre (?:ma |votre |la )?candidature|postuler|env[ií]ar (?:mi |su |la )?(?:solicitud|candidatura|postulaci[oó]n)|candidatar-me|bewerbung (?:senden|absenden|einreichen)|invia (?:la )?(?:tua )?candidatura|sollicitatie versturen|wyślij aplikację|応募する|提交申请|지원서 제출)[.!]?$/iu;
  for (const e of document.querySelectorAll('button,[type=submit],[role=button]')){
    const text=(e.innerText||e.value||e.getAttribute('aria-label')||'').trim().replace(/\s+/g,' ');
    if(e.getClientRects().length && getComputedStyle(e).visibility==='visible' && valid.test(text))return text;
  }
  return '';
}"""
RULE = dict(sample_sha256=SOURCE['sample_sha256'], concurrency=2,
            access='Recognized HTTPS board, HTTP success, >=3 observed controls, '
                   'visible application submit action in the prespecified language list.',
            submit_sha256=hashlib.sha256(SUBMIT.encode()).hexdigest(),
            first=[36000, 18000, 1050], retry=[60000, 45000, 2200],
            retry_rule='One second observation only for zero-control unconfirmed/error visits. '
                       'Never retry HTTP failures, login, redirects, rate limits, or closures. '
                       'Only successful second observations replace the first for scoring.')


def trusted(url):
    a = urlsplit(url)
    return a.scheme == 'https' and a.netloc in KEEP


def save(path, x):
    data = (json.dumps(x, ensure_ascii=False, indent=1) + '\n').encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Conflicting prior evidence: ' + str(path))
        return
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)


def eligible(r):
    return r['status'] in ('unconfirmed', 'error') and not r.get('fields') and r.get('http', 200) < 400


async def load(pg, t, row, *, retry=False):
    nav, visible, settle = RULE['retry' if retry else 'first']
    start = time.perf_counter()

    def elapsed():
        return round((time.perf_counter() - start) * 1000)

    if not trusted(t['url']):
        raise ValueError('Unrecognized ATS')
    resp = await pg.goto(t['url'], wait_until='domcontentloaded', timeout=nav)
    row.update(http=resp.status if resp else 0, domMs=elapsed())
    if not resp or resp.status >= 400:
        return 'http_error'
    if not trusted(pg.url):
        return 'redirect'
    try:
        await pg.locator('input[type=email]:visible,input[type=text]:visible,input:not([type]):visible').first.wait_for(timeout=visible)
    except Exception:
        pass
    await pg.wait_for_timeout(settle)
    if not trusted(pg.url):
        return 'redirect'
    row.update(loadMs=elapsed(), resolved=pg.url.split('?')[0].split('#')[0])
    row['fields'] = await pg.evaluate(INV)
    row['submitLabel'] = await pg.evaluate(SUBMIT)
    row['submitVisible'] = bool(row['submitLabel'])
    if row['submitVisible'] and len(row['fields']) >= 3:
        return 'application'
    text = (await pg.locator('body').inner_text(timeout=4000))[:4500]
    if re.search(r'(job|posting|position|role|opportunity).{0,40}(not found|closed|no longer|expired|isn.t available|unavailable|has been filled)|no longer available|unable to find|no longer accepting|404', text, re.I):
        return 'expired'
    if re.search(r'(please (log|sign) in|create (an? )?account to)', text, re.I):
        return 'sign_in'
    return 'unconfirmed'


async def visit(browser, t, attempt):
    row = dict(t, attempt=attempt, startedUTC=datetime.now(timezone.utc).isoformat(),
               status='error', fields=[], browser=browser.version)
    ctx = await browser.new_context(service_workers='block', accept_downloads=False,
                                    viewport={'width': 1440, 'height': 1040})
    try:
        await ctx.add_init_script(GUARD)
        await ctx.route_web_socket('**/*', lambda ws: ws.close())
        pg = await ctx.new_page()

        async def route(rt):
            req = rt.request
            if req.resource_type == 'document' and (req.method != 'GET' or not trusted(req.url)):
                return await rt.abort()
            if req.resource_type in ('image', 'media', 'font'):
                return await rt.abort()
            return await rt.continue_()

        await ctx.route('**/*', route)
        row['status'] = await load(pg, t, row, retry=attempt == 2)
        row['submitAttempts'] = await pg.evaluate('()=>window.testBlockedSubmissions')
        if row['submitAttempts'] != 0 or len(ctx.pages) != 1:
            row['status'] = 'guard_failure'
    except Exception as exc:
        row.update(status='error', error=type(exc).__name__)
    finally:
        await ctx.close()
    return row


def observed(path):
    return {r['page_id']: r for r in map(json.loads, path.read_text().splitlines())} if path.exists() else {}


def resolved(first, extra):
    return [extra.get(k) if extra.get(k, {}).get('status') == 'application' else first[k]
            for t in PANEL if (k := t['page_id']) in first and (k in extra or not eligible(first[k]))]


async def main():
    TEMP.mkdir(exist_ok=True, parents=True)
    if (OUT / 'preflight.json').exists():
        raise SystemExit('Preserve the original preflight.')
    save(HERE / 'preflight-rule.json', RULE)
    first_path, extra_path = TEMP / 'initial.jsonl', TEMP / 'retry.jsonl'
    first, extra = observed(first_path), observed(extra_path)
    blocked = {r['site'] for r in [*first.values(), *extra.values()] if r.get('http') == 429}
    sem = asyncio.Semaphore(RULE['concurrency'])
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel='chromium', headless=True,
                                          args=['--disable-background-networking', '--disable-quic'])

        async def one(t):
            k = t['page_id']
            async with sem:
                for i, (rows, path) in enumerate(((first, first_path), (extra, extra_path)), 1):
                    if k in rows or (i == 2 and not eligible(first[k])):
                        continue
                    if t['site'] in blocked:
                        row = dict(t, attempt=i, status='rate_limit_deferred', fields=[])
                    else:
                        row = await visit(browser, t, i)
                        if row.get('http') == 429:
                            blocked.add(t['site'])
                    rows[k] = row
                    with path.open('a') as out:
                        print(json.dumps(row, ensure_ascii=False), file=out)
                    print(k, i, row['status'], row.get('loadMs'), len(row['fields']), flush=True)
                    if row['status'] == 'guard_failure':
                        raise RuntimeError('Unexpected activity observed')

        await asyncio.gather(*(one(t) for t in PANEL))
        await browser.close()
    complete = resolved(first, extra)
    assert len(complete) == len(first) == len(PANEL)
    assert set(extra) == {k for k, r in first.items() if eligible(r)}
    save(OUT / 'preflight-rechecks.json', [extra[t['page_id']] for t in PANEL if t['page_id'] in extra])
    save(OUT / 'preflight-resolved.json', complete)
    save(OUT / 'preflight.json', [first[t['page_id']] for t in PANEL])


if __name__ == '__main__':
    asyncio.run(main())
