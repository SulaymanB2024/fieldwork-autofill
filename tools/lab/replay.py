"""Rebuild every sampled form as a local page, run the real Fieldwork engine on it and save each decision.
python tools/lab/replay.py [tune|unseen] [--tag NAME] [--build REV]   -> .runtime/lab/replay/<split>-<tag>.jsonl
Offline, made-up applicant only. It tests what Fieldwork decides, not each site's own widgets.
Unseen rows are for scoring: this script never prints them."""
import asyncio, collections, html, json, re, subprocess, sys, time
from pathlib import Path
from playwright.async_api import async_playwright
TREE = Path(__file__).resolve().parents[2]
MAIN = Path(subprocess.check_output(['git', '-C', str(TREE), 'rev-parse', '--path-format=absolute', '--git-common-dir'], text=True).strip()).parent
LAB = MAIN / '.runtime/lab'
CHROME = next((MAIN / '.runtime/browsers').glob('chromium-*/chrome-mac-arm64/*.app/Contents/MacOS/*'))
FILES = re.findall(r"'([\w/.]+\.js)'", re.search(r'files:\s*\[(.*?)\]', (TREE / 'extension/worker.js').read_text(), re.S)[1])
MADE_UP = {'gender': 'Woman', 'pronouns': 'She/her', 'race': 'White', 'orientation': 'Straight', 'citizenship': 'Citizen',
           **{k: 'No' for k in ('hispanic', 'lgbtq', 'transgender', 'disability', 'veteran', 'firstGen')}}


def code(build=None):
    read = (lambda f: subprocess.check_output(['git', '-C', str(TREE), 'show', f'{build}:extension/{f}'], text=True)) if build else (lambda f: (TREE / 'extension' / f).read_text())
    out = []
    for f in FILES:
        try:
            out.append(read(f))
        except subprocess.CalledProcessError:
            continue  # the file did not exist yet at that commit
    src = ';\n'.join(out)
    assert 'globalThis.fieldwork={run' in src
    return src.replace('globalThis.fieldwork={run', 'globalThis.fieldwork={snapshot,disposition,run', 1)


def places():
    """Where each job is, from the saved public listings."""
    out = {}
    for f in (LAB / 'sample/raw').iterdir():
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        if f.name.startswith('gh-') and isinstance(d, dict) and d.get('id'):
            out['greenhouse', str(d['id'])] = (d.get('location') or {}).get('name') or ''
        elif f.name.startswith('lv-') and isinstance(d, list):
            for j in d: out['lever', j['id']] = (j.get('categories') or {}).get('location') or ''
        elif f.name.startswith('ab-') and isinstance(d, dict):
            for j in d.get('jobs') or []: out['ashby', j['id']] = j.get('location') or ''
    return out


def control(i, r):
    e, n, opts = html.escape, f'q{i}', r['options'] or []
    req = ' required' if r['required'] else ''
    lab = e(r['label']) + ('<span>*</span>' if r['required'] else '')
    help_ = f'<div id="{n}-d">{e(r["help"][:1500])}</div>' if r.get('help') else ''
    d = f' aria-describedby="{n}-d"' if help_ else ''
    t = r['type']
    if t == 'yesno':
        opts, t = ['Yes', 'No'], 'radio'
    if t in ('radio', 'multi') and opts:
        kind = 'radio' if t == 'radio' else 'checkbox'
        boxes = ''.join(f'<div><label><input type="{kind}" name="{n}" value="{k}"{req if kind == "radio" else ""}>{e(str(o))}</label></div>' for k, o in enumerate(opts))
        return f'<fieldset data-row="{i}"><legend>{lab}</legend>{help_}{boxes}</fieldset>'
    if t == 'select':
        body = f'<select id="{n}"{req}{d}><option value="">Select...</option>' + ''.join(f'<option value="{k}">{e(str(o))}</option>' for k, o in enumerate(opts)) + '</select>'
    elif t == 'textarea':
        body = f'<textarea id="{n}"{req}{d}></textarea>'
    else:
        kind = 'file' if t == 'file' else 'date' if t == 'date' else 'text'
        body = f'<input type="{kind}" id="{n}"{req}{d}>'
    return f'<div class="field-wrapper" data-row="{i}"><label for="{n}">{lab}</label>{help_}{body}</div>'


