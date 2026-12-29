"""Isolated Chromium sessions for signed-out public-page observation and disconnected extension tests."""
from pathlib import Path
import asyncio, tempfile, os, re, json, time
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
RESULT=ROOT/'results'/'live'
SCRATCH=Path(os.environ.get("FIELDWORK_TEMP",ROOT/'.runtime'/'live'))
EXT=ROOT/'extension'
PANEL=json.loads((HERE/'panel.json').read_text())
def split(t): return 'blocked-cohort' if t['site']=='Workday' else 'holdout' if t['employer'] in ('Figma','Zoox','Notion') else 'development'
def put(path,data):
 path.parent.mkdir(exist_ok=True,parents=True)
 path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def elapsed(start):return round((time.perf_counter()-start)*1000)
async def launch(p,folder,ext=False):
 opts=dict(viewport={'width':1440,'height':1040},headless=True,accept_downloads=False)
 if os.environ.get("FIELDWORK_CHROMIUM"):opts['executable_path']=os.environ['FIELDWORK_CHROMIUM']
 else: opts['channel']='chromium'
 args=['--disable-background-networking','--disable-sync','--disable-quic','--disable-features=BackForwardCache','--disable-breakpad']
 if ext:
  opts['service_workers']='block'
  args += [f'--disable-extensions-except={ext}',f'--load-extension={ext}']
  opts['ignore_default_args']=['--disable-extensions']
 ctx=await p.chromium.launch_persistent_context(str(folder),args=args,**opts)
 return ctx
async def load(pg,t,row):
 start=time.perf_counter()
 r=await pg.goto(t['url'],wait_until='domcontentloaded',timeout=32000)
 row.update(http=r.status if r else None,resolved=pg.url.split('?')[0],domMs=elapsed(start))
 if not r or r.status>=400:row['status']='http_error';return False
 ready=pg.locator('input[type="email"]:visible,input[type="text"]:visible,input:not([type]):visible,textarea:visible')
 if t['site']=='Workday':ready=pg.get_by_role('heading',name=re.compile('^Sign In$|^Create Account$',re.I)).or_(pg.get_by_text(re.compile('current step 1 of 6 Create Account/Sign In',re.I)))
 try:await ready.first.wait_for(state='visible',timeout=20000)
 except Exception:pass
 await pg.wait_for_timeout(2100)
 row['loadMs']=elapsed(start)
 row['title']=(await pg.title())[:180]
 tree=await pg.locator('body').aria_snapshot(timeout=15000)
 gate=bool(re.search('current step .*?Create Account/Sign In|heading "(?:Sign In|Create Account)"',tree,re.I))
 submit=bool(re.search('button "Submit (?:your )?application',tree,re.I))
 row['status']='login_required' if gate else 'application' if submit and await pg.locator('input[type="text"]:visible,input[type=email]:visible,input:not([type]):visible').count() else 'unconfirmed'
 return row['status']=='application'
async def pool(fn,tasks):
 SCRATCH.mkdir(exist_ok=True,parents=True)
 sem=asyncio.Semaphore(int(os.environ.get('FIELDWORK_JOBS','3')))
 limits=set()
 async with async_playwright() as p:
  async def one(t):
   async with sem:
    row={**t,'split':split(t)}
    if t['site'] in limits:row['status']='deferred_rate_limit'
    else:
     try:
      with tempfile.TemporaryDirectory(dir=SCRATCH,ignore_cleanup_errors=True) as folder:
       await fn(p,folder,t,row)
     except Exception as exc:
      row.update(status='error',error=str(exc).split('\n')[0][:220])
     if row.get('http')==429:limits.add(t['site'])
    print(t['page_id'],row['status'],row.get('loadMs',''),row.get('error',''),flush=True)
    return row
  return await asyncio.gather(*(one(t) for t in tasks))
async def observe(p,folder,t,row):
 ctx=await launch(p,folder)
 try:
  pg=ctx.pages[0]
  row['browser']=ctx.browser.version
  if await load(pg,t,row):
   body=await pg.locator('body').aria_snapshot()
   (SCRATCH/(t['page_id']+'.txt')).write_text(body)
   put(SCRATCH/(t['page_id']+'.json'),await pg.evaluate("""() => Array.from(document.querySelectorAll('input,select,textarea,button,[role="combobox"],[role="radio"],[contenteditable="true"]')).map(e=>({html:e.outerHTML.slice(0,440),label:e.labels?.[0]?.innerText, text:e.parentElement?.parentElement?.innerText?.slice(0,180),class:e.parentElement?.parentElement?.className,visible:!!e.getClientRects().length}))"""))
 finally:await ctx.close()
if __name__=='__main__':
 put(SCRATCH/'preflight-repeat.json',asyncio.run(pool(observe,PANEL)))
