"""Frozen, one-at-a-time Workday reach and offline guest first-screen comparison."""

import argparse
import asyncio
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'results/confirm/workday'
OLD = '0.2.4'
N = 100
WAIT = dict(document=50, surface=85, worker=45, settleMs=600, offlineMs=350, earlyMs=450, lateMs=1300)
ACCESS = {'guest_form', 'possible_guest_form', 'posting_unavailable', 'login_required',
          'human_decision', 'method_choice', 'unconfirmed', 'blocked', 'http_error',
          'rate_limited', 'changed_page', 'guard_failure', 'timeout', 'error', 'interrupted'}
FILL = ACCESS - {'guest_form'} | {'ran', 'invalid_run', 'rate_limit_deferred', 'safety_deferred'}
FLAGS = ['--disable-background-networking', '--disable-sync', '--disable-quic',
         '--disable-breakpad', '--dns-prefetch-disable', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp']
HOST = re.compile(r'[a-z0-9-]+\.wd[0-9]+\.myworkdayjobs\.com')
STOP = {'rate_limited', 'rate_limit_deferred', 'blocked', 'human_decision', 'login_required',
        'guard_failure', 'changed_page', 'interrupted', 'safety_deferred'}
MOMENTS = ('before', 'early', 'after')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as fp:
        json.dump(obj, fp, sort_keys=True, ensure_ascii=False, allow_nan=False)
        fp.write('\n')
        fp.flush()
        os.fsync(fp.fileno())


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def modules(root=None):
    """Use the original code. Do not execute workday_check's historical sample at import."""
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    root = root or ROOT
    wd = root / 'bench/workday'
    discover = load('discover', wd / 'discover.py')
    with patch.dict(sys.modules, discover=discover):
        guest = load('guest', wd / 'guest.py')
    with patch.dict(sys.modules, workday_check=SimpleNamespace(guest=guest, read=read, OUT=OUT)):
        alias = load('workday_fields', root / 'bench/scale/workday_fields.py')
    need(len(guest.EXPECT) == len(alias.ALIASES) == 8, 'Changed guest field inventory')
    return SimpleNamespace(discover=discover, guest=guest, alias=alias)


def target(url):
    p = urlsplit(url)
    need(p.scheme == 'https' and p.hostname == p.netloc and HOST.fullmatch(p.netloc)
         and '/job/' in p.path and not p.query and not p.fragment
         and url == 'https://' + p.netloc + p.path
         and not re.search(r'[\x00-\x1f\\]|(?:^|/)\.{1,2}(?:/|$)', unquote(p.path)),
         'Expected a public Workday job')
    return p.netloc


def panel(root=None):
    root = root or ROOT
    base = root / 'bench/confirm'
    table = base / 'access.json'
    meta = read(base / 'supplement.json')
    need(meta['samples'][table.name] == digest(table) and
         meta['counts']['selected']['access'] == {'Workday': N}, 'Draw changed')
    for name in ('extra.py', 'sample.json', 'sources.json'):
        path = base / name
        need(meta['inputs'][path.relative_to(root).as_posix()] == digest(path), 'Supplement input drift')
    rows = read(table)
    need(len(rows) == N, 'Incomplete Workday sample')
    for i, r in enumerate(rows, 1):
        need(r['page_id'] == f'SWC{i:03}' and r['site'] == 'Workday' and
             r['market'] == r['cohort'] == 'access' and r['wave'] == 1, 'Unexpected order or stratum')
        target(r['url'])
    for k in ('board', 'employer_id', 'listing_id', 'url'):
        need(len({r[k] for r in rows if r[k]}) == N, 'Repeated or missing ' + k)
    need(len({target(r['url']) for r in rows}) == N, 'Repeated tenant')
    return rows


def package(root, version, *, into=None, host=None):
    need(version == OLD or re.fullmatch(r'0\.3\.(0|[1-9][0-9]*)', version or ''), 'Invalid build')
    path = root / 'versions' / (version + '.zip')
    files = {}
    with ZipFile(path) as z:
        names = set()
        for entry in z.infolist():
            name = entry.filename
            parts = name.rstrip('/').split('/')
            need(parts[0] == 'extension' and all(s not in ('', '.', '..') for s in parts)
                 and not re.search(r'[\\:]', name) and name.casefold() not in names
                 and (entry.external_attr >> 28) != 10, 'Unexpected package entry')
            names.add(name.casefold())
            if not entry.is_dir():
                files['/'.join(parts[1:])] = z.read(entry)
    manifest = json.loads(files['manifest.json'])
    need(manifest['version'] == version and not manifest.get('host_permissions'), 'Build identity or grant changed')
    identity = dict(archive=digest(path), source={k:sha(v) for k,v in files.items()})
    if into is not None:
        need(HOST.fullmatch(host), 'Unexpected grant')
        manifest['host_permissions'] = ['https://' + host + '/*']
        files['manifest.json'] = json.dumps(manifest).encode()
        for name, data in files.items():
            dest = into / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as fp:
                fp.write(data)
    return identity


def enrollment(candidate, root=None):
    root = root or ROOT
    need(__debug__ and candidate != OLD, 'Expected a distinct build and normal Python')
    panel(root)
    builds = {v:package(root, v) for v in (OLD, candidate)}
    qa = root / 'results/release_qa' / candidate / 'lock.json'
    proof = read(qa)
    need(proof['sources'] == builds[candidate]['source'] and proof['reports'], 'Missing candidate QA')
    for name, d in proof['reports'].items():
        report = qa.parent / name
        need(report.resolve().is_relative_to(qa.parent.resolve()) and digest(report) == d, 'QA report changed')
    files = [root / 'bench' / name for name in (
        'confirm/workday.py', 'confirm/access.json', 'confirm/supplement.json',
        'workday/guest.py', 'workday/discover.py', 'scale/workday_fields.py',
        'live/guard.js', 'fresh/profile.json')]
    files.append(qa)
    return dict(baseline=OLD, candidate=candidate, builds=builds, count=N, wait=WAIT,
                inputs={p.relative_to(root).as_posix():digest(p) for p in files},
                scope='Public, signed-out manual entry. Only recognized first guest screens. '
                      'At most one unique guest entry. No retries, account, upload, save, advance or submission.',
                design='Complete and seal reach first. Alternate order by eligible draw index, baseline first. '
                       'One fresh browser context per visit. Stop the employer on any 429. '
                       'Count every eligible pair, including failures, at eight fields per build. '
                       'Literal labels primary. Show legacy alias expansion and a stricter unique '
                       'control, id, wrapper and label check. Count observed value changes separately '
                       'from missing reads and structural drift. Compare clocks on jointly observed pairs. '
                       'Network access before editing is GET only. Report blocked application-related POSTs by '
                       'observed access status. They do not establish causation or a successful save.')


def registered():
    plan = read(OUT / 'plan.json')
    need(plan['study'] == enrollment(plan['study']['candidate']), 'Registration changed')
    return plan


def versions(plan, index):
    pair = [OLD, plan['study']['candidate']]
    return list(reversed(pair)) if index % 2 else pair


def classify(d, surface):
    """A legal-name field by itself cannot authorize a fill."""
    status = d.status(surface)
    text = ' '.join(surface.get('headings', []) + [surface.get('summary', '')])
    if surface.get('challenge') or re.search(r'captcha|verify you are human|verify your identity|access denied', text, re.I):
        return 'human_decision'
    auth_heading = any(re.fullmatch(r'(?:sign in|log in|sign in or create (?:an )?account)', h, re.I)
                       for h in surface.get('headings', []))
    if surface.get('password') or auth_heading or status == 'login_required' or re.search(
            r'please sign in|sign in with|create (?:your |an )?account|already have an account', text, re.I):
        return 'login_required'
    if status != 'guest_form':
        return status
    step = ' '.join(surface.get('steps', []) + [text])
    name = any(re.match(r'^(?:first name|given name|last name|family name)\b', q['label'], re.I)
               for q in surface['controls'])
    if not name or not re.search(r'\bmy information\b', step, re.I) or re.search(
            r'current step (?!1\b)\d+\b', step, re.I):
        return 'possible_guest_form'
    return 'guest_form'


async def inspect(pg, d):
    # Never save the employer's UI text, optional choices, or navigation URLs.
    body = """() => ({...(%s)(),
      password: !!document.querySelector('input[type=password]'),
      challenge: !!document.querySelector('iframe[src*="captcha"],[data-sitekey]')})""" % d.INSPECT
    return classify(d, await pg.evaluate(body))


METHOD = re.compile(r'^(?:apply manually|(?:apply|continue) as (?:a )?guest)$', re.I)


async def surface(pg, d, net, row):
    end = time.monotonic() + WAIT['surface']
    while not net.limited:
        kind = await inspect(pg, d)
        if kind not in ('unconfirmed', 'possible_guest_form') or time.monotonic() >= end:
            await pg.wait_for_timeout(WAIT['settleMs'])
            kind = await inspect(pg, d)
            if kind != 'method_choice' or net.limited or row.get('guestEntry'):
                return kind
            # No auth screen, no implicit submit, no link, no general Continue.
            button = pg.get_by_role('button', name=METHOD)
            if await button.count() != 1 or not await button.is_visible() or net.limited:
                return kind
            choice = await button.evaluate('b=>window.guestChoose(b)')
            if not choice:
                return kind
            row['guestEntry'] = choice
            await pg.wait_for_timeout(550)
        await pg.wait_for_timeout(360)
    return 'rate_limited'


def allowed(req, entry):
    """No login flows or state-changing verbs. Never follow a second document."""
    p = urlsplit(req.url)
    if req.method != 'GET' or req.post_data is not None or p.scheme != 'https' or p.netloc != p.hostname:
        return False
    if req.resource_type == 'document':
        return req.url == entry
    if req.resource_type not in ('script', 'stylesheet', 'font', 'image', 'xhr', 'fetch', 'manifest'):
        return False
    if p.netloc == urlsplit(entry).netloc:
        return not re.search(r'/(?:login|signin|signup|authenticate|submit|save|upload|createaccount)(?:/|$)',
                             unquote(p.path), re.I)
    if p.netloc == 'www.myworkday.com':
        # The shared vendor bundle loads before the posting can render. Keep
        # this exception strictly on public, unparameterized static assets.
        tails={'script':('.js','.mjs'), 'stylesheet':('.css',), 'font':('.woff','.woff2'),
               'image':('.png','.svg','.webp','.jpg','.gif')}
        return (not p.query and not p.fragment and '..' not in p.path and
                bool(re.fullmatch(r'/wday/asset/(?:[\w-][\w.-]*/)*[\w-][\w.-]*',p.path,re.ASCII)) and
                p.path.endswith(tails.get(req.resource_type,())))
    if not re.fullmatch(r'(?:[a-z0-9-]+\.)+(?:myworkdaycdn|workdaycdn)\.com', p.netloc):
        return False
    if req.resource_type in ('fetch','xhr'):
        # Public translations are retrieved as JSON, including the labels
        # used to recognize a login screen. These URLs contain no field data.
        return not p.query and not p.fragment and bool(re.fullmatch(
            r'/wday/asset/candidate-experience-[a-z0-9-]+/compiled-lang/[a-z0-9_-]+/[a-z]{2}(?:-[A-Z]{2})?\.json',p.path))
    return req.resource_type in ('script', 'stylesheet', 'font', 'image')


class Traffic:
    def __init__(self, entry):
        self.entry = entry
        self.pending = set()
        self.sealed = self.limited = self.document = False
        self.audit = dict(newResponses=0, blockedOffline=0, allowedOffline=0, blockedOnline=0,
                          onlinePostBlocks=0, applicationPostBlocks=0,
                          socketsBlocked=0, changes=0, fileChoosers=0, rateLimited=False)

    def request(self, r):
        if r.url.startswith(('http:', 'https:')):
            self.pending.add(r)

    def finished(self, r):
        if self.sealed and r in self.pending:
            self.audit['allowedOffline'] += 1
        self.pending.discard(r)

    def response(self, r):
        if r.status == 429:
            self.audit['rateLimited'] = self.limited = True
        if self.sealed:
            self.audit['newResponses'] += 1

    async def route(self, route):
        if self.sealed:
            self.audit['blockedOffline'] += 1
            return await route.abort('internetdisconnected')
        req = route.request
        if self.limited or not allowed(req, self.entry) or (req.resource_type == 'document' and self.document):
            self.audit['blockedOnline'] += 1
            if req.method == 'POST':
                self.audit['onlinePostBlocks'] += 1
                # Keep counts only, never endpoints, request bodies or identities.
                p=urlsplit(req.url)
                if (p.netloc==urlsplit(self.entry).netloc and p.path.startswith('/wday/cxs/') and
                        re.search(r'/job[-_]?applications?(?:/|$)',p.path,re.I)):
                    self.audit['applicationPostBlocks'] += 1
            return await route.abort()
        if req.resource_type == 'document':
            self.document = True
        return await route.continue_()

    async def websocket(self, ws):
        self.audit['socketsBlocked'] += 1
        await ws.close()

    def changed(self, event):
        if self.sealed:
            self.audit['changes'] += 1

    def chooser(self, event):
        self.audit['fileChoosers'] += 1

    async def install(self, ctx, pg, d):
        ctx.on('request', self.request)
        ctx.on('requestfinished', self.finished)
        ctx.on('requestfailed', lambda r: self.pending.discard(r))
        ctx.on('response', self.response)
        ctx.on('page', self.changed)
        ctx.on('serviceworker', self.changed)
        pg.on('framenavigated', self.changed)
        pg.on('filechooser', self.chooser)
        await ctx.add_init_script(d.GUARD + '\n' + GUARD)
        await ctx.route_web_socket('**/*', self.websocket)
        await ctx.route('**/*', self.route)


# Install before page code. Only allow field widgets and their option controls.
GUARD = r"""(() => {
 let stopped=0, choice=null, chosen=false;
 Object.defineProperty(window,'guestChoose',{value:b=>{
   const name=(b.innerText||b.getAttribute('aria-label')||'').trim();
   if(chosen||window.guestFrozen||!navigator.onLine||!(b instanceof HTMLButtonElement)||b.disabled||
      b.matches('[type=submit]') || (b.form&&b.type==='submit') || b.closest('a,[role=link]') ||
      document.querySelector('input[type=password],iframe[src*="captcha"],[data-sitekey]') ||
      !/^(apply manually|(apply|continue) as (a )?guest)$/i.test(name)) return null;
   chosen=true;
   choice=b;
   try {HTMLElement.prototype.click.call(b)} finally {choice=null}
   return name;
 }});
 const deny=e=>{stopped++; e?.preventDefault(); e?.stopImmediatePropagation()};
 Object.defineProperty(window,'guestStopped',{get:()=>stopped});
 for(const type of ['click','pointerdown','mousedown','keydown','drop']) {
   window.addEventListener(type,e=>{
     const t=e.target;
     if(type==='drop')return deny(e);
     if(type==='keydown' && e.key!=='Enter' && e.key!==' ')return;
     const b=t.closest?.('a,button,[role=button],[role=link],input[type=submit],input[type=image],input[type=file]');
     if(!b || (b===choice && type==='click'))return;
     const s=[b.innerText,b.getAttribute('aria-label'),b.getAttribute('data-automation-id')].join(' ');
     if(b.matches('a,[role=link],input,button[type=submit]') || (b.type==='submit'&&b.form) ||
       /save|next|continue|submit|apply|create|sign.?in|log.?in|upload|attach|account|advance/i.test(s) ||
       !b.closest('[data-automation-id^=formField],[role=option],[role=listbox]'))deny(e);
   },true);
 }
 Object.defineProperty(window,'open',{value:()=>{deny();return null}});
 if(window.showOpenFilePicker) Object.defineProperty(window,'showOpenFilePicker',{value:()=>{deny();throw Error()}});
 Object.defineProperty(window,'guestSeal',{value:()=>{
   if(!window.navigation)return false;
   navigation.addEventListener('navigate',deny,{capture:true});
   const m=document.createElement('meta');
   m.httpEquiv='Content-Security-Policy';
   m.content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'; connect-src 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; img-src data: blob:";
   document.head.append(m);
   Object.defineProperty(window,'guestFrozen',{get:()=>m.isConnected});
   return true;
 }});
})();"""

CHECK = """d=>({offline: !navigator.onLine, sameDocument: document===d,
  sealed: window.guestFrozen===true, advances: window.guestStopped,
  submits: window.testBlockedSubmissions, noFiles: ![...document.querySelectorAll('input[type=file]')].some(f=>f.files.length),
  noPassword: !document.querySelector('input[type=password]')})"""

EXEC = """async({profile,url})=>{
 const tabs=(await chrome.tabs.query({})).filter(x=>x.url===url);
 if(tabs.length!==1)throw Error('Tab mismatch');
 const r=await globalThis.fieldworkRun(tabs[0].id,profile,{mode:'fill',targetURL:url});
 return !!r && !r.errors?.length && !r.cancelled && !r.blockedSubmission;
}"""

class Unsafe(Exception):
    pass


def clean(audit):
    return not any(audit[k] for k in ('newResponses', 'allowedOffline', 'changes', 'fileChoosers', 'rateLimited'))


async def fill(ctx, pg, worker, m, net, row, plan, stamp):
    loaded = pg.url
    doc = await pg.evaluate_handle('document')
    net.sealed = True
    await ctx.set_offline(True)
    if not await pg.evaluate('()=>window.guestSeal()'):
        raise Unsafe()
    stamp('offline')
    await pg.wait_for_timeout(WAIT['offlineMs'])

    async def check(name):
        state = await pg.evaluate(CHECK, doc)
        state.update(single=len(ctx.pages) == len(pg.frames) == 1, sameURL=pg.url == loaded,
                     extensionOnly=ctx.service_workers == [worker], pending=len(net.pending),
                     surface=await inspect(pg, m.discover))
        row.setdefault('checks', {})[name] = state
        if state != GOOD or not clean(net.audit):
            raise Unsafe()

    await check('before')
    row['before'] = await pg.evaluate(m.guest.READ)
    data = m.guest.PROFILE.read_bytes()
    need(sha(data) == plan['study']['inputs']['bench/fresh/profile.json'], 'Profile changed')
    profile = json.loads(data)
    await check('start')
    row['attempted'] = True
    stamp('workerStart')
    try:
        ok = await asyncio.wait_for(worker.evaluate(EXEC, dict(profile=profile, url=loaded)), WAIT['worker'])
        stamp('workerEnd')
        await pg.evaluate('()=>document.activeElement?.blur()')
        for name, delay in [('early', WAIT['earlyMs']), ('after', WAIT['lateMs'])]:
            await pg.wait_for_timeout(delay)
            await check(name)
            row[name] = await pg.evaluate(m.guest.READ)
            stamp(name)
        row['status'] = 'ran' if ok else 'invalid_run'
    finally:
        try:
            await check('final')
        except Exception as exc:
            raise Unsafe() from exc


GOOD = dict(offline=True, sameDocument=True, sealed=True, advances=0, submits=0, noFiles=True,
            noPassword=True, single=True, sameURL=True, extensionOnly=True, pending=0, surface='guest_form')


async def visit(pw, m, sample, version, plan, row, work, stamp):
    d = m.discover
    entry = d.manual(sample['url'])
    host = target(entry)
    opts = dict(channel='chromium', headless=True, accept_downloads=False, service_workers='block',
                locale='en-US', viewport={'width':1300, 'height':1050}, args=list(FLAGS))
    if version:
        ext = work / 'extension'
        need(package(ROOT, version, into=ext, host=host) == plan['study']['builds'][version], 'Package changed')
        opts.update(ignore_default_args=['--disable-extensions'])
        opts['args'] += [f'--disable-extensions-except={ext}', f'--load-extension={ext}']
    ctx = await pw.chromium.launch_persistent_context(str(work / 'profile'), **opts)
    net = Traffic(entry)
    row['audit'] = net.audit
    try:
        row['browser'] = ctx.browser.version
        pg = ctx.pages[0]
        pg.set_default_timeout(6000)
        await net.install(ctx, pg, d)
        if version:
            if not ctx.service_workers:
                await ctx.wait_for_event('serviceworker', timeout=20000)
            workers = ctx.service_workers
            if len(workers) != 1 or not workers[0].url.startswith('chrome-extension://'):
                raise Unsafe()
        stamp('loadStart')
        resp = await pg.goto(entry, wait_until='domcontentloaded', timeout=WAIT['document'] * 1000)
        code = row['http'] = resp.status if resp else None
        if code == 429:
            net.limited = net.audit['rateLimited'] = True
        if not code or not 200 <= code < 300:
            row['status'] = ('blocked' if code in (401, 403) else 'posting_unavailable'
                             if code in (404, 410) else 'http_error')
            return
        kind = await surface(pg, d, net, row)
        stamp('loadEnd')
        row['reach'] = kind
        row['initialGuard'] = await pg.evaluate(
            '()=>({submits:window.testBlockedSubmissions, advances:window.guestStopped})')
        if d.short_url(pg.url) != entry or len(ctx.pages) != 1:
            row['status'] = 'changed_page'
        elif row['initialGuard'] != {'submits':0, 'advances':0} or net.audit['fileChoosers']:
            raise Unsafe()
        elif not version or kind != 'guest_form' or net.limited:
            row['status'] = kind
        else:
            await fill(ctx, pg, workers[0], m, net, row, plan, stamp)
    finally:
        try:
            await ctx.set_offline(True)
        finally:
            await ctx.close()


def defer(previous):
    if previous is None:
        return None
    if previous['status'] == 'rate_limited':
        return 'rate_limit_deferred'
    if previous['status'] in STOP or (previous.get('attempted') and previous['status'] != 'ran'):
        return 'safety_deferred'
    return None


def identity(t, version, plan_sha, seal_sha):
    return dict(page_id=t['page_id'], employer_id=t['employer_id'], version=version,
                plan=plan_sha, seal=seal_sha)


def verify_row(row, expected, previous, deferred):
    need(expected.items() <= row.items(), 'Wrong attempt identity')
    start, end = row['startedUTC'], row['finishedUTC']
    need(previous <= start <= end, 'Chronology changed')
    elapsed = row['elapsedNs']
    wall = (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()
    need(type(elapsed) is int and 0 <= elapsed and abs(elapsed / 1e9 - wall) < 1, 'Elapsed time mismatch')
    status = row['status']
    is_fill = bool(row['version'])
    need(status in (FILL if is_fill else ACCESS), 'Unknown observation')
    need(status == deferred if deferred else not status.endswith('_deferred'), 'Improper deferral')
    attempted = row['attempted']
    audit = row.get('audit', {})
    if audit:
        counters=[audit.get(k) for k in ('applicationPostBlocks','onlinePostBlocks','blockedOnline')]
        need(all(type(k) is int and k>=0 for k in counters) and counters==sorted(counters),
             'Inconsistent network refusal counts')
    need(attempted is None if status == 'interrupted' else type(attempted) is bool,
         'Unknown start allowed only for interrupted visits')
    need(not attempted or (is_fill and not deferred), 'Improper worker start')
    need((status == 'rate_limited') == bool(audit.get('rateLimited') or row.get('http') == 429),
         'Unaccounted rate limit')
    timings = row['timingNs']
    keys = ['loadStart', 'loadEnd', 'offline', 'workerStart', 'workerEnd', 'early', 'after']
    need(set(timings) <= set(keys), 'Unexpected timing')
    times = [timings[k] for k in keys if k in timings]
    need(all(type(x) is int and 0 <= x <= elapsed for x in times) and times == sorted(times),
         'Timing outside trial')
    need(('workerStart' in timings) == bool(attempted), 'Worker timing missing')
    if deferred:
        need(not audit and not timings and not row.get('browser') and not row.get('reach'),
             'Deferred observation had traffic')
    if status == 'guest_form':
        need(clean(audit), 'Unsafe reach')
    if status in ('ran', 'guest_form') or attempted:
        need(row.get('reach') == 'guest_form' and 200 <= row.get('http', 0) < 300 and
             row.get('browser') and row.get('initialGuard') == {'submits':0, 'advances':0}
             and {'loadStart', 'loadEnd'} <= timings.keys(), 'Missing guest reach')
    need('guestEntry' not in row or METHOD.fullmatch(row['guestEntry']), 'Unexpected method choice')
    if not is_fill:
        need(not attempted and not any(k in row for k in MOMENTS) and not row.get('checks'), 'Data on blank pass')
    if attempted:
        need(row['checks']['before'] == row['checks']['start'] == GOOD and
             timings['workerStart'] - timings['offline'] >= WAIT['offlineMs'] * 1_000_000,
             'Missing pre-fill isolation')
        if status not in ('rate_limited', 'guard_failure'):
            need(row['checks']['final'] == GOOD and clean(audit), 'Unverified post-fill guard')
    if status in ('ran', 'invalid_run'):
        need(attempted and all(row['checks'][k] == GOOD for k in (*MOMENTS, 'start', 'final'))
             and all(isinstance(row[k], list) for k in MOMENTS), 'Incomplete first screen')
        need(timings['workerEnd'] - timings['workerStart'] <= (WAIT['worker'] + 1) * 10**9 and
             timings['early'] - timings['workerEnd'] >= WAIT['earlyMs'] * 1_000_000 and
             timings['after'] - timings['early'] >= WAIT['lateMs'] * 1_000_000, 'Readback timing changed')
    return end


async def observe(pw, m, sample, plan, version, path, meta, deferred):
    if path.exists():
        return read(path)
    # A crash never authorizes repeating an uncertain contact or fill.
    marker = path.with_suffix('.start')
    if marker.exists():
        initial = read(marker)
        need(initial['identity'] == meta, 'Interrupted observation changed')
        start = initial['startedUTC']
        elapsed = (datetime.fromisoformat(utc()) - datetime.fromisoformat(start)).total_seconds()
        row = meta | dict(startedUTC=start, finishedUTC=utc(), elapsedNs=round(elapsed*1e9),
                          attempted=False if deferred else None, status=deferred or 'interrupted', timingNs={})
    else:
        start = utc()
        clock = time.perf_counter_ns()
        write(marker, dict(identity=meta, startedUTC=start))
        row = meta | dict(startedUTC=start, attempted=False, status=deferred or 'error', timingNs={})
        def stamp(k):
            row['timingNs'][k] = time.perf_counter_ns() - clock
        if not deferred:
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    await asyncio.wait_for(visit(pw, m, sample, version, plan, row, Path(tmp), stamp), timeout=230)
            except Unsafe:
                row['status'] = 'guard_failure'
            except Exception as exc:
                row['status'] = 'timeout' if type(exc).__name__ == 'TimeoutError' else 'error'
            audit = row.get('audit', {})
            if audit.get('rateLimited'):
                row['status'] = 'rate_limited'
            elif audit.get('fileChoosers') or (row['attempted'] and
                    (not clean(audit) or row.get('checks', {}).get('final') != GOOD)):
                row['status'] = 'guard_failure'
        row.update(finishedUTC=utc(), elapsedNs=time.perf_counter_ns()-clock)
    write(path, row)
    print(row['page_id'], version or 'blank', row['status'], flush=True)
    return row


def observations(plan, rows, stage, seal=None):
    """Read every planned record in order. Reject both missing and extra evidence."""
    prior = seal['sealedUTC'] if seal else plan['registeredUTC']
    plan_sha = digest(OUT / 'plan.json')
    seal_sha = digest(OUT / 'seal.json') if seal else None
    result, files = [], {}
    for t in rows:
        pid = t['page_id']
        previous = None
        for version in seal['order'][pid] if seal else [None]:
            path = OUT / stage / (version or 'reach') / (pid + '.json')
            marker = path.with_suffix('.start')
            row = read(path)
            meta = identity(t, version, plan_sha, seal_sha)
            need(read(marker) == dict(identity=meta, startedUTC=row['startedUTC']), 'Start record changed')
            prior = verify_row(row, meta, prior, defer(previous))
            for p in (path, marker):
                files[p.relative_to(OUT).as_posix()] = digest(p)
            result.append(row)
            previous = row
    need(set(files) == {p.relative_to(OUT).as_posix() for p in (OUT / stage).rglob('*') if p.is_file()},
         'Extra or missing observations')
    return result, files


def sealed(plan, create=False):
    rows = panel()
    reach, files = observations(plan, rows, 'blank')
    guests = [t for t, a in zip(rows, reach, strict=True) if a['status'] == 'guest_form']
    path = OUT / 'seal.json'
    at = utc() if create and not path.exists() else read(path)['sealedUTC']
    need(at >= reach[-1]['finishedUTC'], 'Seal predates reach')
    seal = dict(sealedUTC=at, plan=digest(OUT / 'plan.json'), blanks=files,
                order={t['page_id']:versions(plan, i) for i, t in enumerate(guests)})
    if create and not path.exists():
        write(path, seal)
    need(read(path) == seal, 'Guest inventory changed')
    return reach, guests, seal


async def collect(stage):
    plan = registered()
    if stage == 'fill':
        _, rows, seal = sealed(plan)
    else:
        need(not (OUT / 'seal.json').exists(), 'Already sealed')
        rows, seal = panel(), None
    plan_sha = digest(OUT / 'plan.json')
    seal_sha = digest(OUT / 'seal.json') if seal else None
    prior = seal['sealedUTC'] if seal else plan['registeredUTC']
    m = modules()
    async with m.discover.async_playwright() as pw:
        for t in rows:
            pid = t['page_id']
            previous = None
            for version in seal['order'][pid] if seal else [None]:
                need(plan_sha == digest(OUT / 'plan.json') and
                     (not seal or seal_sha == digest(OUT / 'seal.json')), 'Plan or seal changed')
                path = OUT / stage / (version or 'reach') / (pid + '.json')
                meta = identity(t, version, plan_sha, seal_sha)
                deferred = defer(previous)
                row = await observe(pw, m, t, plan, version, path, meta, deferred)
                prior = verify_row(row, meta, prior, deferred)
                previous = row
    observations(registered(), rows, stage, seal)


def observed_controls(m, row):
    """Match controls across complete reads. Absence of data does not prove a change."""
    snapshots = [row.get(k) for k in MOMENTS]
    complete = all(isinstance(x, list) and x for x in snapshots)
    if not complete:
        return dict(complete=False, ambiguousOrChanged=None, unplannedValues=None), set()
    def identity(x):
        return (x['id'],x['wrapper'],x['label'],x.get('tag'),x.get('required'))
    ids = [Counter(map(identity, items)) for items in snapshots]
    union = set().union(*ids)
    stable = {k for k in union if all(counts[k] == 1 for counts in ids)}
    values = [{identity(x):x['value'] for x in fields} for fields in snapshots]
    eligible, strict = set(), set()
    for field_id, (wrapper, title, accepted) in m.alias.ALIASES.items():
        candidates = [k for k in stable if k[0] == field_id and k[1] == 'formField-' + wrapper
                      and k[2].strip(' *').lower() in accepted]
        if len(candidates) != 1:
            continue
        k = candidates[0]
        if any(sum(x['id'] == field_id or x['label'].strip(' *').lower() in accepted
                   for x in fields) != 1 for fields in snapshots):
            continue
        eligible.add(k)
        strict.add(title)
    changes = sum(len({v[k] for v in values}) > 1 for k in stable - eligible)
    return dict(complete=True, ambiguousOrChanged=len(union - stable), unplannedValues=changes), strict


def score_one(m, row):
    # The two original scorers operate on the same three reads. No label repair
    # is applied to the primary score. Sorting only stabilizes set iteration.
    raw = row | dict(score=m.guest.score(row))
    raw['score']['unplannedChanges'].sort()
    scored = m.alias.mapped(raw)
    observation, strict = observed_controls(m, row)
    scored['observedControls'] = observation
    for key in ('literal', 'mapped'):
        s = scored[key]
        # These historical label diagnostics also flag changed inventories.
        # Never present them as observed value edits.
        historical = s.pop('unplannedChanges')
        s['legacyLabelDifferences'] = historical if observation['complete'] else None
        need(s['expected'] == 8 and s['correct'] == sum(x == 'correct' for x in s['byField'].values())
             and (row['status'] == 'ran' or not s['correct']) and not s['wholeFormComplete'],
             'Scoring or denominator changed')
    outcomes = {k:('identity_unverified' if v == 'correct' and m.guest.EXPECT[k] not in strict else v)
                for k,v in scored['mapped']['byField'].items()}
    scored['strict'] = dict(expected=8, correct=sum(v=='correct' for v in outcomes.values()),
                            byField=outcomes, wholeFormComplete=False)
    timings = row['timingNs']
    if row['status'] == 'ran':
        for name, begin, end in [('loadMs','loadStart','loadEnd'), ('workerMs','workerStart','workerEnd'),
                                 ('observationMs','workerStart','after')]:
            scored[name] = round((timings[end] - timings[begin]) / 1e6)
    return scored


def summarize(m, rows):
    scores = [score_one(m, r) for r in rows]
    ran = [s for s in scores if s['status'] == 'ran']
    result = dict(eligible=len(rows), observed=len(ran), status=dict(Counter(s['status'] for s in scores)),
                  attemptsRecorded=sum(r['attempted'] is True for r in rows), rows=scores)
    for name in ('loadMs', 'workerMs', 'observationMs'):
        result[name] = dict(n=len(ran), median=statistics.median(s[name] for s in ran) if ran else None)
    observed = [s['observedControls'] for s in scores if s['observedControls']['complete']]
    result['controls'] = dict(complete=len(observed), missing=len(scores)-len(observed),
                              unplannedValues=sum(x['unplannedValues'] for x in observed),
                              ambiguousOrChanged=sum(x['ambiguousOrChanged'] for x in observed))
    for name in ('literal', 'mapped', 'strict'):
        data = [s[name] for s in scores]
        result[name] = dict(expected=8 * len(rows), correct=sum(x['correct'] for x in data),
                            allKnown=sum(s[name]['correct'] == 8 and s['observedControls']['complete']
                                         and not s['observedControls']['unplannedValues']
                                         and not s['observedControls']['ambiguousOrChanged'] for s in scores),
                            byField={key:dict(Counter(s['byField'][key] for s in data)) for key in m.guest.EXPECT})
    return result


def paired_clock(baseline, candidate):
    by = [{s['page_id']:s for s in build['rows'] if s['status']=='ran'} for build in (baseline,candidate)]
    matched = sorted(by[0].keys() & by[1].keys())
    changes = {key:[by[1][pid][key]-by[0][pid][key] for pid in matched]
               for key in ('loadMs','workerMs','observationMs')}
    return dict(matched=len(matched), excluded=baseline['eligible']-len(matched),
                medianCandidateMinusBaseline={k:statistics.median(v) if v else None for k,v in changes.items()})


def blocked_initialization(reach):
    def summarize(key):
        counts=Counter(r['status'] for r in reach if r.get('audit',{}).get(key,0)>0)
        return dict(openings=sum(counts.values()),byStatus=dict(counts))
    return dict(anyPost=summarize('onlinePostBlocks'),applicationPost=summarize('applicationPostBlocks'))


def report(create):
    plan = registered()
    reach, guests, seal = sealed(plan)
    trials, files = observations(plan, guests, 'fill', seal)
    m = modules()
    versions_report = {v:summarize(m, [r for r in trials if r['version'] == v])
                       for v in (OLD, plan['study']['candidate'])}
    data = dict(scope=plan['study']['scope'], design=plan['study']['design'], plan=digest(OUT / 'plan.json'),
                seal=digest(OUT / 'seal.json'), evidence=files, drawn=len(reach),
                access=dict(Counter(r['status'] for r in reach)), pairs=len(guests), builds=versions_report,
                prefillBlocks=blocked_initialization(reach),
                pairedClock=paired_clock(versions_report[OLD], versions_report[plan['study']['candidate']]),
                unresolvedSafety=sum(r['status'] in ('guard_failure', 'interrupted') or
                                     (r['attempted'] and r['status'] == 'rate_limited') for r in trials + reach),
                wholeApplicationCompletionRate=None, finalReviewRate=None)
    path = OUT / 'summary.json'
    if create and not path.exists():
        write(path, data)
    need(data == read(path), 'Evidence or summary changed')
    print('Workday access', data['access'], 'eligible first screens', data['pairs'],
          'unresolved safety records', data['unresolvedSafety'])
    for v, a in versions_report.items():
        print(v, 'observed', a['observed'], 'literal', a['literal']['correct'],
              'mapped', a['mapped']['correct'], 'expected', a['literal']['expected'])


@contextmanager
def exclusive():
    OUT.mkdir(exist_ok=True, parents=True)
    mutex = OUT / '.running'
    mutex.mkdir()
    try:
        yield
    finally:
        mutex.rmdir()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command', choices=['register','check','blank','seal','fill','report','verify'])
    ap.add_argument('--candidate')
    args = ap.parse_args()
    with exclusive():
        if args.command == 'register':
            need(args.candidate and not any(p.name != '.running' for p in OUT.iterdir()), 'Register once before reach')
            study = enrollment(args.candidate)
            write(OUT / 'plan.json', dict(study=study, registeredUTC=utc()))
        else:
            need(not args.candidate, 'Build choice is fixed at registration')
        if args.command in ('register', 'check'):
            registered()
        elif args.command in ('blank', 'fill'):
            need(not (OUT / 'summary.json').exists(), 'Already reported')
            asyncio.run(collect(args.command))
        elif args.command == 'seal':
            sealed(registered(), True)
        else:
            report(args.command == 'report')


if __name__ == '__main__':
    main()
