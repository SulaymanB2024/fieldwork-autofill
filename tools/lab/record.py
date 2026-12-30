"""Record one real fill with the made-up applicant: form on the left, Fieldwork on the right. Sending is blocked.
python tools/lab/record.py [URL] [OUT.mp4]"""
import asyncio, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
sys.argv, args = sys.argv[:1], sys.argv[1:]
import importlib.util
spec = importlib.util.spec_from_file_location('lab_open', Path(__file__).with_name('open.py'))
src = spec.loader.get_source('lab_open').rsplit('asyncio.run(main())', 1)[0]
lab = {'__file__': str(Path(__file__).with_name('open.py')), '__name__': 'lab_open'}
exec(compile(src, 'open.py', 'exec'), lab)
URL = args[0] if args else lab['FORM']
OUT = Path(args[1]) if len(args) > 1 else lab['LAB'] / 'fill.mp4'

# The made-up applicant's own answers. The rest stay as preselected.
PICKS = {'gender': 'Woman', 'pronouns': 'She/her', 'race': 'White', 'orientation': 'Straight', 'citizenship': 'Citizen',
         **dict.fromkeys(['hispanic', 'lgbtq', 'transgender', 'disability', 'veteran', 'firstGen'], 'No')}


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ext = lab['test_copy']('record')
        guard = lab['HERE'] / 'guard'
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(str(tmp / 'b'), executable_path=str(lab['CHROME']), headless=True,
                ignore_default_args=['--disable-extensions'], viewport={'width': 900, 'height': 1000},
                args=[f'--disable-extensions-except={ext},{guard}', f'--load-extension={ext},{guard}'])
            eid = await lab['fieldwork_id'](ctx)
            await lab['load_person'](ctx, eid, 'demo')
            app = await ctx.new_page()
            await app.goto(URL, wait_until='domcontentloaded', timeout=60000)
            await app.wait_for_selector('input[type=email], #email, [name=email]', state='attached', timeout=30000)
            await app.wait_for_timeout(5000)
            top = 'document.querySelector("#first_name,input[type=email]").getBoundingClientRect().top+scrollY-120'
            await app.evaluate(f'scrollTo(0,{top})')
            ui = await ctx.new_page()
            await ui.set_viewport_size({'width': 400, 'height': 1000})
            await app.bring_to_front()
            await ui.goto(f'chrome-extension://{eid}/panel.html')
            await ui.locator('[data-action^="fill"]').first.wait_for(timeout=30000)
            n, on = 0, True
            async def film():
                nonlocal n
                loop = asyncio.get_event_loop(); start = loop.time()
                while on:
                    a, u = await asyncio.gather(app.screenshot(type='jpeg', quality=80), ui.screenshot(type='jpeg', quality=80))
                    due = int((loop.time() - start) * 10) + 1
                    while n < due:
                        (tmp / f'a{n:05}.jpg').write_bytes(a); (tmp / f'u{n:05}.jpg').write_bytes(u); n += 1
                    await asyncio.sleep(0.02)
            camera = asyncio.create_task(film())
            await ui.wait_for_timeout(2000)
            async def press(action):
                b = ui.locator(f'[data-action="{action}"]:visible').first
                await b.evaluate('e=>e.style.outline="4px solid #f0a500"')
                await ui.wait_for_timeout(900)
                await b.click()
            if await ui.locator('[data-action="usual"]:visible').count():
                await press('usual')
                for k, v in PICKS.items():
                    await ui.select_option(f'select[data-ask="{k}"]', label=v)
                for y in range(0, 1800, 60):
                    await ui.evaluate(f'scrollTo(0,{y})')
                    await ui.wait_for_timeout(60)
                await press('saveUsual')
                await ui.wait_for_timeout(2500)
            await press('fillPdf' if await ui.locator('[data-action="fillPdf"]').count() else 'fill')
            for _ in range(80):
                await ui.wait_for_timeout(500)
                if await ui.evaluate('!busy&&!!data&&lastAction==="fill"'): break
            await ui.wait_for_timeout(1500)
            text = await ui.locator('main').inner_text()
            h = await app.evaluate('document.documentElement.scrollHeight')
            y = await app.evaluate('scrollY')
            while y < h - 1000:
                y += 25
                await app.evaluate(f'scrollTo(0,{y})'); await app.wait_for_timeout(60)
            await app.wait_for_timeout(1000)
            on = False
            await camera
            await ctx.close()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '10', '-i', str(tmp / 'a%05d.jpg'), '-framerate', '10', '-i', str(tmp / 'u%05d.jpg'),
            '-filter_complex', '[0:v][1:v]hstack', '-pix_fmt', 'yuv420p', '-crf', '24', str(OUT)], check=True)
        print(text[:1200]); print(OUT)
asyncio.run(main())
