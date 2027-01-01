"""Run the unmodified extension on the synthetic ATS fixtures, offline.

python -B bench/ats/run.py            run, print the table, compare outcomes with results/ats
python -B bench/ats/run.py --record   also rewrite results/ats/results.json and table.md

Two extensions: released 0.2.4 (versions/0.2.4.zip) and extension/ at the PINNED commit.
Set FIELDWORK_EXTENSION=<folder> to try another build in the second column.
The only change is a localhost host permission in a temporary copy, as tests/power.py does.
Scan, then fill with that scan as the preview, which is what the panel does.
Outcomes: right, wrong, missed (should have been filled, was not), left (rightly untouched).
Each field's ms is from the fill call to its last input event (median of three runs).
"""
from pathlib import Path
import asyncio, hashlib, io, json, os, re, shutil, statistics, subprocess, sys, tarfile, tempfile, zipfile
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'results' / 'ats'
EXPECTED = json.loads((HERE / 'expected.json').read_text())
PROFILE = json.loads((HERE.parent / 'fresh' / 'profile.json').read_text())
COUNTS = json.loads((OUT / 'counts.json').read_text())
REPEATS = 3
PINNED = '5e8d3c4'  # last extension/ change in engineering/0.3.0 at 635a792
PAGES = [  # page, system, how much of it was seen
    ('successfactors_entry', 'SAP SuccessFactors', 'create account (seen)'),
    ('successfactors_application', 'SAP SuccessFactors', 'application (assumed)'),
    ('icims_application', 'iCIMS', 'application (assumed)'),
    ('ukg_entry', 'UKG Pro Recruiting', 'sign up (seen)'),
    ('ukg_application', 'UKG Pro Recruiting', 'application (assumed)'),
    ('oracle_entry', 'Oracle Recruiting Cloud', 'email and terms (seen)'),
    ('oracle_application', 'Oracle Recruiting Cloud', 'application (assumed)'),
    ('adp_entry', 'ADP', 'Workforce Now guest (seen)'),
    ('adp_myjobs_entry', 'ADP', 'MyJobs sign-in (seen)'),
    ('adp_application', 'ADP', 'application (assumed)'),
]
# Every document: note when each marked control was last written.
RECORD = """window.__w={};for(const t of ['input','change','click'])addEventListener(t,e=>{
 const n=e.composedPath().find(x=>x.dataset&&x.dataset.k);if(n)window.__w[n.dataset.k]=Date.now()},true);"""
# One change each, to show the cause of a miss. Run on the second extension only.
VARIANTS = [  # page, old markup, new markup, what changed
    ('successfactors_entry', 'type="password"', 'type="hidden"', 'password inputs removed'),
    ('oracle_application', 'school-20', 'school', 'trailing number removed from the school id'),
    ('adp_entry', 'login_view_phone', 'view_phone', '"login" removed from the mobile number id'),
]
READ = """()=>{const out={};const walk=r=>{for(const e of r.querySelectorAll('*')){if(e.dataset.k){let v;
 if(e.getAttribute('role')==='radiogroup')v=e.querySelector('[aria-checked=true]')?.textContent||'';
 else if(e.type==='checkbox')v=e.checked?'checked':'unchecked';
 else if(e.tagName==='SELECT')v=e.value===''?'':e.selectedOptions[0].text;else v=e.value;
 out[e.dataset.k]={value:v,at:window.__w?.[e.dataset.k]||null}}if(e.shadowRoot)walk(e.shadowRoot)}};walk(document);return out}"""


def judge(expected, before, after):
    if expected is None:
        return 'left' if after == before else 'wrong'
    if expected.startswith('phone:'):
        want = re.sub(r'\D', '', expected)
        right = re.sub(r'\D', '', after) in (want, want[1:])
    else:
        right = after == expected
    return 'right' if right else 'missed' if after == before else 'wrong'


async def read(page):
    fields = {}
    for frame in page.frames:
        fields.update(await frame.evaluate(READ))
    return fields


async def once(context, worker, name, swap=None):
    page = await context.new_page()
    url = 'http://localhost/apply/' + name

    async def serve(route):
        file = HERE / 'fixtures' / (route.request.url.split('?')[0].rsplit('/', 1)[-1] + '.html')
        if route.request.method == 'GET' and file.is_file():
            body = file.read_text()
            if swap:
                assert swap[0] in body, swap
                body = body.replace(*swap)
            await route.fulfill(body=body, content_type='text/html; charset=utf-8')
        else:
            await route.abort()

    await page.route('**/*', serve)
    await page.goto(url)
    await page.bring_to_front()
    before = await read(page)
    assert swap or set(before) == set(EXPECTED[name]), (name, set(EXPECTED[name]) ^ set(before))
    result = await worker.evaluate("""async([url,profile])=>{
      const [tab]=await chrome.tabs.query({url});
      const base={targetURL:url,memory:[],localSuggestions:false};
      const scan=await globalThis.fieldworkRun(tab.id,profile,{...base,mode:'scan'});
      const start=Date.now();
      const fill=await globalThis.fieldworkRun(tab.id,profile,{...base,mode:'fill',
        preview:scan.fields.map(({documentId,id})=>({documentId,id}))});
      return {start,ms:Date.now()-start,fill};
    }""", [url, PROFILE])
    await page.wait_for_timeout(300)  # let anything the page does after the fill happen
    after = await read(page)
    await page.close()
    fields = {}
    for key, expected in EXPECTED[name].items():
        if key not in before:  # a variant removed the control
            continue
        outcome = judge(expected, before[key]['value'], after[key]['value'])
        at = after[key]['at']
        fields[key] = dict(outcome=outcome, value=after[key]['value'], ms=at - result['start'] if at else None)
    engine = [{k: f.get(k) for k in ('label', 'key', 'kind', 'policy', 'status', 'reason')} for f in result['fill']['fields']]
    return dict(ms=result['ms'], errors=result['fill']['errors'], fields=fields, engine=engine)


