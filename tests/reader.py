"""Check the self-contained results reader with the browser network disabled."""
import sys, asyncio
from playwright.async_api import async_playwright
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
path=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'.tmp/report/Fieldwork-report-2027.html'
async def check():
    async with async_playwright() as p:
        b=await p.chromium.launch(channel='chromium')
        try:
            page=await b.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            await page.context.set_offline(True)
            await page.goto(path.resolve().as_uri())
            assert await page.locator('details').count()==128
            await page.select_option('#s','Lever')
            assert await page.locator('details:visible').count()==40
            await page.fill('#q','FL002')
            assert await page.locator('details:visible').count()==1
            await page.locator('details:visible summary').click()
            assert await page.locator('details[open] section').is_visible()
            await page.select_option('#s','')
            await page.fill('#q','')
            for width in [390,1100]:
                await page.set_viewport_size(dict(width=width,height=830))
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors
            print('128 rows, platform filter, employer search, detail toggle and mobile widths pass offline.')
        finally:await b.close()
asyncio.run(check())