def page_for(rows, place):
    r = rows[0][1]
    out, last = [], None
    for i, q in rows:
        if q['section'] != last:
            last = q['section']
            out.append(f'</section><section>{"<h3>" + html.escape(last[:170]) + "</h3>" if last else ""}')
        out.append(control(i, q))
    title = f'{r["title"]} at {r["employer"]}'
    return f'<!doctype html><title>{html.escape(title)}</title><h1>{html.escape(r["title"])}</h1><div class="job__location">{html.escape(place)}</div><form><section>{"".join(out)}</section></form>'


SCAN = """([p])=>{
  const rows={};
  for(const f of fieldwork.snapshot(p)){
    const i=f.e.closest('[data-row]')?.dataset.row,d=fieldwork.disposition(f);
    if(i==null)continue;
    (rows[i]??=[]).push({s:d.status,v:f.said||f.match?.label||f.value||'',ask:f.ask||'',key:f.key||'',policy:f.policy,why:d.reason||f.reason||'',check:!!f.check});
  }
  return rows;
}"""
RANK = ['ready', 'suggested', 'file', 'essay', 'review', 'covered', 'preserved']


async def replay(split, tag='now', build=None, src=None, answers=True):
    rows = [json.loads(l) for l in (LAB / 'sample/questions.jsonl').read_text().splitlines()]
    jobs = collections.defaultdict(list)
    for i, r in enumerate(rows):
        if r['split'] == split:
            jobs[r['system'], r['employer'], r['job']].append((i, r))
    where, src = places(), src or code(build)
    person = json.loads((MAIN / '.private/trial/fake/profile.json').read_text())
    out, slow, errors = {}, [], []
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=str(CHROME), headless=True)
        ctx = await b.new_context(viewport={'width': 1100, 'height': 1000})
        queue = list(jobs.items())

        async def worker():
            page = await ctx.new_page()
            body = {}
            async def serve(route): await route.fulfill(body=body['html'], content_type='text/html; charset=utf-8')
            await page.route('**/*', serve)
            while queue:
                key, qs = queue.pop()
                body['html'] = page_for(qs, where.get((key[0], key[2]), ''))
                await page.goto(qs[0][1]['url'], wait_until='load')
                await page.evaluate(src)
                p = dict(person)
                if answers:
                    p['answers'] = await page.evaluate("m=>({...Object.fromEntries(FWBank.asks.filter(a=>a.value).map(a=>[a.key,a.value])),...m,confirmed:true})", MADE_UP)
                t = time.perf_counter()
                try:
                    got = await page.evaluate(SCAN, [p])
                except Exception as x:
                    errors.append((key, str(x)[:200])); continue
                slow.append((time.perf_counter() - t) * 1000)
                for i, r in qs:
                    f = sorted(got.get(str(i), []), key=lambda f: RANK.index(f['s']) if f['s'] in RANK else 9)
                    best = f[0] if f else {'s': 'missed', 'v': '', 'ask': '', 'key': '', 'policy': '', 'why': 'Not seen', 'check': False}
                    if len([x for x in f if x['s'] == 'ready']) > 1: best = {**best, 'v': ' | '.join(x['v'] for x in f if x['s'] == 'ready')}
                    out[i] = best
        await asyncio.gather(*(worker() for _ in range(6)))
        await b.close()
    d = LAB / 'replay'; d.mkdir(exist_ok=True)
    (d / f'{split}-{tag}.jsonl').write_text(''.join(json.dumps({'row': i, **out[i]}, ensure_ascii=False) + '\n' for i in sorted(out)))
    n = collections.Counter(x['s'] for x in out.values())
    slow.sort()
    print(f'{split} {tag}: {len(jobs)} forms, {len(out)} questions, {dict(n.most_common())}, scan ms median {slow[len(slow)//2]:.0f} p95 {slow[int(len(slow)*.95)]:.0f}, errors {len(errors)} {errors[:2]}')
    return rows, out


if __name__ == '__main__':
    a = sys.argv[1:]
    get = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    asyncio.run(replay('unseen' if 'unseen' in a else 'tune', get('--tag', 'now'), get('--build')))