async def bench(playwright, source, temporary, variants=()):
    extension = Path(temporary) / 'extension'
    shutil.copytree(source, extension)
    manifest = json.loads((extension / 'manifest.json').read_text())
    manifest['host_permissions'] = ['http://localhost/*']
    (extension / 'manifest.json').write_text(json.dumps(manifest))
    context = await playwright.chromium.launch_persistent_context(
        str(Path(temporary) / 'browser'), channel='chromium', headless=True, ignore_default_args=['--disable-extensions'],
        args=['--disable-extensions-except=%s' % extension, '--load-extension=%s' % extension])
    try:
        await context.set_offline(True)
        await context.add_init_script(RECORD)
        worker = context.service_workers[0] if context.service_workers else await context.wait_for_event('serviceworker', timeout=30000)
        pages = {}
        for name, _, _ in PAGES:
            runs = [await once(context, worker, name) for _ in range(REPEATS)]
            first = runs[0]
            for other in runs[1:]:
                changed = [k for k, f in other['fields'].items() if f['outcome'] != first['fields'][k]['outcome']]
                assert not changed, (name, 'outcomes differ between repeats', changed)
            for key, field in first['fields'].items():
                times = [r['fields'][key]['ms'] for r in runs if r['fields'][key]['ms'] is not None]
                field['ms'] = round(statistics.median(times)) if times else None
            first['ms'] = round(statistics.median(r['ms'] for r in runs))
            pages[name] = first
        checks = []
        for name, old, new, change in variants:
            result = await once(context, worker, name, (old, new))
            checks.append(dict(page=name, change=change, before=tally(pages[name]['fields']), after=tally(result['fields'])))
        files = sorted(f for f in Path(source).rglob('*') if f.is_file())
        digest = hashlib.sha256(b''.join(f.read_bytes() for f in files)).hexdigest()[:12]
        return dict(version=manifest['version'], digest=digest, pages=pages, checks=checks)
    finally:
        await context.close()


def pinned(temporary):
    if os.environ.get('FIELDWORK_EXTENSION'):
        return Path(os.environ['FIELDWORK_EXTENSION']).resolve()
    archive = subprocess.run(['git', '-C', str(ROOT), 'archive', PINNED, 'extension'], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(Path(temporary) / 'pinned', filter='data')
    return Path(temporary) / 'pinned' / 'extension'


def tally(fields):
    return [sum(f['outcome'] == o for f in fields.values()) for o in ('right', 'wrong', 'missed', 'left')]


def table(runs):
    names = [r['version'] for r in runs]
    reach = {s['system']: '%d / %d' % (s['employers'], s['listings']) for s in COUNTS['systems']}
    head = ['System', 'Employers / listings', 'Page', 'Fields'] + [c for v in names for c in (v + ' right / wrong / missed / left', v + ' ms')]
    lines = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    for name, system, basis in PAGES:
        row = [system, reach[system], basis, str(len(EXPECTED[name]))]
        for run in runs:
            page = run['pages'][name]
            row += [' / '.join(map(str, tally(page['fields']))), str(page['ms'])]
        lines.append('| ' + ' | '.join(row) + ' |')
    for label, keep in (('Seen screens', '(seen)'), ('Assumed pages', '(assumed)')):
        chosen = [n for n, _, b in PAGES if keep in b]
        row = ['**%s**' % label, '', '', str(sum(len(EXPECTED[n]) for n in chosen))]
        for run in runs:
            sums = [sum(v) for v in zip(*(tally(run['pages'][n]['fields']) for n in chosen))]
            row += [' / '.join(map(str, sums)), str(sum(run['pages'][n]['ms'] for n in chosen))]
        lines.append('| ' + ' | '.join(row) + ' |')
    return '\n'.join(lines) + '\n'


def outcomes(runs):
    return {r['version']: [{p: {k: f['outcome'] for k, f in v['fields'].items()} for p, v in r['pages'].items()},
                           r['checks']] for r in runs}


async def main():
    with tempfile.TemporaryDirectory() as temporary:
        with zipfile.ZipFile(ROOT / 'versions' / '0.2.4.zip') as archive:
            archive.extractall(Path(temporary) / 'released')
        sources = [Path(temporary) / 'released' / 'extension', pinned(temporary)]
        async with async_playwright() as playwright:
            runs = [await bench(playwright, source, Path(temporary) / str(i), VARIANTS if i else ()) for i, source in enumerate(sources)]
    text = table(runs)
    print(text)
    for c in runs[-1]['checks']:
        print('%s with %s: %s -> %s (right, wrong, missed, left)' % (c['page'], c['change'], c['before'], c['after']))
    saved = OUT / 'results.json'
    if '--record' in sys.argv:
        saved.write_text(json.dumps(dict(repeats=REPEATS, runs=runs), indent=1) + '\n')
        (OUT / 'table.md').write_text(text)
        print('Recorded in', OUT.relative_to(ROOT))
    elif saved.exists():
        if outcomes(json.loads(saved.read_text())['runs']) != outcomes(runs):
            sys.exit('Outcomes DIFFER from results/ats/results.json')
        print('Every field outcome matches results/ats/results.json. Times vary between runs.')


if __name__ == '__main__':
    asyncio.run(main())
