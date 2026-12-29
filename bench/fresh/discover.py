"""Public application discovery. No profile, no typing, no file upload or submit."""
from pathlib import Path
import json,sys,os,asyncio,hashlib,time,re
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'results/fresh'
data=(HERE/'sample.json').read_bytes()
assert hashlib.sha256(data).hexdigest()==json.load(open(HERE/'sources.json'))['sample_sha256']
PANEL=[r for r in json.loads(data) if r['site']!='Workday']
INV=(HERE/'inventory.js').read_text()
GUARD=(HERE.parent/'live'/'guard.js').read_text()
KEEP={'jobs.ashbyhq.com','job-boards.greenhouse.io','boards.greenhouse.io','job-boards.eu.greenhouse.io','jobs.lever.co','jobs.eu.lever.co'}
TEMP=Path(os.environ.get('FIELDWORK_TEMP',ROOT/'.runtime/fresh'))
def write(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=1)+'\n')
async def load(pg,t,row):
 start=time.perf_counter()
 elapsed=lambda:round((time.perf_counter()-start)*1000)
 resp=await pg.goto(t['url'],wait_until='domcontentloaded',timeout=36000)
 row.update(http=resp.status if resp else None,domMs=elapsed())
 row['resolved']=pg.url.split('?')[0].split('#')[0]
 if not resp or resp.status>=400:return 'http_error'
 if urlsplit(pg.url).hostname not in KEEP:return 'redirect'
 try:
  await pg.locator('input[type=email]:visible,input[type=text]:visible,input:not([type]):visible').first.wait_for(timeout=13000)
  await pg.wait_for_timeout(850)
 except Exception:pass
 row.update(loadMs=elapsed(),resolved=pg.url.split('?')[0].split('#')[0],pageTitle=(await pg.title())[:150])
 if urlsplit(pg.url).hostname not in KEEP:return 'redirect'
 row['fields']=await pg.evaluate(INV)
 row['submitVisible']=await pg.evaluate("""()=>[...document.querySelectorAll('button,[type=submit],[role=button]')].some(e=>e.getClientRects().length>0 && /submit (?:your |my )?application|submit now|^submit$/i.test((e.innerText||e.value||'').trim()))""")
 if row['submitVisible'] and len(row['fields'])>=3:return 'application'
 text=(await pg.locator('body').inner_text(timeout=4000))[:3500]
 if re.search(r'(job|posting|position|role|opportunity).{0,40}(not found|closed|no longer|expired|isn.t available|unavailable|has been filled)|no longer available|unable to find|no longer accepting|404',text,re.I):return 'expired'
 if re.search(r'(please (log|sign) in|create (an? )?account to)',text,re.I):return 'sign_in'
 return 'unconfirmed'
async def main():
 TEMP.mkdir(exist_ok=True,parents=True);OUT.mkdir(exist_ok=True,parents=True)
 target=OUT/'preflight.json'
 if target.exists():raise SystemExit('Preserve existing preflight. Use an isolated checkout for a new cohort.')
 progress=TEMP/'observed.jsonl'
 rows={r['page_id']:r for r in map(json.loads,progress.read_text().splitlines())} if progress.exists() else {}
 sem=asyncio.Semaphore(5);per={s:asyncio.Semaphore(2) for s in ['Ashby','Greenhouse','Lever']};blocked=set()
 async with async_playwright() as p:
  browser=await p.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking','--disable-quic'])
  async def one(t):
   if t['page_id'] in rows:return
   async with per[t['site']],sem:
    row={**t,'status':'not_started','fields':[]}
    if t['site'] in blocked:row['status']='rate_limit_deferred'
    else:
     ctx=await browser.new_context(service_workers='block',accept_downloads=False,viewport=dict(width=1440,height=1040))
     try:
      await ctx.add_init_script(GUARD)
      pg=await ctx.new_page()
      row['status']=await load(pg,t,row)
      if row.get('http')==429:blocked.add(t['site'])
     except Exception as e:row.update(status='error',error=str(e).splitlines()[0][:170])
     finally:await ctx.close()
    rows[t['page_id']]=row
    with progress.open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
    print(t['page_id'],row['status'],row.get('loadMs'),len(row['fields']),flush=True)
  await asyncio.gather(*(one(t) for t in PANEL))
  await browser.close()
 write(target,[rows[t['page_id']] for t in PANEL])
if __name__=='__main__':asyncio.run(main())
