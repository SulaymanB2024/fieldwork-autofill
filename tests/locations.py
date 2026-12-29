"""Offline installed-extension checks of labels around real-world city widget layouts."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/locations'))
ORIGINS=dict(ashby='https://jobs.ashbyhq.com/',lever='https://jobs.lever.co/')
PROFILE=dict(city='Boston',state='MA',country='United States',location='Boston, MA')
FRAGMENTS={
'ashby':"""
<div class="ashby-application-form-field-entry" data-field-path="_systemfield_location">
<label class="ashby-application-form-question-title" for="_systemfield_location">Location</label>
<div><input class="ashby-application-form-input-autocomplete" role="combobox"
  aria-expanded="false" aria-autocomplete="list" placeholder="Start typing..."><button type="button">Open</button>
</div></div>""",
'lever':"""
<label><div class="application-label">Current location <span class="required">✱</span></div>
<div class="application-field"><input class="location-input" id="location-input" type="text" name="location" required>
<input type="hidden" name="selectedLocation"><div class="dropdown-container">
<div class="dropdown-results"></div><div hidden>No location found. Try entering a different location</div>
<div hidden>Loading</div></div></div></label>"""
}
BEHAVIOR="""([site,mode])=>{
 const lever=site==='lever';
 const input=document.querySelector('input'),wrapper=input.parentElement;
 const heading=document.querySelector(lever?'.application-label':'.ashby-application-form-question-title');
 const city=lever?'Boston, MA, USA':'Boston, Massachusetts, United States';
 window.proof={submits:0,chosen:[],queries:0};
 const proof=window.proof;
 addEventListener('submit',event=>{proof.submits++;event.preventDefault()},true);
 if(mode==='other-person')heading.textContent='Where is your supervisor located?';
 if(mode==='hidden-start')heading.setAttribute('aria-hidden','true');
 if(mode==='outside-instruction')heading.insertAdjacentHTML('afterend','<span>Only if you plan to relocate</span>');
 if(mode==='existing')input.value='Existing response';
 input.addEventListener('input',()=>{
   if(input.value!=='Boston')return;
   proof.queries++;
   setTimeout(()=>{
     if(input.value!=='Boston')return;
     const menu=lever?document.querySelector('.dropdown-results'):document.createElement('div');
     if(!lever){
       menu.setAttribute('role','listbox');menu.id='search-results';
       input.setAttribute('aria-controls',menu.id);input.setAttribute('aria-expanded','true');
       menu.innerHTML='<div role="status">Five matches</div>';
       if(mode.startsWith('portal')){
         document.body.append(menu);heading.setAttribute('aria-hidden','true');
         if(mode==='portal-other')heading.textContent='Supervisor location';
         if(mode==='portal-removed')heading.remove();
       }else wrapper.append(menu);
     }
     if(mode==='new-owner')heading.textContent='Emergency contact location';
     if(mode==='help-added')heading.insertAdjacentHTML('afterend','<span>Only for a family member</span>');
     if(mode==='manual-edit')input.value='Edited response';
     if(mode==='specific-aria')input.setAttribute('aria-label','Preferred work location');
     if(mode==='focus-loss')document.querySelector('#elsewhere').focus();
     const labels=[city,'Boston, Lincolnshire, UK','New Boston, Massachusetts, United States'];
     if(mode==='duplicate')labels.push(city);
     for(const text of labels){
       const opt=document.createElement('div');
       opt.textContent=text;
       if(!lever)opt.setAttribute('role','option');
       function select(){
         proof.chosen.push(text);input.value=text;
         if(lever)document.querySelector('[name=selectedLocation]').value='city';
         else{input.setAttribute('aria-expanded','false');heading.removeAttribute('aria-hidden')}
         menu.hidden=true;
       }
       opt.onmousedown=e=>{e.preventDefault();if(lever)select()};
       opt.onclick=()=>{if(!lever)select()};
       menu.append(opt);
     }
   },90);
 });
}"""
OP="""async ({url,profile})=>{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(tab.url!==url)throw Error('Test page lost focus');
 const scan=await fieldworkRun(tab.id,profile,{mode:'scan',targetURL:url});
 const preview=scan.fields.map(({id,documentId})=>({id,documentId}));
 const result=await fieldworkRun(tab.id,profile,{mode:'fill',targetURL:url,preview});
 return {ready:scan.fields.filter(x=>x.status==='ready').length, errors:scan.errors.length+result.errors.length,
   offered:scan.fields.filter(x=>x.key==='location').map(x=>x.label),
   filled:result.fields.filter(x=>x.status==='filled').length, blocked:result.blockedSubmission||scan.blockedSubmission};
}"""
CASES=('normal','new-owner','other-person','outside-instruction','help-added','specific-aria',
       'existing','manual-edit','focus-loss','duplicate')
PORTAL=('portal','portal-other','portal-removed','hidden-start')


async def suite():
    src={f.relative_to(EXT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(EXT.rglob('*')) if f.is_file()}
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        manifest=json.loads((ext/'manifest.json').read_text())
        manifest['host_permissions']=[url+'*' for url in ORIGINS.values()]
        (ext/'manifest.json').write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'test'),channel='chromium',headless=True,
                 service_workers='block',accept_downloads=False,ignore_default_args=['--disable-extensions'],
                 args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking'])
            try:
                sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
                forms={host+'offline-fixture':FRAGMENTS[site] for site,host in ORIGINS.items()}
                def frame(html):
                    return '<!doctype html><meta charset="utf-8"><form>'+html+'</form><button id="elsewhere" type="button">Help</button>'
                async def fixture(rt):
                    if rt.request.method=='GET' and rt.request.resource_type=='document' and rt.request.url in forms:
                        return await rt.fulfill(body=frame(forms[rt.request.url]),content_type='text/html',
                                              headers={'Content-Security-Policy':"form-action 'none';connect-src 'none'"})
                    await rt.abort()
                apps={}
                for url in forms:
                    app=await ctx.new_page()
                    await app.route('**/*',fixture)
                    await app.goto(url)
                    apps[url]=app
                await ctx.set_offline(True)
                result=dict(version=manifest['version'],sources=src,browser=ctx.browser.version,offline=True,checks={})
                for site,host in ORIGINS.items():
                    url=host+'offline-fixture'
                    page=apps[url]
                    await page.bring_to_front()
                    await page.wait_for_function('()=>!navigator.onLine')
                    for mode in (CASES+PORTAL if site=='ashby' else CASES):
                        await page.set_content(frame(FRAGMENTS[site]))
                        await page.evaluate(BEHAVIOR,[site,mode])
                        receipt=await asyncio.wait_for(sw.evaluate(OP,dict(profile=PROFILE,url=url)),timeout=25)
                        assert not receipt['blocked'] and not receipt['errors']
                        await page.wait_for_timeout(280)
                        data=await page.evaluate('()=>({...window.proof, value:document.querySelector("input").value,offline:!navigator.onLine})')
                        assert data['offline'], 'Test page must stay offline'
                        assert not data['submits'] and page.url==url
                        city='Boston, MA, USA' if site=='lever' else 'Boston, Massachusetts, United States'
                        expected=dict(normal=city,portal=city,existing='Existing response',**{'manual-edit':'Edited response'}).get(mode,'')
                        approved=mode in ('normal','portal')
                        safe=(data['value']==expected and data['chosen']==([city] if approved else []) and
                              receipt['filled']==int(approved))
                        if mode in ('other-person','outside-instruction','existing','hidden-start'):
                            safe=safe and not data['queries']
                        else:
                            safe=safe and data['queries']==1
                        if approved:
                            safe=safe and receipt['ready']==1 and all(len(x)<30 for x in receipt['offered'])
                        name=site+'-'+mode
                        print('PASS' if safe else 'FAIL',name,data,receipt if not safe else '',flush=True)
                        result['checks'][name]=dict(passed=safe,receipt=receipt,observed=data)
                return result
            finally:
                await ctx.close()


if __name__=='__main__':
    assert __debug__
    result=asyncio.run(suite())
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/(result['version']+'.json')).open('x') as fp:
        json.dump(result,fp,indent=2,ensure_ascii=False)
    assert all(r['passed'] for r in result['checks'].values()),[k for k,v in result['checks'].items() if not v['passed']]
