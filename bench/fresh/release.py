"""Isolated production extension trials. No answers or scores reach the worker."""
import argparse,os,asyncio,hashlib,time,json,tempfile,zipfile,shutil,sys
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
from playwright.async_api import async_playwright
from discover import PANEL,INV,GUARD,ROOT,HERE,KEEP,OUT,load
from expanded_gate import allow_region_lookup as allow_city
from geo_gate import ORIGINS
sys.path.insert(0,str(HERE.parent/'edu'))
from edu_gate import ORIGINS as EDU_ORIGINS,allow_education
ORIGINS=ORIGINS+EDU_ORIGINS
PROFILE=json.loads((HERE/'profile.json').read_text())
SCRATCH=Path(os.environ.get('FIELDWORK_TEMP',ROOT/'.runtime/fresh-run'))
OBSERVE=r"""() => {
  if(!navigator.onLine || typeof window.testBlockedSubmissions!=='number') throw Error('Guard missing');
  if(window.navigation)navigation.addEventListener('navigate',e=>{if(e.cancelable)e.preventDefault()});
  const c=document.createElement('meta');c.httpEquiv='Content-Security-Policy';
  c.content="connect-src ORIGINS;form-action 'none';img-src data: blob:;frame-src 'none';worker-src 'none';object-src 'none';media-src 'none';script-src 'none';font-src 'none'";
  document.head.append(c);
  const events=[];
  for(const name of ['mousedown','click']) document.addEventListener(name,e=>{
    const o=e.target.closest?.('[role=option],.dropdown-results > *,.dropdown-location');
    if(!o||!o.getClientRects().length)return;
    const text=(o.innerText||'').replace(/\s+/g,' ').trim();
    if(/\bboston\b/i.test(text))events.push([e.type,text.slice(0,120)]);
  },true);
  Object.defineProperty(window,'witnessedLocations',{get:()=>events.slice()});
  return window.testBlockedSubmissions;
}""".replace('ORIGINS',' '.join(ORIGINS))
EXEC="""async ({url,profile})=>{
 const tab=(await chrome.tabs.query({active:true,currentWindow:true}))[0];
 if(!tab||tab.url!==url)throw Error('Inactive tab');
 const start=performance.now();
 const r=await globalThis.fieldworkRun(tab.id,profile,{mode:'fill',targetURL:url});
 return {engineMs:Math.round(performance.now()-start),stages:r.timing||[],errors:r.errors?.length||0,
  cancelled:!!r.cancelled,claims:r.fields.map(f=>[f.label.slice(0,150),f.key,f.status,f.reason])};
}"""
def sha(v):return hashlib.sha256(v).hexdigest()
def dump(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('x') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'));f.write('\n')
def stamp(directory):return {str(f.relative_to(directory)):sha(f.read_bytes()) for f in sorted(directory.rglob('*')) if f.is_file()}
def protocol():
 return {k:sha((HERE/k).read_bytes()) for k in ('release.py','expanded_gate.py','../edu/edu_gate.py','localized-key.json','oracle.json','inventory.js','discover.py','sample.json','profile.json','geo_gate.py','../live/guard.js','score.py')}
def baseline_ids():
 return [r['page_id'] for p in ('Ashby','Greenhouse','Lever') for r in sorted((t for t in PANEL if t['site']==p),key=lambda x:sha(('baseline-2027-'+x['page_id']).encode()))[:8]]
def clock(start):return round((time.perf_counter()-start)*1000)
def plain(values):
 return [{k:v for k,v in r.items() if k not in ('choices','options','id')} for r in values]
async def trial(p,folder,ext,t,r):
 manifest=json.loads((ext/'manifest.json').read_text())
 ctx=await p.chromium.launch_persistent_context(str(folder/'profile'),channel='chromium',headless=True,
       viewport={'width':1440,'height':1040},accept_downloads=False,service_workers='block',
       ignore_default_args=['--disable-extensions'],args=['--disable-background-networking','--disable-sync','--disable-background-timer-throttling','--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding',
       '--disable-quic','--no-first-run','--disable-features=BackForwardCache','--disable-breakpad',
       f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
 sealed=False
 audit=r['audit']={'sealed':False,'blocked':0,'city':[],'initialSubmitEvents':0}
 allowed=set()
 education=set()
 audit['education']=[]
 def response(event):
  if event.request in education:
   audit['education'].append(dict(host=urlsplit(event.url).hostname,status=event.status))
  if event.request in allowed:
   audit['city'].append(dict(host=urlsplit(event.url).hostname,status=event.status))
 async def route(rt):
  req=rt.request
  if len(allowed)<6 and await allow_city(req):
   allowed.add(req)
   return await rt.continue_()
  if len(education)<8 and await allow_education(req):
   education.add(req)
   return await rt.continue_()
  audit['blocked']+=1
  return await rt.abort()
 try:
  ctx.on('response',response)
  await ctx.add_init_script(GUARD)
  await ctx.route_web_socket('**/*',lambda ws:ws.close())
  if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=18000)
  worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension://'))
  pg=ctx.pages[0];await pg.bring_to_front()
  r['browser']=ctx.browser.version
  r['status']=await load(pg,t,r);r.pop('fields',None)
  if r['status']=='unconfirmed' and urlsplit(pg.url).hostname in KEEP:
   try:
    await pg.locator('input[type=email]:visible,input[type=text]:visible,input:not([type]):visible').first.wait_for(timeout=15000)
    await pg.wait_for_timeout(1100)
    r['submitVisible']=await pg.evaluate("""()=>[...document.querySelectorAll('button,[type=submit],[role=button]')].some(e=>e.getClientRects().length>0 && /submit (?:your |my )?application|submit now|^submit$|^envoyer ma candidature$/i.test((e.innerText||e.value||'').trim()))""")
    if r['submitVisible'] and len(await pg.evaluate(INV))>=3:r['status']='application'
   except Exception:pass
  if r['status']!='application':return
  starturl=pg.url
  if urlsplit(starturl).hostname not in KEEP or not starturl.startswith('https://'):raise ValueError('BadOrigin')
  if any(w.url.startswith('http') for w in ctx.service_workers):raise ValueError('SiteWorker')
  sealed=True
  await ctx.route('**/*',route)
  audit['initialSubmitEvents']=await pg.evaluate(OBSERVE)
  audit['sealed']=True
  await pg.wait_for_timeout(250)
  r['before']=plain(await pg.evaluate(INV))
  start=time.perf_counter();r['started']=True
  r['diagnostic']=await asyncio.wait_for(worker.evaluate(EXEC,dict(url=starturl,profile=PROFILE)),timeout=30)
  r['workerMs']=clock(start)
  await pg.evaluate('()=>document.activeElement?.blur()')
  await pg.wait_for_timeout(450)
  r['early']=plain(await pg.evaluate(INV))
  await pg.wait_for_timeout(1300)
  r['after']=plain(await pg.evaluate(INV))
  r['observedMs']=clock(start)
  audit['eventTypes']=await pg.evaluate("()=>window.testGuardInitial")
  audit['allowedCities']=len(allowed)
  audit['allowedEducation']=len(education)
  audit['cityEvents']=await pg.evaluate('()=>window.witnessedLocations')
  audit['samePage']=pg.url==starturl and len(ctx.pages)==1
  audit['attempts']=(await pg.evaluate('()=>window.testBlockedSubmissions'))-audit['initialSubmitEvents']
  r['status']='ran' if audit['samePage'] and audit['attempts']==0 and not r['diagnostic']['errors'] and not r['diagnostic']['cancelled'] else 'invalid_run'
 finally:
  sealed=True
  try:await ctx.set_offline(True)
  finally:await ctx.close()
async def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('name');ap.add_argument('--baseline',action='store_true');ap.add_argument('--jobs',type=int,default=2)
 ap.add_argument('--lane',choices=['a','b','both'],default='both')
 args=ap.parse_args()
 assert 1<=args.jobs<=5
 pre={r['page_id']:r for p in ['preflight-resolved.json','localized.json'] for r in json.loads((OUT/p).read_text())}
 oracle={k:v for p in ['oracle.json','localized-key.json'] for k,v in json.loads((HERE/p).read_text()).items()}
 assert set(oracle)>={k for k,v in pre.items() if v['status']=='application'}
 base=baseline_ids()
 rows=[r for r in PANEL if r['page_id'] in pre and pre[r['page_id']]['status']=='application' and (not args.baseline or r['page_id'] in base)]
 if args.lane!='both':rows=rows[0 if args.lane=='a' else 1::2]
 target=OUT/args.name
 SCRATCH.mkdir(parents=True,exist_ok=True)
 sem=asyncio.Semaphore(args.jobs);per={site:asyncio.Semaphore(2) for site in ('Greenhouse','Lever','Ashby')}
 stop=set()
 with tempfile.TemporaryDirectory(dir=SCRATCH) as td:
  root=Path(td);ext=root/'extension'
  if args.baseline:
   with zipfile.ZipFile(ROOT/'versions/0.1.1.zip') as z:z.extractall(root)
  else:shutil.copytree(ROOT/'extension',ext)
  source=stamp(ext);path=ext/'manifest.json'
  manifest=json.loads(path.read_text())
  manifest['host_permissions']=['https://'+host+'/*' for host in sorted(KEEP)]
  path.write_text(json.dumps(manifest))
  lock={'source':source,'protocol':protocol(),'version':manifest['version'],'experiment':'full-128','baseline_ids':base,'grants':manifest['host_permissions']}
  if (target/'lock.json').exists():assert json.loads((target/'lock.json').read_text())==lock
  else:dump(target/'lock.json',lock)
  async with async_playwright() as pw:
   async def one(t):
    key=t['page_id'];site=t['site'];out=target/(key+'.json')
    if out.exists():return
    r=dict(page_id=key,site=site,employer=t['employer'],status='not_started',oracle_sha256=sha(json.dumps(oracle[key],sort_keys=True).encode()))
    async with per[site],sem:
     if site in stop:r['status']='rate_limit_deferred'
     else:
      try:
       with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as session:
        await asyncio.wait_for(trial(pw,Path(session),ext,t,r),timeout=93)
      except Exception as e:
       r.update(status='error',error=type(e).__name__)
      if r.get('http')==429:stop.add(site)
     r.pop('fields',None)
     dump(out,r)
     print(key,r['status'],r.get('workerMs'),r.get('error',''),flush=True)
   await asyncio.gather(*(one(t) for t in rows))
  assert protocol()==lock['protocol']
if __name__=='__main__':asyncio.run(main())
