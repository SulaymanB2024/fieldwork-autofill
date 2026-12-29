"""Measure one real panel Next required action on a disposable, offline application."""
import argparse
import asyncio
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

from playwright.async_api import async_playwright
from protocol import (BASELINE,CLOCK,HERE,ROOT,SCENARIOS,REPEATS,check,digest,schedule,summarize)

HOST='http://localhost'
READY="""()=>!document.querySelector('#rescan').disabled &&
          !document.querySelector('[data-action=cancel]') && !!document.querySelector('[data-action=fill]')"""
NEXT="""()=>!document.querySelector('#rescan').disabled &&
          !document.querySelector('[data-action=cancel]') && !!document.querySelector('[data-action=nextRequired]')"""
CLOCK_JS="""()=>new Promise((resolve,reject)=>{
    const status=document.querySelector('#notification');
    const button=document.querySelector('[data-action=nextRequired]');
    let invocations=0;
    const watch=new MutationObserver(()=>{
      const ms=performance.now()-start;
      const message=status.textContent;
      watch.disconnect();clearTimeout(timeout);
      resolve({invocations,ms:Math.round(ms*100)/100,text:message,
        message:/question changed|document.*changed|scan.*again/i.test(message)?'changed':
          /no more empty/i.test(message)?'empty':/^Project detail /.test(message)?'focused':'other'});
    });
    watch.observe(status,{childList:true,characterData:true,subtree:true});
    const timeout=setTimeout(()=>{watch.disconnect();reject(new Error('No guide result'))},55000);
    button.addEventListener('click',()=>invocations++,{capture:true});
    const start=performance.now();
    button.click();
})"""
PREPARE="""([prefix,change])=>{
  for(let i=0;i<prefix;i++){
    const target=document.getElementById('q'+i);
    target.value=target.tagName==='SELECT'?'n':'Manual response '+i;
    target.dispatchEvent(new Event('input',{bubbles:true}));
    target.dispatchEvent(new Event('change',{bubbles:true}));
  }
  if(change==='invalid')document.querySelector('#q4').setAttribute('aria-invalid','true');
  if(change==='label')document.querySelector('[for=q2]').textContent='Different request';
  if(change==='removed')document.querySelector('#q2').remove();
  if(change==='insert')document.querySelector('form').insertAdjacentHTML('afterbegin','<label>Extra<input id=extra required></label>');
  if(change==='edit')document.querySelector('#name').value='Edited intentionally';
  document.activeElement?.blur();
  window.readValues=()=>[...document.querySelectorAll('input,select,textarea')].map(e=>[e.id,e.value]);
  window.proof=JSON.stringify(readValues());
  window.trace={writes:0,focused:[]};
  for(const event of ['input','change'])addEventListener(event,()=>trace.writes++,true);
  addEventListener('focusin',e=>trace.focused.push(e.target.id),true);
}"""
FINISH="""()=>({...trace,active:document.activeElement?.id||'',valuesStable:JSON.stringify(readValues())===proof,
  submitSignals:window.signals,offline:!navigator.onLine})"""


def markup(count,change):
    body=['<!doctype html><meta charset="utf-8"><form><label>First name<input id="name" required></label>']
    for i in range(count):
        body.append(f'<div><label for="q{i}">Project detail {i}</label>')
        if change=='negative' and i==0:
            body.append('<select id="q0" required><option value="">Choose</option><option value="y">Yes</option>'
                        '<option value="n">No</option></select>')
        else:
            body.append(f'<textarea id="q{i}" required></textarea>')
        body.append('</div>')
    body.append('</form><script>window.signals=0;addEventListener("submit",e=>{e.preventDefault();signals++},true)</script>')
    return ''.join(body)


def stage(source,folder):
    ext=folder/'extension'
    if source.is_file():
        with ZipFile(source) as archive:
            assert all(n.startswith('extension/') and '..' not in Path(n).parts for n in archive.namelist())
            archive.extractall(folder)
    else:
        shutil.copytree(source,ext)
    files={p.relative_to(ext).as_posix():digest(p) for p in sorted(ext.rglob('*')) if p.is_file()}
    manifest=json.loads((ext/'manifest.json').read_text())
    manifest['host_permissions']=[HOST+'/*']
    (ext/'manifest.json').write_text(json.dumps(manifest))
    return ext, dict(sources=files,archive=digest(source) if source.is_file() else None,version=manifest['version'])


