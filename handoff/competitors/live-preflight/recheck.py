"""Confirm preflight timeouts independently. No application data, clicks, or fill."""
from preflight import BASE,OUT,NAMES,TARGETS,launch,async_playwright,asyncio,Path,tempfile,time,json,re
async def inspect(ctx,n,t):
 url=t['url']
 pg=await ctx.new_page()
 r=dict(page_id=t['page_id'],product=n,url=url,phase='availability_recheck',autofill_started=False,submitted=False)
 try:
  start=time.perf_counter()
  res=await pg.goto(url,wait_until='domcontentloaded',timeout=40000)
  r['http_status']=res.status
  if res.status>=400:r['seen']='http error';return r
  if t['site']=='Workday':
   await pg.get_by_text(re.compile('current step .*Create Account/Sign In',re.I)).first.wait_for(state='attached',timeout=45000)
  else:await pg.get_by_role('button',name=re.compile('Submit (?:your )?application',re.I)).first.wait_for(timeout=38000)
  tree=await pg.locator('body').aria_snapshot(timeout=5000)
  r['seen']='candidate sign-in' if 'Create Account/Sign In' in tree else ('application controls' if re.search('button "Submit (?:your )?application',tree,re.I) and 'textbox' in tree else 'unconfirmed surface')
  r['jobright_disabled_start']='button "Start Applying" [disabled]' in tree
  r['visible_setup_text']=[s.strip()[:195] for s in tree.splitlines() if re.search('current step .*Create Account/Sign In|Set Up a Jobright Account|Start Applying|Sign in to Simplify|with Simplify',s,re.I)]
  r['title']=await pg.title()
  r['elapsed_ms']=round((time.perf_counter()-start)*1000)
  photo=OUT/(t['page_id']+'-'+n+'-second.png')
  await pg.screenshot(path=photo,timeout=7000)
  r['screenshot']='observations/'+photo.name
 except Exception as e:
  r.setdefault('seen','unconfirmed surface');r['detail']=str(e).splitlines()[0][:150]
 finally:await pg.close()
 return r
async def main():
 log=OUT/'rechecks.jsonl'
 done={(r['product'],r['page_id']) for r in map(json.loads,open(log))} if log.exists() else set()
 checks=[t for t in map(json.loads,open(OUT/'preflight.jsonl')) if t['seen'] in ['unconfirmed surface','page error'] and (t['product'],t['page_id']) not in done]
 if not checks:return
 with tempfile.TemporaryDirectory(dir=BASE.parent/'scratch')as work:
  async with async_playwright()as p:
   for name in NAMES:
    rows=[t for t in checks if t['product']==name]
    if not rows:continue
    ctx,_=await launch(p,name,Path(work))
    try:
     await asyncio.sleep(4)
     for t in rows:
      r=await inspect(ctx,name,t)
      with log.open('a')as out:print(json.dumps(r,ensure_ascii=False),file=out)
      print(r['page_id'],name,r['seen'],flush=True)
    finally:await ctx.close()
if __name__=='__main__':asyncio.run(main())
