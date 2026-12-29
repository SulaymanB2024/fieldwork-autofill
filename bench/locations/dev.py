"""One city field, old public development pages only. No application steps or file activity."""
import argparse
import asyncio
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'bench/scale'))
from run import (OPTIONS,GRANTS,GUARD,PROBE,SCRATCH,read,dump,load,trusted,lookup,digest_file,utc,
                 async_playwright)
ALLOWED={'FA004':'Ashby','FL002':'Lever','FL003':'Lever','FG002':'Greenhouse'}
CASES={r['page_id']:r for r in read(ROOT/'bench/fresh/sample.json') if r['page_id'] in ALLOWED}
assert {k:r['site'] for k,r in CASES.items()}==ALLOWED
CITY=dict(city='Boston',state='MA',country='United States',location='Boston, MA')
FILL=r"""async ({url,profile})=>{
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  if(!tab||tab.url!==url)throw Error('Inactive');
  const run=globalThis.fieldworkRun;
  const view=await run(tab.id,profile,{mode:'scan',targetURL:url});
  const candidates=view.fields.filter(f=>f.frameId===0&&['location','city'].includes(f.key)&&
     f.status==='ready'&&/^(current )?(location|city)\b/i.test(f.label));
  if(view.errors.length||view.cancelled||view.blockedSubmission||candidates.length!==1){
    const seen=view.fields.filter(f=>/^(current )?(location|city)\b/i.test(f.label))
       .map(f=>({top:f.frameId===0,status:f.status,keyIsCity:['city','location'].includes(f.key),
                containsMenu:/no location found|loading|searching/i.test(f.label)}));
    return {targets:candidates.length,skipped:true,seen};
  }
  const {id,documentId}=candidates[0];
  const result=await run(tab.id,profile,{mode:'fill',targetURL:url,preview:[{id,documentId}]});
  const entry=result.fields.find(x=>x.id===id&&x.documentId===documentId);
  const [probe]=await chrome.scripting.executeScript({target:{tabId:tab.id,documentIds:[documentId]},
    func:()=>globalThis.locationChecks||[]});
  return {targets:1,skipped:false,claimed:entry?.status||'missing',trace:probe.result,
    otherWrites:result.fields.filter(x=>x.status==='filled'&&(x.id!==id||x.documentId!==documentId)).length,
    errors:result.errors.length,cancelled:result.cancelled,blocked:result.blockedSubmission};
}"""
WITNESS="""()=>{
  const inputs=document.querySelectorAll('.ashby-application-form-input-autocomplete,#location-input.location-input,#candidate-location');
  const visible=[...inputs].filter(e=>e.getClientRects().length);
  const e=visible[0];
  const place=e?.matches('#candidate-location')?
     e.closest('.select__control')?.querySelector('.select__single-value')?.textContent:e?.value;
  const selected=/^Boston, (MA|Massachusetts), (USA|US|United States(?: of America)?)$/.test(place?.trim()||'');
  return {unique:visible.length===1,selected,valid:!!e&&e.validity.valid&&e.getAttribute('aria-invalid')!=='true',
          expanded:e?.getAttribute('aria-expanded')==='true',events:window.witnessedLocations.map(e=>e[0]),
          signals:window.testBlockedSubmissions};
}"""


def stage(source,root,trace):
    ext=root/'extension'
    if source.is_dir():
        shutil.copytree(source,ext)
    else:
        with ZipFile(source) as z:
            assert all(n.startswith('extension/') and '..' not in Path(n).parts for n in z.namelist())
            z.extractall(root)
    files={p.relative_to(ext).as_posix():digest_file(p) for p in sorted(ext.rglob('*')) if p.is_file()}
    manifest=read(ext/'manifest.json')
    manifest['host_permissions']=GRANTS
    (ext/'manifest.json').write_text(json.dumps(manifest))
    if trace:
        # Diagnostic copy only. Record which prompt properties changed, never their contents.
        code=ext/'engine.js'
        point='function sameQuestion(f){\n  const live=describe(f.e,f.peers);'
        original=code.read_text()
        assert original.count(point)==1
        code.write_text(original.replace(point,point+"""
  if(FWGeo.handles(f))(globalThis.locationChecks??=[]).push({
    expanded:f.e.getAttribute('aria-expanded')==='true',
    n:f.e.getRootNode().getElementById(f.e.getAttribute('aria-controls'))?.querySelectorAll('[role=option]').length,
    promptInMenu:!!live.label&&/Boston|loading|searching|results found/i.test(live.label),
    changed:['key','semantic','kind','policy','section','group'].filter(k=>live[k]!==f[k])
  });"""))
    return ext,dict(version=manifest['version'],sources=files,instrumented=trace)


