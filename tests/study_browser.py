"""Exercise the standalone viewer in an offline browser, including small screens and JSON export."""
import argparse
import asyncio
import json
from pathlib import Path
import tempfile

from playwright.async_api import async_playwright
from test_study_report import fixture,report

WIDTHS=(320,390,740,768,1024,1440)
CHECK=r"""()=>{
    const all=Array.from(document.querySelectorAll('main,header,.hero,.side,.topic,button,table,footer'));
    const wide=all.filter(x=>x.clientWidth&&x.scrollWidth>x.clientWidth+2);
    return {overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth),
            wide:wide.map(x=>x.id||x.className||x.tagName),hidden:document.querySelector('#failure').hidden,
            headings:document.querySelectorAll('h1').length,
            labels:[...document.querySelectorAll('select')].every(x=>x.labels.length),
            valid:!/(?:NaN|undefined|\[object Object\]|Infinity)/.test(document.body.innerText)}
}"""


async def test(pw,path,doc,folder):
    browser=await pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking'])
    try:
        context=await browser.new_context(offline=True,service_workers='block',accept_downloads=True)
        issues=[]
        async def deny(route):
            if route.request.url==path.as_uri() and route.request.resource_type=='document':
                return await route.continue_()
            issues.append('Unexpected network request')
            await route.abort()
        await context.route('**/*',deny)
        page=await context.new_page()
        page.on('pageerror',lambda error:issues.append(str(error)))
        page.on('console',lambda event:issues.append(event.text) if event.type=='error' else None)
        await page.goto(path.as_uri(),wait_until='load')
        await page.wait_for_selector('#results strong',timeout=5000)
        initial='returning' if any(c['key']=='returning' for c in doc['cohorts']) else 'pooled'
        report.need(await page.locator('#cohort').input_value()==initial,'Wrong initial sample')
        async def measure():
            view=await page.evaluate(CHECK)
            report.need(view['overflow']<=2 and not view['wide'] and view['hidden'] and view['labels'] and
                        view['headings']==1 and view['valid'],str(view))
            report.need(not issues,str(issues[:3]))
        for width in WIDTHS:
            await page.set_viewport_size(dict(width=width,height=900))
            await measure()
            if folder and width in (390,1440):
                await page.screenshot(path=folder/('view-'+str(width)+'.png'),full_page=True)
        seen=0
        for width in (360,1100):
            await page.set_viewport_size(dict(width=width,height=850))
            for cohort in doc['cohorts']:
                if await page.is_enabled('#cohort'):
                    await page.select_option('#cohort',cohort['key'])
                report.need(await page.locator('#cohort').input_value()==cohort['key'],'Cohort selector drift')
                for site,group in cohort['sites'].items():
                    if await page.is_enabled('#board'):
                        await page.select_option('#board',site)
                    report.need(await page.locator('#board').input_value()==site,'Platform selector drift')
                    for version in cohort['builds'][1:]:
                        if await page.is_enabled('#version'):
                            await page.select_option('#version',version)
                        report.need(await page.locator('#version').input_value()==version,'Version selector drift')
                        await measure()
                        counts=group['grades'][version]['totals']
                        want=str(counts['endToEnd'])+' / '+str(group['accessible'])
                        got=(await page.locator('#results strong').first.inner_text()).replace(',','')
                        report.need(got==want,'Stale completion counts '+repr((want,got)))
                        await page.locator('#open-work summary').click()
                        for kind in ['clear','identityChecked']:
                            table=page.locator('#open-work table[data-kind="'+kind+'"]')
                            values=await table.locator('tbody td').all_text_contents()
                            for col,v in enumerate([report.OLD,version]):
                                bins=group['grades'][v]['handoff'][kind]
                                expected=[bins['exact'].get(str(j),0) for j in range(3)]
                                expected.extend([bins['included']-sum(expected),group['accessible']-bins['included']])
                                report.need([int(x.replace(',','')) for x in values[col::2]]==expected,
                                            'Incorrect remaining work')
                        await measure()
                        await page.locator('#open-work summary').click()
                        if await page.locator('#fields .more').count():
                            await page.locator('#fields .more').click()
                            report.need(await page.locator('#fields tbody:visible tr').count()==
                                        len(group['grades'][version]['knownByKey']),'Hidden field rows')
                            await measure()
                        seen+=1
        await page.locator('#reset').click()
        report.need(await page.locator('#cohort').input_value()==initial,'Reset failed')
        for item in report.WORKFLOWS:
            await page.select_option('#workflow',item)
            await measure()
        await page.locator('#assumptions').evaluate('el=>el.parentElement.open=true')
        await measure()
        async with page.expect_download(timeout=5000) as download:
            await page.locator('#export').click()
        exported=await download.value
        report.need(json.loads((await exported.path()).read_bytes())==doc,'Changed export')
        await measure()
        print('PASS',seen,'filtered views,',len(WIDTHS),'widths,',len(report.WORKFLOWS),'models and equivalent JSON export')
    finally:
        await browser.close()


async def run(synthetic,source,folder):
    if folder:
        report.need(not folder.resolve().is_relative_to(report.ROOT),'Keep screenshots outside the repository')
        folder.mkdir(parents=True,exist_ok=False)
    async with async_playwright() as pw:
        if synthetic:
            with tempfile.TemporaryDirectory() as root:
                path=Path(root)/'index.html'
                data=fixture()
                path.write_bytes(report.render(data))
                await test(pw,path,data,folder)
        else:
            data=json.loads((source/'study.json').read_bytes())
            path=(source/'index.html').resolve()
            report.need(path.read_bytes()==report.render(data),'Viewer differs from current data and sources')
            await test(pw,path,data,folder)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--synthetic',action='store_true')
    cli.add_argument('--source',type=Path,default=report.DEST)
    cli.add_argument('--screenshots',type=Path)
    a=cli.parse_args()
    asyncio.run(run(a.synthetic,a.source,a.screenshots))
