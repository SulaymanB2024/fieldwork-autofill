"""Offline PDF handoff through the real panel. All fixtures use loopback URLs."""
import asyncio
import base64
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/attachments'))
FILE=ROOT/'bench/scale/Morgan_Testwell_Resume.pdf'
URL='http://localhost/application'
GROUP='''<div class="field-wrapper"><div role="group" aria-labelledby="title" aria-required="true" class="file-upload">
    <div id="title" class="upload-label">Resume/CV<span class="required">*</span></div>
    <div><button type="button">Attach</button><label for="resume" class="hidden">Attach</label>
    <input class="hidden" id="resume" type="file" accept=".docx,.pdf"/></div></div></div>'''
HTML='''<style>.hidden {position:absolute;width:1px;height:1px;left:-1000px}</style>
    <form><label>First name<input id="fname"></label>UPLOAD
    <label>Cover letter<input id="cover" type="file"></label>
    <button type="submit">Submit application</button></form>
    <script>
    window.events=[];window.submits=0;
    addEventListener('submit',e=>{e.preventDefault();submits++},true);
    addEventListener('change',e=>{if(e.target.type==='file')events.push(e.target.id)},true);
    </script>'''


def fixture(mode):
    group=GROUP
    if mode=='ambiguity':
        group+='<label>Resume<input id=second type=file required></label>'
    if mode=='hidden':
        group=group.replace('class="file-upload"','class="file-upload" style="display:none"')
    if mode=='mixed':
        group=group.replace('Resume/CV','Resume/CV and transcript')
    if mode=='wrongType':
        group=group.replace('.docx,.pdf','.docx')
    if mode=='existing':
        group=group.replace('Attach</button>','Attach</button><button type=button aria-label="Remove file">Remove</button>')
    if mode=='optional':
        group=group.replace('aria-required="true"','').replace('<span class="required">*</span>','')
    if mode=='remount':
        group+='''<script>fname.oninput=()=>{const e=document.querySelector('#resume');e.replaceWith(e.cloneNode())}</script>'''
    if mode=='change':
        group+='''<script>fname.oninput=()=>document.querySelector('#title').textContent='Cover Letter'</script>'''
    return HTML.replace('UPLOAD',group)


async def suite(pw,folder):
    ext=folder/'extension'
    shutil.copytree(EXT,ext)
    m=json.loads((ext/'manifest.json').read_text())
    m['host_permissions']=['http://localhost/*']
    (ext/'manifest.json').write_text(json.dumps(m))
    ctx=await pw.chromium.launch_persistent_context(str(folder/'browser'),channel='chromium',headless=True,
        ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
    checks={}
    try:
        if not ctx.service_workers:
            await ctx.wait_for_event('serviceworker',timeout=30000)
        worker=ctx.service_workers[0]
        await worker.evaluate('async s=>chrome.storage.local.set(s)',dict(
            profile={'firstName':'Morgan'},resumeName=FILE.name,resumeRevision='A',
            resume={'name':FILE.name,'data':base64.b64encode(FILE.read_bytes()).decode()}))
        ui,app=await ctx.new_page(),await ctx.new_page()
        async def route(rt):
            if rt.request.method=='GET' and rt.request.url.startswith(URL+'?'):
                return await rt.fulfill(content_type='text/html',body=fixture(rt.request.url.split('?')[1]))
            return await rt.abort()
        await app.route('**/*',route)
        await ui.set_viewport_size(dict(width=350,height=892))
        for i,k in enumerate(['normal','noFile','ambiguity','mixed','hidden','wrongType','optional','existing',
                              'change','remount','changedSavedPdf']):
            if not i:
                await app.goto(URL+'?'+k)
                await ctx.set_offline(True)
            else:
                # Keep the fixture pinned offline. Replace only its local markup.
                await app.set_content(fixture(k))
            await app.bring_to_front()
            if not i:
                await ui.goto(worker.url.rsplit('/',1)[0]+'/panel.html')
            else:
                await ui.locator('#rescan').click()
            await expect(ui.locator('[data-action=fill]')).to_be_visible()
            action=ui.locator('[data-action=fillPdf]')
            offer=k in ('normal','noFile','remount','change','changedSavedPdf')
            assert (await action.count()==1)==offer,k
            activity=await app.evaluate('()=>[window.events.length,navigator.onLine]')
            assert activity==[0,False],activity
            if offer:
                await expect(ui.locator('#withPdf')).to_contain_text(FILE.name)
                await expect(ui.locator('#withPdf')).to_contain_text('localhost')
            if k=='changedSavedPdf':
                # Same name, different revision. A stale preview does not authorize this.
                await worker.evaluate("async()=>chrome.storage.local.set({resumeRevision:'B'})")
            if offer and k!='noFile':
                await action.click()
            else:
                await ui.locator('[data-action=fill]').click()
            await expect(app.locator('#fname')).to_have_value('Morgan')
            await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled")
            got=await app.evaluate('''async()=>{
              const pick=document.querySelector('#resume')?.files[0];
              return {events:window.events,submits:window.submits,name:pick?.name||'',
                other:document.querySelector('#cover').files.length,
                sha256:!pick?null:[...new Uint8Array(await crypto.subtle.digest('SHA-256',await pick.arrayBuffer()))].map(b=>b.toString(16).padStart(2,'0')).join('')};
            }''')
            assert got['events']==(['resume'] if k=='normal' else []), (k,got)
            assert got['other']==got['submits']==0
            if k=='normal':
                assert got['sha256']==hashlib.sha256(FILE.read_bytes()).hexdigest() and got['name']==FILE.name
            else:
                assert got['sha256'] is None
            checks[k]={**got,'combinedOffered':offer}
            print('ok',k,flush=True)
        return dict(version=m['version'],browser=ctx.browser.version,offline=True,checks=checks,
                    sources={str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest()
                             for f in sorted(EXT.rglob('*')) if f.is_file()})
    except Exception:
        print('fixture',k,(await ui.locator('body').inner_text())[-840:])
        raise
    finally:
        await ctx.close()


async def main():
    expect.set_options(timeout=26000)
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as td:
            data=await suite(pw,Path(td))
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/(data['version']+'.json')).write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    asyncio.run(main())