async def setup(pw,folder,source):
    ext,meta=stage(source,folder)
    ctx=await pw.chromium.launch_persistent_context(str(folder/'personal'),channel='chromium',
        headless=True,accept_downloads=False,service_workers='block',ignore_default_args=['--disable-extensions'],
        args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking'])
    try:
        meta['browser']=ctx.browser.version
        sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
        await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'Robin'}})")
        ui,app=await ctx.new_page(),await ctx.new_page()
        await ui.set_viewport_size(dict(width=368,height=940))
        await app.bring_to_front()
        endpoint=sw.url.rsplit('/',1)[0]+'/panel.html'
        fixtures={}
        async def respond(rt):
            r=rt.request
            if r.method=='GET' and r.resource_type=='document' and r.url in fixtures:
                await rt.fulfill(content_type='text/html',body=fixtures[r.url],
                    headers={'Content-Security-Policy':"form-action 'none';connect-src 'none'"})
            else:
                await rt.abort()
        await app.route('**/*',respond)
        await ctx.route_web_socket('**/*',lambda socket:socket.close())
        await ctx.set_offline(True)
        return ctx,meta,(endpoint,app,ui,fixtures)
    except BaseException:
        await ctx.close()
        raise


async def load_fixture(app,url):
    await app.bring_to_front()
    await app.goto(url)
    # A fresh document sometimes starts with a stale online indicator.
    # Keep all routes restricted to the authored fixture, then force the
    # offline transition before any profile or interaction takes place.
    if await app.evaluate('navigator.onLine'):
        await app.context.set_offline(False)
        await app.context.set_offline(True)
    await app.wait_for_function('()=>!navigator.onLine')


async def one(state,repeat,slug,build):
    endpoint,app,ui,fixtures=state
    _,prefix,count,change,_=next(s for s in SCENARIOS if s[0]==slug)
    await ui.goto('about:blank')
    url=HOST+'/test/'+str(repeat)+'/'+slug
    fixtures[url]=markup(count,change)
    await load_fixture(app,url)
    await ui.goto(endpoint)
    await ui.wait_for_function(READY,polling=25)
    await ui.evaluate("()=>document.querySelector('[data-action=fill]').click()")
    await ui.wait_for_function(NEXT,polling=25)
    assert await app.locator('#name').input_value()=='Robin'
    required=await app.locator('textarea:required,select:required').count()
    assert required==count and not await app.evaluate("()=>[...document.querySelectorAll('textarea,select')].some(e=>e.value)")
    await app.evaluate(PREPARE,[prefix,change])
    result=await ui.evaluate(CLOCK_JS)
    await app.wait_for_timeout(180)
    result.update(await app.evaluate(FINISH))
    assert app.url==url and ui.url==endpoint
    result.update(case=slug,build=build,prefix=prefix,required=required)
    result['passed']=check(result)
    print(repeat,slug,build,result['message'],result['ms'],result['passed'],flush=True)
    return result


async def run(src,candidate,repeats,out):
    if not __debug__:
        raise ValueError('Assertions required')
    assert not out.exists()
    with tempfile.TemporaryDirectory() as tmp:
        async with async_playwright() as pw:
            sessions=[]
            data=dict(runner=digest(Path(__file__)),rubric=digest(HERE/'protocol.py'),offline=True,
                      clock=CLOCK,repeats=repeats,builds=[],pairs=[])
            try:
                for b,source in enumerate([src,candidate]):
                    path=Path(tmp)/str(b)
                    path.mkdir()
                    ctx,metadata,state=await setup(pw,path,source)
                    sessions.append((ctx,state))
                    data['builds'].append(metadata)
                for i,slug,order in schedule(repeats):
                    rows=[await one(sessions[b][1],i,slug,b) for b in order]
                    data['pairs'].append(dict(repeat=i,case=slug,order=order,rows=rows))
                data['summary']=summarize(data)
                out.parent.mkdir(parents=True,exist_ok=True)
                with out.open('x') as stream:
                    json.dump(data,stream,indent=2,sort_keys=True,allow_nan=False)
                    stream.write('\n')
            finally:
                for ctx,_ in sessions:
                    await ctx.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,default=ROOT/'extension')
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--pilot',action='store_true')
    args=parser.parse_args()
    old=ROOT/'versions'/(BASELINE+'.zip')
    asyncio.run(run(old,args.candidate.resolve(),2 if args.pilot else REPEATS,args.out))
