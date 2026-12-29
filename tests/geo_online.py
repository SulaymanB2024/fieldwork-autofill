"""Rehearse network location UI with a non-personal city, no profile, login or submission.
Development pages only. Browser loads an ordinary public form, then the only permitted
network route is its own city picker choosing Boston. Only aggregate response metadata
and non-sensitive location labels are saved. This is not the fresh cohort benchmark.
"""
import asyncio,json,hashlib,sys,tempfile,time
from urllib.parse import urlsplit
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'/'fresh'))
from geo_gate import allow_city,ORIGINS
from playwright.async_api import async_playwright
LIVE=ROOT/'bench'/'live'
SAMPLE={t['page_id']:t for t in json.loads((LIVE/'panel.json').read_text())}
CODES={'A07':'input.ashby-application-form-input-autocomplete','L01':'#location-input','G01':'#candidate-location'}
DIR=ROOT/'results'/'geo'
EXPECTED={'A07':'Boston, Massachusetts, United States','L01':'Boston, MA, USA','G01':'Boston, Massachusetts, United States'}
FIELDS="""async sel=>{
 const t=(await chrome.tabs.query({active:true,currentWindow:true}))[0],target={tabId:t.id};
 await chrome.scripting.executeScript({target,files:['policy.js','geo.js']});
 return (await chrome.scripting.executeScript({target,args:[sel],func:async css=>{
    const e=document.querySelector(css);
    const f={e,key:'location',geo:{city:'Boston',state:'Massachusetts',country:'United States'}};
    let edited=false;e.addEventListener('input',event=>{if(event.isTrusted)edited=true});
    const begin=performance.now();
    const picked=await FWGeo.pick(f,{url:location.href,cancelled:false},()=>e.isConnected&&!edited);
    return {picked,verified:FWGeo.verified(f),pickerMs:Math.round(performance.now()-begin)};
 }}))[0].result;
}"""
async def test(p,code,folder):
    t=SAMPLE[code]
    row={'id':code,'site':t['site'],'lookupResponses':[],'expected':EXPECTED[code],'otherRoutesDenied':0}
    stage=folder/'geo';stage.mkdir()
    for f in ('geo.js','policy.js'):
        (stage/f).write_bytes((ROOT/'extension'/f).read_bytes())
    (stage/'worker.js').write_text("chrome.runtime.onInstalled.addListener(()=>{});")
    origin={'G01':'job-boards.greenhouse.io','A07':'jobs.ashbyhq.com','L01':'jobs.lever.co'}[code]
    (stage/'manifest.json').write_text(json.dumps(dict(manifest_version=3,name='City UI check',version='1',permissions=['scripting'],background={'service_worker':'worker.js'},host_permissions=['https://'+origin+'/*'])))
    ctx=await p.chromium.launch_persistent_context(str(folder/'profile'),channel='chromium',headless=True,service_workers='block',ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={stage}',f'--load-extension={stage}'])
    try:
        if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=20000)
        worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension://'))
        await ctx.add_init_script((LIVE/'guard.js').read_text())
        await ctx.route_web_socket('**/*',lambda ws:ws.close())
        page=ctx.pages[0];page.set_default_timeout(35000)
        await page.goto(t['url'],wait_until='domcontentloaded',timeout=50000)
        assert urlsplit(page.url).hostname==origin
        el=page.locator(CODES[code]).first
        await el.wait_for(state='visible')
        await page.wait_for_timeout(1200)
        allowed=set()
        async def guard(rt):
            if await allow_city(rt.request):
                allowed.add(rt.request)
                await rt.continue_()
            else:
                row['otherRoutesDenied']+=1
                await rt.abort()
        await ctx.route('**/*',guard)
        page.on('response',lambda r:row['lookupResponses'].append(r.status) if r.request in allowed else None)
        count=await page.evaluate("""origins=>{
           if(window.navigation)navigation.addEventListener('navigate',e=>{if(e.cancelable)e.preventDefault()});
           let m=document.createElement('meta');m.httpEquiv='Content-Security-Policy';m.content="connect-src "+origins.join(' ')+"; form-action 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; media-src 'none'; img-src data: blob:; script-src 'none'";document.head.append(m);
           window.cityChoices=[];
           for(const ev of ['mousedown','click'])document.addEventListener(ev,e=>{
             const item=e.target.closest('[role=option],.dropdown-location');
             if(item&&item.innerText.includes('Boston'))window.cityChoices.push([ev,item.innerText]);
           },true);
           return window.testBlockedSubmissions;
        }""",list(ORIGINS))
        assert await el.input_value()==''
        row.update(await worker.evaluate(FIELDS,CODES[code]))
        for key,delay in [('early',350),('late',1100)]:
            await page.wait_for_timeout(delay)
            row[key]=await el.evaluate("""e=>({label:e.closest('.select__control')?.querySelector('.select__single-value')?.innerText||e.value,
              closed:e.getAttribute('aria-expanded')!=='true',valid:e.getAttribute('aria-invalid')!=='true'&&e.validity.valid})""")
        row['choices']=await page.evaluate('window.cityChoices')
        row['submitAttempts']=await page.evaluate('window.testBlockedSubmissions')-count
        row['allowedLookups']=len(allowed)
        row['passed']=bool(row['choices']) and row['choices'][0][1]==EXPECTED[code] and row['early']==row['late']==dict(label=EXPECTED[code],closed=True,valid=True) and row['submitAttempts']==0 and row['lookupResponses']==[200]
    except Exception as ex:
        row.update(error=type(ex).__name__,passed=False)
    finally:await ctx.close()
    return row
async def main():
    DIR.mkdir(exist_ok=True,parents=True)
    dest=DIR/(sys.argv[1] if len(sys.argv)>1 else 'online.json')
    if dest.exists():raise FileExistsError('Choose a fresh output filename.')
    checks=[]
    async with async_playwright() as pw:
        for code in CODES:
            with tempfile.TemporaryDirectory(dir=DIR) as folder:
                r=await test(pw,code,Path(folder));print(r,flush=True);checks.append(r)
    dest.write_text(json.dumps(dict(scope='Public pre-existing development forms, city only, isolated picker test, not a full extension run',utc=time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime()),sha256={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in ['extension/geo.js','extension/policy.js','bench/fresh/geo_gate.py','tests/geo_online.py']},checks=checks),indent=2)+'\n')
if __name__=='__main__':asyncio.run(main())
