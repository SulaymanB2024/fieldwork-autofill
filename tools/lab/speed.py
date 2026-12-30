"""Seconds to fill live forms with the made-up applicant. Headless, sending blocked, nothing saved but numbers.

  python tools/lab/speed.py [--ext DIR] [--runs 2] [URL ...]

Prints one line per form: scan, fill and résumé seconds, fields filled, and where the fill time went.
"""
import argparse, asyncio, json, os, statistics, tempfile
from pathlib import Path
from playwright.async_api import async_playwright

src = Path(__file__).with_name('open.py').read_text().rsplit('asyncio.run(main())', 1)[0]
lab = {'__file__': str(Path(__file__).with_name('open.py')), '__name__': 'lab_open'}
exec(compile(src, 'open.py', 'exec'), lab)
FORMS = [lab['FORM'], 'https://job-boards.greenhouse.io/embed/job_app?for=affirm&token=8011375003',
         'https://jobs.ashbyhq.com/ramp/40f43993-21e8-4db1-a9f4-7a3e6098a9ba/application']

RUN = '''async id=>{
  const {profile,resume}=await chrome.storage.local.get(['profile','resume']);
  const tab=await chrome.tabs.get(id),t=[performance.now()],base={targetURL:tab.url,memory:[]};
  const scan=await fieldworkRun(id,profile,{...base,mode:'scan'});t.push(performance.now());
  const fill=await fieldworkRun(id,profile,{...base,mode:'fill',preview:scan.fields.map(({documentId,id})=>({documentId,id}))});t.push(performance.now());
  const f=fill.fields.find(x=>x.kind==='file'&&x.key==='resume'&&x.status==='file');let cv='none';
  if(f)cv=(await fieldworkRun(id,profile,{...base,mode:'attach',documentId:f.documentId,id:f.id,file:resume})).fields[0].status;
  t.push(performance.now());
  const n=s=>fill.fields.filter(x=>x.status===s).length;
  return {scan:t[1]-t[0],fill:t[2]-t[1],cv:t[3]-t[2],resume:cv,filled:n('filled'),left:n('review'),total:fill.fields.length,timing:fill.timing,
    answers:fill.fields.filter(x=>x.status==='filled').map(x=>[x.label.slice(0,60),x.value]),missed:fill.fields.filter(x=>x.status==='review').map(x=>[x.label.slice(0,60),x.reason])};
}'''


# The page's own framework must own the form, or it redraws everything and drops what was filled.
LIVE = '() => { const e = document.querySelector("form input:not([type=hidden]), input[type=email]"); return document.readyState === "complete" && !!e && Object.keys(e).some(k => k.startsWith("__react")) }'


async def forms(pw, ext, urls, runs):
    """All forms load together, then each is timed on its own."""
    guard = lab['HERE'] / 'guard'
    got = {u: [] for u in urls}
    with tempfile.TemporaryDirectory() as tmp:
        ctx = await pw.chromium.launch_persistent_context(tmp, executable_path=str(lab['CHROME']), headless=True,
            ignore_default_args=['--disable-extensions'], viewport={'width': 1200, 'height': 1000},
            args=[f'--disable-extensions-except={ext},{guard}', f'--load-extension={ext},{guard}'])
        try:
            eid = await lab['fieldwork_id'](ctx)
            await lab['load_person'](ctx, eid, 'demo')
            ui = await ctx.new_page()
            await ui.goto(f'chrome-extension://{eid}/panel.html')
            async def load(url):
                page = await ctx.new_page()
                await page.goto(url, wait_until='domcontentloaded', timeout=45000)
                for _ in range(60):
                    if await page.evaluate(LIVE): break
                    await asyncio.sleep(0.25)
                await page.wait_for_timeout(1200)
                return page
            for _ in range(runs):
                pages = await asyncio.gather(*[load(u) for u in urls], return_exceptions=True)
                for url, page in zip(urls, pages):
                    if isinstance(page, Exception):
                        print('failed to load:', url[-46:], str(page)[:120]); continue
                    try:
                        await page.bring_to_front()
                        tab = await ui.evaluate('u=>chrome.tabs.query({}).then(t=>t.find(x=>x.url===u).id)', page.url)
                        worker = next(w for w in ctx.service_workers if eid in w.url)
                        got[url].append(await worker.evaluate(RUN, tab))
                    except Exception as e:
                        print('failed:', url[-46:], str(e)[:160])
                    await page.close()
        finally:
            await ctx.close()
    return got


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('urls', nargs='*'); ap.add_argument('--ext'); ap.add_argument('--runs', type=int, default=2)
    ap.add_argument('--show', action='store_true', help='list answers and misses'); ap.add_argument('--json')
    a = ap.parse_args()
    if a.ext:
        lab['TREE'] = Path(a.ext).resolve().parent
    ext, all_ = lab['test_copy']('speed-' + str(os.getpid())), {}
    async with async_playwright() as pw:
        all_ = await forms(pw, ext, a.urls or FORMS, a.runs)
        for url, got in all_.items():
            if not got:
                continue
            m = lambda k: statistics.median(r[k] for r in got) / 1000
            r = got[-1]
            print(f"{url[-46:]}  total {m('scan') + m('fill') + m('cv'):.1f}s = scan {m('scan'):.1f} + fill {m('fill'):.1f} + resume {m('cv'):.1f} ({r['resume']})  "
                  f"{r['filled']} filled, {r['left']} left of {r['total']}  {json.dumps(r['timing'])}")
            if a.show:
                for x in r['answers']: print('   =', x)
                for x in r['missed']: print('   ?', x)
    if a.json:
        Path(a.json).write_text(json.dumps(all_, indent=1))
    lab['shutil'].rmtree(ext, ignore_errors=True)

asyncio.run(main())
