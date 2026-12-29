"""One preflight retry for every empty unconfirmed/error page, without replacing originals."""
from pathlib import Path
import json,asyncio,os,sys,hashlib,time,datetime
from urllib.parse import urlsplit
import discover
from key import save,getobs
HERE=discover.HERE
OUT=discover.OUT
TEMP=discover.TEMP
FROZEN={"selection":"Exactly one extra preflight for every first attempt with zero captured questions and status error or unconfirmed. Exclude HTTP errors, rate limits, nonempty inventories, closed, gated and redirected forms. A successful complete second surface supplies the grading key. Preserve both attempts and statuses.",
        "concurrency":1,"navigation_timeout_ms":60000,"text_control_timeout_ms":45000,"settle_ms":2200,"sample_sha256":hashlib.sha256((HERE/'sample.json').read_bytes()).hexdigest()}
def eligible(t):return not t.get('fields') and t['status'] in ('unconfirmed','error')
async def one(browser,t):
 row=dict(t,attempt=2,fields=[])
 ctx=await browser.new_context(service_workers='block',accept_downloads=False,viewport=dict(width=1440,height=1040))
 try:
  await ctx.add_init_script(discover.GUARD)
  pg=await ctx.new_page();start=time.perf_counter()
  resp=await pg.goto(t['url'],wait_until='domcontentloaded',timeout=FROZEN['navigation_timeout_ms'])
  row.update(http=resp.status if resp else None,domMs=round((time.perf_counter()-start)*1000),resolved=pg.url.split('?')[0].split('#')[0])
  if not resp or resp.status>=400:row['status']='http_error';return row
  if urlsplit(pg.url).hostname not in discover.KEEP:row['status']='redirect';return row
  try:await pg.locator('input[type=email]:visible,input[type=text]:visible,input:not([type]):visible').first.wait_for(timeout=FROZEN['text_control_timeout_ms'])
  except Exception:pass
  await pg.wait_for_timeout(FROZEN['settle_ms'])
  row.update(loadMs=round((time.perf_counter()-start)*1000),resolved=pg.url.split('?')[0].split('#')[0],pageTitle=(await pg.title())[:150])
  if urlsplit(pg.url).hostname not in discover.KEEP:row['status']='redirect';return row
  row['fields']=await pg.evaluate(discover.INV)
  row['submitVisible']=await pg.evaluate("""()=>[...document.querySelectorAll('button,[type=submit],[role=button]')].some(e=>e.getClientRects().length>0 && /submit (?:your |my )?application|submit now|^submit$/i.test((e.innerText||e.value||'').trim()))""")
  row['status']='application' if row['submitVisible'] and len(row['fields'])>=3 else 'unconfirmed'
 except Exception as e:row.update(status='error',error=str(e).splitlines()[0][:170])
 finally:await ctx.close()
 return row
async def main():
 path=HERE/'preflight-retry.json'
 if not path.exists():
  save(path,dict(**FROZEN,preregistered_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
 else:assert all(json.load(open(path))[k]==v for k,v in FROZEN.items())
 progress=TEMP/'observed.jsonl'
 record=TEMP/'retry.jsonl'
 retried=getobs(record) if record.exists() else {}
 async with discover.async_playwright() as p:
  b=await p.chromium.launch(channel='chromium',headless=True)
  while True:
   d=getobs(progress)
   pending=[r for r in discover.PANEL if r['page_id'] in d and eligible(d[r['page_id']]) and r['page_id'] not in retried]
   if pending:
    r=await one(b,pending[0])
    retried[r['page_id']]=r
    with record.open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
    print(r['page_id'],r['status'],r.get('loadMs'),len(r['fields']),flush=True)
   elif len(d)==len(discover.PANEL):break
   else:await asyncio.sleep(5)
  await b.close()
 original=[d[r['page_id']] for r in discover.PANEL]
 assert set(retried)=={r['page_id'] for r in original if eligible(r)}
 save(OUT/'preflight-rechecks.json',list(retried.values()))
 save(OUT/'preflight-resolved.json',[retried[r['page_id']] if retried.get(r['page_id'],{}).get('status')=='application' else r for r in original])
if __name__=='__main__':asyncio.run(main())
