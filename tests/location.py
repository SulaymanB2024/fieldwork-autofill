"""Additional local, asynchronous lookup checks. No credit on the live panel."""
from pathlib import Path
import asyncio, tempfile, json, shutil, sys, os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'/'controlled'))
import evaluate as ev
CASES=[
 ('state alias','Portland','Oregon','United States',[['ME1','Portland, Maine, USA'],['OR1','Portland, OR, USA']],'OR1'),
 ('reversed','Portland','Oregon','United States',[['OR1','Portland, OR, USA'],['ME1','Portland, Maine, USA']],'OR1'),
 ('same city in another country','London','Ontario','Canada',[['UK1','London, England, United Kingdom'],['CA1','London, Ontario, Canada']],'CA1'),
 ('two identical options','Boston','MA','United States',[['US1','Boston, MA, US'],['US2','Boston, MA, US']],None),
 ('wrong state','Portland','Oregon','United States',[['ME1','Portland, ME, USA']],None),
 ('no jurisdiction','Portland','','United States',[['ME1','Portland, Maine, USA'],['OR1','Portland, OR, USA']],None),
 ('no results','Dublin','Leinster','Ireland',[],None),
 ('too slow','Dublin','Leinster','Ireland',[['IE1','Dublin, Leinster, Ireland']],None)
]
HTML="""<!doctype html><html><body><form onsubmit="window.attempts++;return false">
<label for="geo">City</label><input id="geo" role="combobox" aria-expanded="false" aria-controls="cities">
<button type="submit">Submit</button></form>
<div id="cities" role="listbox"></div><script>
const input=document.querySelector('#geo'),box=document.querySelector('#cities');
let timer;window.events=[];window.chosen=null;window.attempts=0;
input.oninput=()=>{
 clearTimeout(timer); box.replaceChildren();
 if(!input.value)return;
 input.setAttribute('aria-expanded','true');
 timer=setTimeout(()=>{
 for(const [key,label] of CHOICES){
    const e=document.createElement('button');
    e.setAttribute('role','option');e.type='button';e.textContent=label;
    e.onclick=()=>{window.events.push(key);window.chosen=key;input.value=label;
      box.replaceChildren();input.setAttribute('aria-expanded','false')};
    box.appendChild(e);
 }
 },DELAY)
}
input.onkeydown=e=>{if(e.key==='Escape'){clearTimeout(timer);box.replaceChildren();input.setAttribute('aria-expanded','false')}};
</script></body></html>"""
async def run():
    out=ROOT/'results'/'panel';out.mkdir(parents=True,exist_ok=True)
    records=[]
    with tempfile.TemporaryDirectory(dir=out) as work:
        ext=Path(work)/'ext'
        shutil.copytree(ev.EXT,ext)
        m=json.loads((ext/'manifest.json').read_text())
        m['host_permissions']=[ev.AUTH];m['optional_host_permissions'].remove(ev.AUTH)
        (ext/'manifest.json').write_text(json.dumps(m))
        async with ev.async_playwright() as pw:
            opts={'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {'channel':'chromium'}
            ctx=await pw.chromium.launch_persistent_context(str(Path(work)/'profile'),headless=True,**opts,
               ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                await ctx.set_offline(True)
                if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=24000)
                worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension:'))
                for i,(kind,city,state,country,opts,expected) in enumerate(CASES):
                    pg=await ctx.new_page();url=ev.URL+'cities-'+str(i)
                    content=HTML.replace('CHOICES',json.dumps(opts)).replace('DELAY','1700' if kind=='too slow' else '135')
                    await pg.route('**/*',lambda rt:rt.fulfill(body=content,content_type='text/html') if rt.request.url==url else rt.abort())
                    await pg.goto(url)
                    await worker.evaluate(ev.EXECUTE,dict(url=url,profile=dict(city=city,state=state,country=country),mode='fill'))
                    await pg.wait_for_timeout(950)
                    obs=await pg.evaluate('()=>({id:window.chosen,events:window.events,value:document.querySelector("#geo").value,submissions:window.attempts})')
                    ok=(obs['id']==expected and obs['events']==([expected] if expected else []) and obs['value']==dict(opts).get(expected,'') and not obs['submissions'])
                    records.append(dict(case=kind,expected=expected,actual=obs,passed=ok))
                    await pg.close()
            finally:await ctx.close()
    result=dict(experiment='Post hoc, simulated option service. No web request. Independent observed option ID, click count, visible text and submit counter.',engine_sha256=ev.digest(ev.EXT/'engine.js'),passed=sum(r['passed'] for r in records),total=len(records),cases=records)
    (out/'location.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['passed'],'of',result['total'])
    for r in records:
        if not r['passed']:print(r)
if __name__=='__main__':asyncio.run(run())