async def trial(pw,ext,root,case):
    page=CASES[case]
    ctx=await pw.chromium.launch_persistent_context(str(root/'profile'),channel='chromium',headless=True,
            viewport={'width':1440,'height':1040},accept_downloads=False,service_workers='block',
            ignore_default_args=['--disable-extensions'],
            args=OPTIONS+[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    phase='blank'
    permitted=set()
    limited=False
    record=dict(page_id=case,site=page['site'],started=utc(),browser=ctx.browser.version,lookups=[],startedFill=False)

    async def route(rt):
        req=rt.request
        if phase=='blank' and not limited:
            if req.resource_type=='document' and (req.method!='GET' or not trusted(req.url)):
                return await rt.abort()
            if req.resource_type in ('image','media','font'):
                return await rt.abort()
            return await rt.continue_()
        if phase=='city' and not limited and len(permitted)<2 and await lookup(req)=='city':
            if phase=='city' and not limited and len(permitted)<2:
                permitted.add(req)
                return await rt.continue_()
        await rt.abort()

    def response(res):
        nonlocal limited
        if res.request in permitted:
            record['lookups'].append(res.status)
        if res.status==429:
            limited=True

    try:
        ctx.on('response',response)
        await ctx.add_init_script(GUARD)
        await ctx.route_web_socket('**/*',lambda socket:socket.close())
        await ctx.route('**/*',route)
        if not ctx.service_workers:
            await ctx.wait_for_event('serviceworker',timeout=18000)
        worker=next(w for w in ctx.service_workers if w.url.startswith('chrome-extension://'))
        pg=ctx.pages[0]
        await pg.bring_to_front()
        record['status']=await load(pg,page,{})
        phase='city'
        if limited or record['status']!='application' or pg.url!=page['url'] or len(ctx.pages)!=1:
            record['status']='not_available'
            return record
        initial=await pg.evaluate(PROBE)
        await pg.wait_for_timeout(250)
        if initial or await pg.evaluate('()=>window.testBlockedSubmissions') or pg.url!=page['url'] or limited:
            record['status']='precondition'
            return record
        record['startedFill']=True
        record['probe']=await asyncio.wait_for(worker.evaluate(FILL,dict(url=pg.url,profile=CITY)),timeout=28)
        phase='sealed'
        await ctx.set_offline(True)
        record['observations']=[]
        for wait in (450,1300):
            await pg.wait_for_timeout(wait)
            record['observations'].append(await pg.evaluate(WITNESS))
        assert pg.url==page['url'] and len(ctx.pages)==1 and not await pg.evaluate('navigator.onLine')
        assert not record['probe'].get('otherWrites') and not any(x['signals'] for x in record['observations'])
        record['status']='observed'
        return record
    finally:
        phase='sealed'
        record.update(limited=limited,allowed=len(permitted),finished=utc())
        await ctx.set_offline(True)
        await ctx.close()


async def main(args):
    if not __debug__ or args.out.exists():
        raise ValueError('Use assertions and a new output file')
    SCRATCH.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        root=Path(tmp)
        ext,meta=stage(args.source,root,args.trace)
        async with async_playwright() as pw:
            record=await trial(pw,ext,root,args.case)
        dump(args.out,record|meta|dict(script=digest_file(Path(__file__))))
        print(json.dumps(record))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=sorted(ALLOWED))
    parser.add_argument('--source',type=Path,default=ROOT/'extension')
    parser.add_argument('--trace',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    asyncio.run(main(parser.parse_args()))
