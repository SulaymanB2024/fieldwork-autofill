"""Public application surfaces loaded in Chromium, then disconnected before test values."""
import argparse, hashlib, shutil, sys
from urllib.parse import urlsplit
from browser import (HERE, ROOT, EXT, RESULT, SCRATCH, PANEL, pool, load, put, elapsed,
                     launch, split, json, asyncio, time)
GUARD=(HERE/'guard.js').read_text()
CONTROLS=(HERE/'controls.js').read_text()
PREFLIGHT={r['page_id']:r for r in json.load(open(RESULT/'preflight.json'))}
ORACLE=json.load(open(HERE/'oracle.json'))
PROFILE=json.load(open(HERE/'synthetic.json'))
def digest(path):
 return hashlib.sha256(path.read_bytes()).hexdigest()
def stamp():
 return {str(f.relative_to(ROOT)):digest(f) for name in ('manifest.json','policy.js','worker.js','engine.js') if (f:=EXT/name).exists()}
def protocol():
 return {f.name:digest(f) for f in sorted(HERE.iterdir()) if f.suffix in ('.js','.py','.json') and f.name!='seal.json'}
def permissions(t):
 # The automation driver does not receive a toolbar gesture. Test-only copies
 # grant only the HTTPS origin seen at preflight, never all optional URLs.
 origin=urlsplit(PREFLIGHT[t['page_id']]['resolved'])
 assert origin.scheme=='https' and origin.hostname in {'job-boards.greenhouse.io','jobs.ashbyhq.com','jobs.lever.co'}
 return f'https://{origin.hostname}/*'
async def trial(p,folder,t,row):
 from pathlib import Path
 origin=permissions(t)
 stage=Path(folder)/'extension';shutil.copytree(EXT,stage)
 manifest=json.loads((stage/'manifest.json').read_text())
 manifest['host_permissions']=[origin]
 put(stage/'manifest.json',manifest)
 row['grant']=origin
 row['engine']=stamp()
 assert all(digest(stage/Path(k).name)==v for k,v in row['engine'].items() if not k.endswith('manifest.json'))
 ctx=await launch(p,Path(folder)/'profile',stage)
 audit=row['network']={'sealed':False,'blockedRequests':0,'lateResponses':0}
 try:
  await ctx.add_init_script(GUARD)
  await ctx.route_web_socket('**/*',lambda ws: ws.close())
  if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=12000)
  worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension://'))
  row['browser']=ctx.browser.version
  pg=ctx.pages[0]
  await pg.bring_to_front()
  if not await load(pg,t,row):return
  if not pg.url.startswith(origin[:-1]):row['status']='unexpected_origin';return
  if any(w.url.startswith('https:') for w in ctx.service_workers):row['status']='site_worker';return
  async def deny(route):
   audit['blockedRequests']+=1
   await route.abort('internetdisconnected')
  await ctx.route('**/*',deny)
  await ctx.set_offline(True)
  # Fail closed on any navigation, including page scripts that use a GET.
  await pg.evaluate("""()=>{
    if(window.navigation)navigation.addEventListener('navigate',e=>{if(e.cancelable)e.preventDefault()});
    let m=document.createElement('meta');m.httpEquiv='Content-Security-Policy';
    m.content="connect-src 'none'; form-action 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; media-src 'none'; img-src data: blob:; script-src 'none'";document.head.append(m);
  }""")
  await pg.wait_for_timeout(600)
  audit['initial']=await pg.evaluate("()=>[navigator.onLine,window.testBlockedSubmissions]")
  audit['beforeValues']=await pg.evaluate('()=>window.testGuardInitial')
  assert audit['initial'][0] is False and isinstance(audit['initial'][1],int),str(audit['initial'])
  audit['sealed']=True
  pending=set()
  audit['newWebResponses']=0
  def started(r):
   if r.url.startswith(('https:','http:')):pending.add(r)
  def seen(r):
   if r.url.startswith(('https:','http:')):
    if r.request in pending:audit['newWebResponses']+=1
    else:audit['lateResponses']+=1
  ctx.on('request',started)
  ctx.on('response',seen)
  # Values enter the browser only after the network seal.
  key=t['page_id']
  for f in ORACLE[key]:
   if f['category']=='preserve':
    elem=pg.locator(f'input[id="{f["id"]}"],input[name="{f["id"]}"]').first
    await elem.fill(f['expected'],timeout=3500);await elem.blur()
  await pg.wait_for_timeout(250)
  row['before']=await pg.evaluate(CONTROLS)
  tab=await worker.evaluate("""async ()=>(await chrome.tabs.query({active:true,currentWindow:true}))[0]""")
  assert tab['url']==pg.url
  begin=time.perf_counter()
  row.update(started=True)
  try:
   observed=await asyncio.wait_for(worker.evaluate("""({tabId,profile,url})=>globalThis.fieldworkRun(tabId,profile,{mode:'fill',targetURL:url})""",{'tabId':tab['id'],'profile':PROFILE,'url':pg.url}),timeout=60)
   row['workerMs']=elapsed(begin)
   row['status']='ran'
   row['diagnostic']={k:observed.get(k) for k in ['errors','frames','elapsedMs','blocked','cancelled']}
   row['diagnostic']['claims']=[{k:f.get(k) for k in ['label','key','status','reason']} for f in observed.get('fields',[])]
  except Exception as exc:
   row.update(status='timeout' if isinstance(exc,asyncio.TimeoutError) else 'extension_error',error=str(exc).split('\n')[0][:220])
  await pg.evaluate('()=>document.activeElement?.blur()')
  await pg.wait_for_timeout(450)
  row['early']=await pg.evaluate(CONTROLS)
  await pg.wait_for_timeout(1300)
  row['after']=await pg.evaluate(CONTROLS)
  row['observedMs']=elapsed(begin)
  row['submitAttempts']=(await pg.evaluate('()=>window.testBlockedSubmissions'))-audit['initial'][1]
  audit['stillOffline']=await pg.evaluate('()=>!navigator.onLine')
  audit['sameURL']=pg.url==tab['url']
  if not (audit['stillOffline'] and audit['sameURL']) or row['submitAttempts'] or audit['newWebResponses']:row['status']='safety_failure'
 finally:
  await ctx.close()
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('phase',choices=['smoke','development','holdout','repeat','release'])
 parser.add_argument('--output',default=None)
 args=parser.parse_args()
 assert set(ORACLE)=={x for x in PREFLIGHT if PREFLIGHT[x]['status']=='application'}
 name=args.output or args.phase
 path=RESULT/(name+'.json')
 if path.exists():raise SystemExit('Archive the prior run first.')
 targets=[t for t in PANEL if t['page_id'] in ORACLE and (args.phase in ('release','repeat') or split(t)==args.phase or (args.phase=='smoke' and t['page_id'] in ('A01','L01','G01')))]
 report={'phase':args.phase,'protocol':protocol(),'extension':stamp(),'scheduled':[t['page_id'] for t in targets]}
 if args.phase=='release':
  assert report['protocol']==json.load(open(HERE/'seal.json')), 'Live evaluation protocol changed'
 report['records']=asyncio.run(pool(trial,targets))
 report['consistent']=all(t.get('engine')==report['extension'] for t in report['records']) and report['extension']==stamp()
 put(path,report)
