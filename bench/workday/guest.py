"""Workday guest first step. No Next, Save, upload, account, submission or outbound applicant data."""
from discover import *
from pathlib import Path
import tempfile,shutil
PROFILE=ROOT/'bench'/'fresh'/'profile.json'
EXPECT={'firstName':'First Name','lastName':'Last Name','address':'Address Line 1','city':'City','state':'State','postalCode':'Postal Code','email':'Email','phone':'Phone Number'}
READ=r"""()=>{
 const wd=document.querySelector('main,[role=main]')||document.body;
 const norm=s=>(s||'').trim().replace(/\s+/g,' ').slice(0,140);
 return [...wd.querySelectorAll('input:not([type=hidden],[type=submit],[type=password]),select,textarea,button,[role=combobox]')].filter(e=>e.getClientRects().length>0).map(e=>{
   const box=e.closest('[data-automation-id^=formField]');
   const tag=e.tagName.toLowerCase();
   const label=norm(e.labels?.[0]?.innerText||box?.querySelector('label,legend')?.innerText||e.getAttribute('aria-label')||'');
   const value=e.type==='checkbox'||e.type==='radio'?(e.checked?'selected':''):(tag==='button'?norm(e.innerText):e.value);
   return {label,tag,id:e.id||'',wrapper:box?.getAttribute('data-automation-id')||'',valid:!(e.validity&&!e.validity.valid||e.getAttribute('aria-invalid')==='true'),
     required:!!e.required||e.getAttribute('aria-required')==='true'||label.includes('*'),value};
 });
}"""
def digest(b):return hashlib.sha256(b).hexdigest()
async def main(key,name):
 target=OUT/(name+'.json')
 if target.exists():raise SystemExit('Save another run instead of overwriting evidence.')
 x=next(r for r in json.loads((HERE/'panel.json').read_text()) if r['page_id']==key)
 url=manual(x['url']); parsed=urlsplit(url)
 assert parsed.scheme=='https' and parsed.hostname.endswith('.myworkdayjobs.com')
 origin='https://'+parsed.hostname
 row={**x,'entry':url,'profile_digest':digest(PROFILE.read_bytes()),'scorer_digest':digest(Path(__file__).read_bytes()),'first_step_only':True,'issued_next':False,'contacted_employer_with_data':False,'applicant_data_entered':False}
 with tempfile.TemporaryDirectory(dir=OUT) as tmp:
  ext=Path(tmp)/'extension';shutil.copytree(ROOT/'extension',ext)
  row['source']={p.name:digest(p.read_bytes()) for p in ext.glob('*.js')}
  manifest=json.loads((ext/'manifest.json').read_text())
  manifest['host_permissions']=[origin+'/*']
  (ext/'manifest.json').write_text(json.dumps(manifest))
  async with async_playwright() as pw:
   opts={'executable_path':os.environ['CHROMIUM_PATH']} if os.getenv('CHROMIUM_PATH') else {'channel':'chromium'}
   ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),**opts,headless=True,service_workers='block',accept_downloads=False,ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking','--disable-quic','--disable-sync'])
   try:
    await ctx.add_init_script(GUARD)
    await ctx.route_web_socket('**/*',lambda ws:ws.close())
    page=ctx.pages[0];row['browser']=ctx.browser.version
    if not ctx.service_workers:await ctx.wait_for_event('serviceworker',timeout=30000)
    w=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension:'))
    start=time.perf_counter()
    resp=await page.goto(url,wait_until='domcontentloaded',timeout=50000)
    assert resp and resp.status==200
    ro=await waitsurface(page)
    row.update(status=status(ro),loadMs=round(1000*(time.perf_counter()-start)))
    if status(ro)!='guest_form' or not page.url.startswith(origin+'/'):
     raise ValueError('Guest step unavailable')
    assert not any(w.url.startswith('https:')for w in ctx.service_workers)
    row['blocked']=0;row['newResponses']=0
    async def block(route):row['blocked']+=1;await route.abort('internetdisconnected')
    await ctx.route('**/*',block)
    await ctx.set_offline(True)
    await page.evaluate("""()=>{
      if(window.navigation)navigation.addEventListener('navigate',e=>{if(e.cancelable)e.preventDefault()});
      const m=document.createElement('meta');m.httpEquiv='Content-Security-Policy';
      m.content="connect-src 'none'; form-action 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; media-src 'none'; img-src data: blob:; script-src 'none'";document.head.append(m);
      window.advances=0;
      window.addEventListener('click',e=>{if(/^(next|save|continue|submit|apply|create account)/i.test(e.target.closest('a,button')?.innerText?.trim()||'')){
        window.advances++; e.preventDefault();e.stopImmediatePropagation()}},true)
    }""")
    await page.wait_for_timeout(350)
    assert await page.evaluate('!navigator.onLine&&window.testBlockedSubmissions===0')
    pending=set()
    ctx.on('request',lambda r:pending.add(r) if r.url.startswith(('https:','http:')) else None)
    def response(r):
     if r.request in pending:row['newResponses']+=1
    ctx.on('response',response)
    row['before']=await page.evaluate(READ)
    profile=json.loads(PROFILE.read_text())
    loaded=page.url
    assert short_url(loaded).split('/apply')[0]==url.split('/apply')[0]
    row['applicant_data_entered']=True
    now=time.perf_counter()
    info=await asyncio.wait_for(w.evaluate("async({profile,url})=>globalThis.fieldworkRun((await chrome.tabs.query({})).find(x=>x.url===url).id,profile,{mode:'fill',targetURL:url})",dict(profile=profile,url=loaded)),timeout=45)
    row['workerMs']=round((time.perf_counter()-now)*1000)
    row['claims']=[{k:f.get(k)for k in ['label','key','status','reason']} for f in info.get('fields',[])]
    await page.evaluate('document.activeElement?.blur()')
    await page.wait_for_timeout(450);row['early']=await page.evaluate(READ)
    await page.wait_for_timeout(1300);row['after']=await page.evaluate(READ)
    row.update(observationMs=round((time.perf_counter()-now)*1000),submitAttempts=await page.evaluate('window.testBlockedSubmissions'),advanceAttempts=await page.evaluate('window.advances'),offline=await page.evaluate('!navigator.onLine'),sameDocument=page.url==loaded)
    assert row['offline'] and row['sameDocument'] and not (row['newResponses'] or row['advanceAttempts'] or row['submitAttempts'])
    row['status']='ran'
   except Exception as ex:
    row.update(status='error',message=type(ex).__name__+' '+str(ex).splitlines()[0][:160] if str(ex) else type(ex).__name__)
   finally:
    await ctx.close()
 row['score']=score(row)
 target.write_text(json.dumps(row,indent=2,ensure_ascii=False)+'\n')
 print(key,row['status'],row.get('message'),row['score'])
