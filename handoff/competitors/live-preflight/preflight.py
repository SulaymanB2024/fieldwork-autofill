"""Read-only, signed-out live preflight. Never starts an autofill or enters form data."""
import asyncio,json,hashlib,shutil,re,time,tempfile,sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
BASE=Path(__file__).resolve().parent
CORPUS=BASE.parent/'autofill-corpus'
SNAPSHOTS=BASE.parent/'job-autofill'
NAMES=['Jobright','Simplify']
TARGETS=json.loads((BASE/'pages.json').read_text())
OUT=BASE/'observations'
STOP={'rate limited','unavailable'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
async def launch(p,n,folder):
 spec=next(a for a in json.loads((CORPUS/'products.json').read_text()) if a['product']==n)
 assert digest(SNAPSHOTS/(n+'.crx'))==spec['crx_sha256']
 import zipfile
 with zipfile.ZipFile(SNAPSHOTS/(n+'.crx')) as z:
  d=folder/n/'extension'
  for k in z.namelist():
   if k.startswith('_metadata/') or k.endswith('/'):continue
   assert '..' not in Path(k).parts and not k.startswith('/')
   z.extract(k,d)
 assert json.loads((d/'manifest.json').read_text())['version']==spec['version']
 ctx=await p.chromium.launch_persistent_context(str(folder/n/'profile'),channel='chromium',headless=True,ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={d}',f'--load-extension={d}'],viewport={'width':1440,'height':1040})
 if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=20000)
 assert any(q.url.startswith('chrome-extension://') for q in ctx.service_workers)
 return ctx,spec['version']
async def collect(ctx,n,version,t):
 pg=await ctx.new_page()
 rec={**t,'product':n,'version':version,'browser':ctx.browser.version,'phase':'signed_out_preflight','autofill_started':False,'entered_data':False,'submitted':False,'fill_seconds':None,'completion':None}
 try:
  await pg.bring_to_front()
  begin=time.perf_counter()
  r=await pg.goto(t['url'],wait_until='domcontentloaded',timeout=27000)
  rec.update(http_status=r.status if r else None,final_url=pg.url.split('?')[0],dom_ms=round((time.perf_counter()-begin)*1000))
  if r and r.status==429:rec['seen']='rate limited';return rec
  if not r or r.status>=400:rec['seen']='http error';return rec
  # Observe only visible applicant controls or a candidate sign-in step.
  ready=pg.locator('input[type=email]:visible,input[type="text"]:visible,input:not([type]):visible,textarea:visible')
  if t['site']=='Workday':ready=pg.get_by_role('heading',name=re.compile('^Sign In$|^Create Account$',re.I)).or_(pg.get_by_text(re.compile('current step 1 of 6 Create Account/Sign In',re.I)))
  try:
   await ready.first.wait_for(state='visible',timeout=17000)
   rec['first_surface_ms']=round((time.perf_counter()-begin)*1000)
  except Exception:rec['first_surface_ms']=None
  await pg.wait_for_timeout(3900)
  tree=await pg.locator('body').aria_snapshot(timeout=5400)
  rec['title']=(await pg.title())[:150]
  rec['observed_ms']=round((time.perf_counter()-begin)*1000)
  gate=bool(re.search('current step .*?Create Account/Sign In|heading "(?:Sign In|Create Account)"',tree,re.I))
  ctrls=[m[1] for m in re.finditer(r'^\s*- (textbox|combobox|checkbox|radio|spinbutton)(?: |$|:)',tree,re.M)]
  # Exclude sign-in content. These descriptive widget counts are not a scoring key.
  submit=bool(re.search(r'button "Submit (?:your )?application',tree,re.I))
  rec.update(seen='candidate sign-in' if gate else ('application controls' if ctrls and submit else 'unconfirmed surface'),submit_control_visible=submit,accessible_controls=None if gate else {x:ctrls.count(x)for x in sorted(set(ctrls))})
  rec['jobright_account_message']='Set Up a Jobright Account' in tree
  rec['jobright_disabled_start']='button "Start Applying" [disabled]' in tree
  rec['simplify_branded_ui']=bool(re.search('Simplify Copilot|Simplify Jobs|with Simplify|Sign in to Simplify',tree,re.I))
  rec['visible_setup_text']=[a.strip()[:210]for a in tree.splitlines() if re.search('Set Up a Jobright Account|Start Applying|Simplify Copilot|with Simplify|Sign in to Simplify|current step 1 of 6 Create Account',a,re.I)][:5]
  if not gate:
   rec['widget_labels']=[m[2]for m in re.finditer(r'^\s*- (textbox|combobox|checkbox|radio|spinbutton) "([^"]{1,240})"',tree,re.M)]
  if t['page_id'].endswith('01') or rec['seen']=='unconfirmed surface':
   photo=OUT/(t['page_id']+'-'+n+'.png')
   await pg.screenshot(path=photo,timeout=7000)
   rec['screenshot']='observations/'+photo.name
 except Exception as e:
  rec.setdefault('seen','page error');rec['observation_error']=str(e).splitlines()[0][:150]
 finally:
  await pg.close()
 return rec
async def main():
 OUT.mkdir(exist_ok=True)
 run=OUT/'preflight.jsonl'
 if run.exists():raise SystemExit('Output exists. Archive it before repeating.')
 with tempfile.TemporaryDirectory(dir=BASE.parent/'scratch') as work:
  async with async_playwright()as p:
   profiles=await asyncio.gather(*(launch(p,n,Path(work))for n in NAMES))
   await asyncio.sleep(4)
   for (ctx,_),n in zip(profiles,NAMES):
    for pg in ctx.pages:
     if pg.url.startswith('chrome-extension:'):await pg.close()
   async def sweep(ctx,n,v,rows):
    blocked=set()
    for t in rows:
     host=urlsplit(t['url']).hostname
     if host in blocked:continue
     rec=await collect(ctx,n,v,t)
     if rec['seen'] in STOP:blocked.add(host)
     with run.open('a') as f:print(json.dumps(rec,ensure_ascii=False),file=f)
     print(n,t['page_id'],rec['seen'],rec.get('jobright_disabled_start'),rec.get('simplify_branded_ui'),flush=True)
   try:await asyncio.gather(*(sweep(ctx,n,v,TARGETS[i*2:]+TARGETS[:i*2])for i,((ctx,v),n)in enumerate(zip(profiles,NAMES))))
   finally:await asyncio.gather(*(ctx.close() for ctx,v in profiles))
if __name__=='__main__':asyncio.run(main())
