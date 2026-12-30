"""Fill one real form headless with the made-up applicant and list what is left. Sending is blocked.
python tools/lab/try.py [URL] [--before] [--shots DIR] [--build REV]
--before skips the ask-once answers; --build runs the extension as it was at that commit, for comparing"""
import asyncio, json, subprocess, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
args = sys.argv[1:]
shots = Path(args.pop(args.index('--shots') + 1)) if '--shots' in args else None
args = [a for a in args if a != '--shots']
build = args.pop(args.index('--build') + 1) if '--build' in args else None
debug = '--debug' in args
before = '--before' in args or bool(build)
args = [a for a in args if a not in ('--before', '--build', '--debug')]
sys.argv = sys.argv[:1]
here = Path(__file__).with_name('open.py')
lab = {'__file__': str(here), '__name__': 'lab_open'}
exec(compile(here.read_text().rsplit('asyncio.run(main())', 1)[0], 'open.py', 'exec'), lab)
URL = args[0] if args else lab['FORM']
# The made-up applicant's own choices. The rest keep the preselected answers.
MADE_UP = {'gender': 'Woman', 'pronouns': 'She/her', 'race': 'White', 'orientation': 'Straight', 'citizenship': 'Citizen'}
MADE_UP_NO = ['hispanic', 'lgbtq', 'transgender', 'disability', 'veteran', 'firstGen']


async def until(ui, test, seconds=45):
    for _ in range(seconds * 5):
        if await ui.evaluate(test): return
        await ui.wait_for_timeout(200)
    raise SystemExit('Timed out: ' + test + '\n' + (await ui.locator('body').inner_text())[:600])


async def usual(ui, keep=True):
    """Answer the ask-once screen the way a student does: open it, pick the personal ones, press Looks right."""
    try:
        await ui.locator('[data-action="usual"]:visible').first.click(timeout=15000)
    except Exception:
        return print('No ask-once card on this form')
    for k, v in MADE_UP.items():
        await ui.select_option(f'select[data-ask="{k}"]', label=v)
    for k in MADE_UP_NO:
        await ui.select_option(f'select[data-ask="{k}"]', label='No')
    if keep:
        await ui.click('[data-action="saveUsual"]')
        await until(ui, 'usual()&&!!data&&!busy')


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        lab['LAB'] = Path(tmp)
        if build:
            old = Path(tmp) / 'old.tar'
            subprocess.run(['git', '-C', str(lab['TREE']), 'archive', '-o', str(old), build, 'extension'], check=True)
            lab['TREE'] = Path(tmp) / 'old'
            lab['TREE'].mkdir()
            subprocess.run(['tar', '-xf', str(old), '-C', str(lab['TREE'])], check=True)
        ext, guard = lab['test_copy']('try'), lab['HERE'] / 'guard'
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(str(Path(tmp) / 'b'), executable_path=str(lab['CHROME']), headless=True,
                ignore_default_args=['--disable-extensions'], viewport={'width': 1100, 'height': 1000},
                args=[f'--disable-extensions-except={ext},{guard}', f'--load-extension={ext},{guard}'])
            eid = await lab['fieldwork_id'](ctx)
            await lab['load_person'](ctx, eid, 'demo')
            app = await ctx.new_page()
            await app.goto(URL, wait_until='domcontentloaded', timeout=60000)
            await app.wait_for_selector('input[type=email], #email, [name=email]', state='attached', timeout=30000)
            await app.wait_for_timeout(4000)
            ui = await ctx.new_page()
            sent = []
            app.on('requestfinished', lambda r: r.method == 'POST' and sent.append(('ok', r.url[:70])))
            app.on('requestfailed', lambda r: r.method == 'POST' and sent.append((r.failure, r.url[:70])))
            if debug: app.on('console', lambda m: 'FWDBG' in m.text and print(m.text[:900]))
            ui.on('pageerror', lambda e: print('PANEL ERROR', e))
            await ui.set_viewport_size({'width': 400, 'height': 1000})
            await app.bring_to_front()
            await ui.goto(f'chrome-extension://{eid}/panel.html')
            await ui.locator('[data-action^="fill"]').first.wait_for(timeout=30000)
            if not before:
                if shots: await ui.screenshot(path=str(shots / 'panel-ask.png'), full_page=True)
                await usual(ui, keep=not shots)
                if shots:
                    await ui.screenshot(path=str(shots / 'panel-usual.png'), full_page=True)
                    if await ui.evaluate('route==="usual"'):
                        await ui.click('[data-action="saveUsual"]')
                        await until(ui, 'usual()&&!!data&&!busy')
                await until(ui, '!!data&&!busy&&(usual()||!document.querySelector("#askOnce")?.offsetParent)&&lastAction!=="fill"')
                await ui.wait_for_timeout(300)
            if shots: await ui.screenshot(path=str(shots / 'panel-ready.png'), full_page=True)
            go = ui.locator('[data-action="fillPdf"]')
            try:
                await (go if await go.count() else ui.locator('[data-action="fill"]')).click(timeout=12000)
            except Exception:
                raise SystemExit("No Fill button. The panel says:\n" + (await ui.locator("body").inner_text())[:900])
            await until(ui, '!busy&&!!data&&lastAction==="fill"')
            out = await ui.evaluate('data.fields.map(f=>({s:(typeof pending==="function"?pending(f):["suggested","review","file"].includes(f.status))?"LEFT":f.status,st:f.status,req:f.required,k:f.kind,l:f.label,v:f.said||f.value,why:f.reason,c:f.concept,p:f.policy}))')
            if shots:
                await ui.screenshot(path=str(shots / 'panel-after.png'), full_page=True)
                await app.screenshot(path=str(shots / 'form-after.png'), full_page=True)
            if debug:
                for wait in (0, 3, 6):
                    await app.wait_for_timeout(wait * 1000)
                    print(wait, sent, await app.evaluate("[...document.querySelectorAll('.file-upload,[class*=file],[class*=resume],[class*=upload]')].slice(0,3).map(e=>e.innerText.slice(0,150)+' | '+e.outerHTML.slice(0,500))"))
            left = [f for f in out if f['s'] == 'LEFT']
            if debug: print(json.dumps(await ui.evaluate('data.fields.filter(pending).map(f=>f)'), indent=0)[:6000])
            print(f"{len(out)} questions: {sum(f['s'] == 'filled' for f in out)} filled, {len(left)} left for the student, "
                  f"{sum(f['s'] == 'covered' for f in out)} not needed")
            for f in sorted(out, key=lambda f: f['s'] != 'LEFT'):
                print(f"{f['s'][:8]:8} {'*' if f['req'] else ' '} {f['k'][:9]:9} {f['l'][:88]} => {str(f['v'])[:40]} [{(f['why'] or '')[:200]}]")
            await ctx.close()


asyncio.run(main())