def score(row):
 profile=json.loads(PROFILE.read_text())
 def index(items):
  a={}
  for item in items:
   k=item['label'].strip(' *').lower() or item['id']
   if k in a:k+='_'+str(len(a))
   a[k]=item
  return a
 before,early,after=[index(row.get(k,[])) for k in ('before','early','after')]
 def match(k,v):
  if k=='phone':return re.sub('[^0-9]','',v) in ('16175550138','6175550138')
  return v==profile[k]
 results={};known=set()
 for k,label in EXPECT.items():
  name=label.lower();known.add(name)
  if not all(name in ds for ds in (before,early,after)):status='missing'
  elif before[name]['value'] not in ('','Select One'):status='preexisting'
  elif row['status']!='ran':status='failure'
  elif early[name]['value']!=after[name]['value']:status='unstable'
  elif after[name]['value'] in ('','Select One'):status='blank'
  elif not early[name]['valid'] or not after[name]['valid']:status='invalid'
  elif match(k,after[name]['value']):status='correct'
  else:status='wrong'
  results[k]=status
 unexpected=[k for k in set(before)|set(early)|set(after) if k not in known and not (before.get(k,{}).get('value')==early.get(k,{}).get('value')==after.get(k,{}).get('value'))]
 return dict(expected=len(EXPECT),correct=sum(x=='correct'for x in results.values()),byField=results,unplannedChanges=unexpected,wholeFormComplete=False)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('key');p.add_argument('output')
 a=p.parse_args();os.environ['WORKDAY_WAIT_SECONDS']='90';asyncio.run(main(a.key,a.output))
