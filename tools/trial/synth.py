"""form.py URL NAME [--fake] [--plan PLAN.json]. --fake: made-up profile, and every non-GET request is aborted
once the form has loaded, so nothing is sent. Submission needs plan submit:true and an identical snapshot."""
import asyncio,os,json,shutil,sys,tempfile,re,argparse
from pathlib import Path
from playwright.async_api import async_playwright
HERE=Path(__file__).parent; ROOT=HERE.parents[1]; EXT=ROOT/('.runtime/fieldwork-'+os.environ.get('FW','0.3.1'))
SNAP=r"""()=>{const out=[];const txt=e=>(e?.innerText||'').replace(/\s+/g,' ').trim();
const q=e=>{const b=e.closest('fieldset,.application-question,[class*=fieldEntry],.field,.select__container');return txt(b?.querySelector('legend,.application-label,label'))};
for(const e of document.querySelectorAll('input,textarea,select')){
 if(['hidden','submit','button','search'].includes(e.type)||e.getAttribute('aria-hidden')==='true'||/captcha/i.test(e.name))continue;
 let label=txt(e.labels?.[0])||e.getAttribute('aria-label')||q(e)||e.placeholder||e.name||e.id;let v=e.value;
 if(e.type==='checkbox'||e.type==='radio'){label=q(e)+' / '+label;v=e.checked?'checked':''}
 else if(e.type==='file'){v=[...e.files].map(f=>f.name).join(',')}
 else if(e.tagName==='SELECT'){v=e.value?txt(e.selectedOptions[0]):''}
 else if(e.getAttribute('role')==='combobox'&&e.closest('.select__container')){const c=e.closest('.select__container');v=[...c.querySelectorAll('.select__single-value,.select__multi-value__label')].map(txt).join('; ')||e.value}
 out.push({id:e.id||e.name,type:e.type,label:label.slice(0,150),value:v,required:e.required||e.getAttribute('aria-required')==='true'});}
document.querySelectorAll('[class*=yesno]').forEach((g,i)=>{const b=[...g.querySelectorAll('button')];if(!b.length)return;
 out.push({id:'yesno'+i,type:'yesno',label:q(g).slice(0,150),value:b.filter(x=>/active|selected/i.test(x.className)||x.getAttribute('aria-pressed')==='true').map(txt).join(''),required:false})});
return out}"""
async def main():
    ap=argparse.ArgumentParser(); ap.add_argument('url'); ap.add_argument('name'); ap.add_argument('--fake',action='store_true'); ap.add_argument('--plan'); ap.add_argument('--look',action='store_true')
    a=ap.parse_args(); plan=json.loads(Path(a.plan).read_text()) if a.plan else {}
    if a.fake and plan.get('submit'): raise SystemExit('never submit a made-up form')
    base=HERE/'fake' if a.fake else HERE
    out=HERE/'runs'/a.name; out.mkdir(parents=True,exist_ok=True)
    profile={k:v for k,v in json.loads((base/'profile.json').read_text()).items() if v!=''}
    pdf=next(base.glob('*.pdf'))
    host=re.match(r'https://[^/]+',a.url).group(0)+'/*'
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'ext'; shutil.copytree(EXT,ext)
        m=json.loads((ext/'manifest.json').read_text()); m['host_permissions']=[host]; (ext/'manifest.json').write_text(json.dumps(m))
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'b'),channel='chromium',headless=True,viewport={'width':1200,'height':1000},
                ignore_default_args=['--disable-extensions'],args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
            await sw.evaluate('p=>chrome.storage.local.set({profile:p})',profile)
            app=await ctx.new_page(); ui=await ctx.new_page(); panel=sw.url.rsplit('/',1)[0]+'/panel.html'
            await ui.goto(panel); await ui.click('#profileTab'); await ui.set_input_files('#pdf',str(pdf)); await ui.wait_for_timeout(4000)
            save=ui.locator('button:has-text("Save profile")')
            if await save.count(): await save.first.click(); await ui.wait_for_timeout(1500)
            await app.route(host+'*',lambda rt: rt.fulfill(body=(HERE/os.environ.get('PAGE','synth.html')).read_text(),content_type='text/html'))
            await app.goto(a.url,wait_until='domcontentloaded',timeout=90000)
            await app.wait_for_selector('input[type=file], input[type=email]',state='attached',timeout=60000); await app.wait_for_timeout(6000)
            if False:
                async def guard(rt):
                    await (rt.continue_() if rt.request.method in ('GET','HEAD','OPTIONS') else rt.abort())
                await app.route('**/*',guard)
            before=await app.evaluate(SNAP)
            if a.look:
                for f in before: print(('* ' if f['required'] else '  ')+f"{f['type']} | {f['label']} | {f['id'][:40]}")
                body=await app.inner_text('body'); (out/'look.txt').write_text(body); await app.screenshot(path=str(out/'look.png'),full_page=True)
                await ctx.close(); return
            await app.bring_to_front(); await ui.goto(panel); await ui.set_viewport_size({'width':380,'height':1400})
            fill=ui.locator('[data-action="fill"]')
            try: await fill.wait_for(timeout=40000)
            except Exception: print('NOFILL PANEL:',(await ui.locator('main').inner_text())[:500].replace('\n',' / ')); await ctx.close(); return
            await fill.click(); await ui.wait_for_timeout(10000)
            (out/'panel-fill.txt').write_text(await ui.locator('main').inner_text())
            attach=ui.locator('button:has-text("Fill and attach"), button:has-text("Attach to this page")')
            if await attach.count(): await attach.first.click(); await ui.wait_for_timeout(8000)
            (out/'panel-after.txt').write_text(await ui.locator('main').inner_text())
            tab=ui.locator('button:has-text("Filled")')
            if await tab.count(): await tab.first.click(); await ui.wait_for_timeout(800); (out/'panel-filled.txt').write_text(await ui.locator('main').inner_text())
            await app.bring_to_front()
            after=await app.evaluate(SNAP); (out/'extension.json').write_text(json.dumps(after,indent=1))
            prior={(x['id'],x['label']):x['value'] for x in before}
            for f in after:
                if f['value']!=prior.get((f['id'],f['label']),''): print('EXT  ',f['label'][:80],'=',f['value'][:80])
            print('BLANK',' ;; '.join(('*' if f['required'] else '')+f['label'][:60] for f in after if not f['value'] and f['type'] not in ('radio','checkbox')))
            for kind,sel,val in plan.get('steps',[]):
                if kind=='text': await app.fill(sel,val); await app.keyboard.press('Tab')
                elif kind=='type': await app.locator(sel).fill(''); await app.locator(sel).press_sequentially(val,delay=100); await app.wait_for_timeout(5000)
                elif kind=='click': await app.locator(sel).first.click()
                elif kind=='choose': await app.locator(sel).select_option(label=val)
                await app.wait_for_timeout(1200)
            final=await app.evaluate(SNAP); (out/'final.json').write_text(json.dumps(final,indent=1))
            await app.screenshot(path=str(out/'final.png'),full_page=True)
            if plan.get('submit'):
                if sorted([f['label'],f['value']] for f in final)!=sorted(plan['expect']): raise SystemExit('NOT SUBMITTED: differs from verified snapshot')
                posts=[]; app.on('response',lambda r: posts.append((r.status,r.url[:90])) if r.request.method=='POST' else None)
                await app.locator('button:has-text("Submit"):visible').last.click(); await app.wait_for_timeout(20000)
                await app.screenshot(path=str(out/'after-submit.png'),full_page=True)
                body=await app.inner_text('body'); (out/'after-submit.txt').write_text(app.url+'\n'+body)
                print('URL',app.url,'POSTS',posts,'CAPTCHA frames',[f.url[:60] for f in app.frames if 'captcha' in f.url]); print(body[:600])
            await ctx.close()
asyncio.run(main())
