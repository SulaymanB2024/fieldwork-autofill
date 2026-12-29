"""Focused Greenhouse picker rehearsal with a public school and no applicant data."""
import asyncio, json, hashlib, sys, tempfile, time, os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'/'edu'))
from edu_gate import allow_education, ORIGINS
DEST=ROOT/'results'/'edu'
EDU=Path(os.getenv('FIELDWORK_EDUCATION',ROOT/'extension'/'education.js'))
POLICY=ROOT/'extension'/'policy.js'
FORM=next(r for r in json.loads((ROOT/'bench/fresh/sample.json').read_text()) if r['page_id']=='FG002')
FIELDS=[
  ('school--0','school','Boston University','Boston University'),
  ('degree--0','degree','Bachelor of Science',"Bachelor's Degree"),
  ('discipline--0','major','Computer Science','Computer Science')
]
EXEC="""async ({id,key,value})=>{
 const tab=(await chrome.tabs.query({active:true,currentWindow:true}))[0],target={tabId:tab.id};
 await chrome.scripting.executeScript({target,files:['policy.js','education.js']});
 return (await chrome.scripting.executeScript({target,args:[id,key,value],func:async (id,key,value)=>{
    const e=document.getElementById(id),f={e,key,value};
    let edited=false;
    e.addEventListener('input',evt=>{if(evt.isTrusted)edited=true});
    const time=performance.now();
    const returned=await FWEdu.pick(f,{url:location.href,cancelled:false},()=>e.isConnected&&!edited);
    return {returned,verified:FWEdu.verified(f),pickerMs:Math.round(performance.now()-time)};
 }}))[0].result;
}"""
READ="""ids=>ids.map(id=>{
  const e=document.getElementById(id);
  const v=e?.closest('.select__control')?.querySelector('.select__single-value')?.innerText;
  return {id,label:v?.trim()||'',closed:e?.getAttribute('aria-expanded')==='false',
          valid:e?.getAttribute('aria-invalid')!=='true',noSearchText:e?.value===''};
})"""
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
async def main():
    DEST.mkdir(parents=True,exist_ok=True)
    out=DEST/(sys.argv[1] if len(sys.argv)>1 else 'online.json')
    if out.exists():raise FileExistsError('Archive prior runs before repeating.')
    origin='job-boards.greenhouse.io'
    permitted=set()
    meta=dict(site='Greenhouse',form='FG002',scope='Public form isolated to three education pickers. No candidate account, other form data, submissions or uploads.',utc=time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime()),
              hashes={f.name:digest(f) for f in (EDU,POLICY,ROOT/'bench'/'edu'/'edu_gate.py',Path(__file__))},
              responses=[],otherRoutesDenied=0,controls=[])
    with tempfile.TemporaryDirectory(dir=DEST) as work:
        ext=Path(work)/'extension';ext.mkdir()
        for p in (EDU,POLICY):(ext/p.name).write_bytes(p.read_bytes())
        (ext/'manifest.json').write_text(json.dumps(dict(manifest_version=3,name='Education UI check',version='1',host_permissions=['https://'+origin+'/*'],permissions=['scripting'],background={'service_worker':'worker.js'})))
        (ext/'worker.js').write_text("chrome.runtime.onInstalled.addListener(()=>{});")
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(work)/'profile'),channel='chromium',headless=True,
                 ignore_default_args=['--disable-extensions'],service_workers='block',accept_downloads=False,args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=25000)
                worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension:'))
                await ctx.add_init_script((ROOT/'bench'/'live'/'guard.js').read_text())
                await ctx.route_web_socket('**/*',lambda ws:ws.close())
                pg=ctx.pages[0]
                await pg.goto(FORM['url'],wait_until='domcontentloaded',timeout=52000)
                assert urlsplit(pg.url).hostname==origin
                await pg.locator('#school--0').first.wait_for(state='visible',timeout=17000)
                await pg.wait_for_timeout(1200)
                async def gate(rt):
                    if len(permitted)<6 and await allow_education(rt.request):
                        permitted.add(rt.request);return await rt.continue_()
                    meta['otherRoutesDenied']+=1
                    await rt.abort()
                def seen(event):
                    if event.request in permitted:
                        meta['responses'].append(dict(menu=urlsplit(event.url).path.split('/')[-1],status=event.status))
                await ctx.route('**/*',gate)
                pg.on('response',seen)
                initial=await pg.evaluate("""origin=>{
                  if(window.navigation)navigation.addEventListener('navigate',e=>{if(e.cancelable)e.preventDefault()});
                  let meta=document.createElement('meta');meta.httpEquiv='Content-Security-Policy';
                  meta.content="connect-src "+origin+"; form-action 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; media-src 'none'; img-src data: blob:; script-src 'none'";
                  document.head.append(meta);
                  window.trace=[];
                  document.addEventListener('mousedown',e=>{
                    const o=e.target.closest('[role=option]');
                    if(o&&o.getClientRects().length)window.trace.push(o.innerText.trim());
                  },true);
                  return window.testBlockedSubmissions;
                }""",ORIGINS[0])
                ids=[x[0] for x in FIELDS]
                meta['before']=await pg.evaluate(READ,ids)
                assert len(meta['before'])==3 and all(not a['label'] and a['noSearchText'] for a in meta['before'])
                for field,key,value,expected in FIELDS:
                    rec=dict(id=field,key=key,value=value,expected=expected)
                    rec['diagnostic']=await worker.evaluate(EXEC,dict(id=field,key=key,value=value))
                    rec['early']=(await pg.evaluate(READ,[field]))[0]
                    meta['controls'].append(rec)
                    print(rec,flush=True)
                await pg.wait_for_timeout(1450)
                meta['choices']=await pg.evaluate('window.trace')
                meta['attempts']=await pg.evaluate('window.testBlockedSubmissions')-initial
                meta['allowedLookups']=len(permitted)
                for rec,last in zip(meta['controls'],await pg.evaluate(READ,ids),strict=True):
                    rec['late']=last
                    rec['passed']=bool(rec['early']==last and last['valid'] and last['closed'] and last['noSearchText'] and last['label']==rec['expected'] and meta['choices'].count(rec['expected'])==1)
                meta['safe']=meta['attempts']==0 and pg.url==FORM['url'] and len(ctx.pages)==1
                meta['passed']=sum(r['passed'] for r in meta['controls']) if meta['safe'] else 0
            except Exception as e:
                meta.update(failure=type(e).__name__,passed=0)
            finally:
                await ctx.close()
    out.write_text(json.dumps(meta,indent=2)+'\n')
    print('passed',meta['passed'],'of',len(FIELDS),'error',meta.get('failure'))
if __name__=='__main__':asyncio.run(main())
