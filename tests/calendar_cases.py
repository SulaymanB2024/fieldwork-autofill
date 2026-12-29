"""Offline graduation precision tests on installed Chromium. Record every input event."""
import asyncio
import hashlib
import html
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/calendar'))
URL='https://example.test/application'
PROFILE=dict(expectedGraduation='2028-05')
GENERIC='Expected graduation date'
BOTH='Graduation month and year'
MENU='role="combobox" aria-haspopup="listbox" aria-expanded="false" aria-controls="years"'
# Expected values for this profile. An empty value also requires zero insertions.
CASES={
    'plain':{},
    'date-name':dict(attrs='class="candidate-date"'),
    'month':dict(attrs='type="month" min="2028-05" max="2029-01"'),
    'year':dict(label='Expected graduation year',attrs='type="number"',value='2028'),
    'slash':dict(attrs='placeholder="MM/YYYY"',value='05/2028'),
    'year-code':dict(attrs='placeholder="YYYY" maxlength="4"',value='2028'),
    'year-in-title':dict(attrs='title="Year only"',value='2028'),
    'year-prompt':dict(label='Expected graduation date (YYYY)',value='2028'),
    'year-menu':dict(attrs=MENU,value='2028',menu='open'),
    'year-menu-short':dict(attrs=MENU+' maxlength="4"',value='2028',menu='open'),
    # The clicked option equals the search text. In the first case the
    # page silently closes, providing no independent proof of selection.
    'year-menu-search':dict(attrs=MENU+' placeholder="YYYY" maxlength="4"',value='2028',menu='search',unverified=True),
    'year-menu-confirmed':dict(attrs=MENU+' placeholder="YYYY" maxlength="4"',value='2028',menu='confirmed'),
    'year-menu-no-commit':dict(attrs=MENU+' placeholder="YYYY" maxlength="4"',value='',menu='no-commit'),
    'month-menu':dict(attrs=MENU,menu='month',value='May 2028'),
    'menu-too-broad':dict(label=BOTH,attrs=MENU,menu='open',value=''),
    'month-hint-menu':dict(attrs=MENU+' placeholder="MM/YYYY"',menu='open',value=''),
    'year-hint-menu':dict(attrs=MENU+' placeholder="YYYY"',menu='month',value=''),
    'picker':dict(wrapper='_datePicker_a12',attrs='class="_date_4ab" placeholder="Pick date..."',value=''),
    'completion-picker':dict(wrapper='DatePicker__control',label='When is your anticipated degree completion date?',value=''),
    'nested':dict(wrapper='react-datepicker__input-container',value=''),
    'native':dict(attrs='type="date"',value=''),
    'native-combo':dict(attrs='type="date" '+MENU,menu='open',value=''),
    'day':dict(attrs='placeholder="MM/DD/YYYY"',value=''),
    'compact':dict(attrs='title="YYYYMMDD"',value=''),
    'mask':dict(attrs='data-mask="00/00/0000"',value=''),
    'grid':dict(attrs='aria-haspopup="grid"',value=''),
    'described':dict(attrs='aria-describedby="Help"',extra='<small id="Help">Include the day</small>',value=''),
    'missing-help':dict(attrs='aria-describedby="Help"',value=''),
    'button':dict(extra='<button type="button" aria-label="Open calendar">Pick</button>',value=''),
    'focus-picker':dict(change='focus-picker',value=''),
    'focus-year':dict(change='focus-year',value=''),
    'focus-instruction':dict(change='focus-instruction',label='Graduation year',value=''),
    'focus-other-person':dict(change='focus-other-person',value=''),
    'focus-menu':dict(change='focus-picker',attrs=MENU,menu='open',value=''),
    'after-scan':dict(change='after-scan',value=''),
    'min':dict(attrs='type="month" min="2029-01"',value=''),
    'step':dict(attrs='type="number" min="2027" step="2"',label='Graduation year',value=''),
    'pattern':dict(attrs='pattern="[0-9]{8}"',value=''),
    'too-broad':dict(attrs='placeholder="YYYY"',label=BOTH,value=''),
    'short-code':dict(attrs='maxlength="4"',value=''),
    'conflict':dict(attrs='placeholder="MM/YYYY" title="Year only"',value=''),
    'day-example':dict(attrs='placeholder="May 31, 2028"',value=''),
    'incompatible-precision':dict(attrs='placeholder="Month" title="Year only"',value=''),
    'unrecognized':dict(attrs='placeholder="00 / 0000"',value=''),
    'compact-month':dict(attrs='placeholder="MMYYYY" maxlength="6"',value='052028'),
    'compact-first-year':dict(attrs='placeholder="YYYYMM" maxlength="6"',value='202805'),
    'explicit-month':dict(label='Graduation month',attrs='placeholder="MM"',value='05'),
    'with-help':dict(attrs='aria-describedby="help"',extra='<p id="help">MM/YYYY</p>',value='05/2028'),
    'after-focus-limit':dict(change='focus-limit',value=''),
}
OP="""async ({mode,url,profile,preview})=>{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(tab.url!==url)throw Error('No focused test page');
 const result=await fieldworkRun(tab.id,profile,{mode,targetURL:url,preview});
 if(result.errors.length||result.blockedSubmission)throw Error('Blocked or failed extension operation');
 return {preview:result.fields.map(({id,documentId})=>({id,documentId})),
   fields:result.fields.map(({status,key,value,reason})=>({status,key,value,reason}))};
}"""
INSTALL="""({menu,change})=>{
 const q=document.querySelector('input'), wrapper=q.parentElement;
 window.stats={events:[],chosen:[],submits:0};
 document.querySelector('form').onsubmit=e=>{e.preventDefault();stats.submits++};
 let list;
 function show(){
   if(list)return;
   list=document.createElement('div');
   list.id='years';list.setAttribute('role','listbox');
   q.setAttribute('aria-expanded','true');
   for(const text of menu==='month'?['May 2028','June 2028']:['2027','2028','2029']){
     const item=document.createElement('div');item.setAttribute('role','option');item.textContent=text;
     item.onmousedown=e=>e.preventDefault();
     item.onclick=()=>{
       if(menu==='no-commit')return;
       stats.chosen.push(text);q.value=text;q.setAttribute('aria-expanded','false');list.remove();
       if(menu==='confirmed')q.dispatchEvent(new Event('change',{bubbles:true}));
     };
     list.append(item);
   }
   document.body.append(list);
 }
 q.oninput=()=>{
   stats.events.push(q.value);
   if(['search','no-commit','confirmed'].includes(menu)&&q.value==='2028')show();
 };
 q.onfocus=()=>{
   if(change==='focus-picker')wrapper.className='calendar';
   if(change==='focus-year')q.placeholder='YYYY';
   if(change==='focus-instruction')q.title='Enter MM/DD/YYYY';
   if(change==='focus-limit')q.maxLength=4;
   if(change==='focus-other-person')document.querySelector('label').textContent='Graduation date of your supervisor';
   if(['open','month'].includes(menu))show();
 };
}"""


def correct(name,data):
    spec=CASES[name]
    expected=spec.get('value',PROFILE['expectedGraduation'])
    clicked=[expected] if spec.get('menu') and expected else []
    inputs=(['2028',''] if name=='year-menu-no-commit' else ['2028'] if name in ('year-menu-search','year-menu-confirmed')
            else [expected] if expected and not clicked else [])
    return bool(data['value']==expected and data['events']==inputs and data['chosen']==clicked
            and sum(f['status']=='filled' for f in data['result'])==int(bool(expected) and not spec.get('unverified'))
            and data['offline'] and not data['submits']
            and len(data['scan'])==1 and len(data['result'])==1
            and (not spec.get('unverified') or data['result'][0]['status']=='review' and 'unconfirmed' in data['result'][0]['reason'])
            and (not expected or data['scan'][0]['status']=='ready')
            and (expected or data['scan'][0]['status']=='review' or spec.get('menu') or spec.get('change')))


async def suite():
    sources={f.relative_to(EXT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(EXT.rglob('*')) if f.is_file()}
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        manifest=json.loads((ext/'manifest.json').read_text())
        manifest['host_permissions']=['https://example.test/*']
        (ext/'manifest.json').write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'test'),channel='chromium',headless=True,
                 service_workers='block',accept_downloads=False,ignore_default_args=['--disable-extensions'],
                 args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking'])
            try:
                sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
                async def fixture(rt):
                    if rt.request.method=='GET' and rt.request.resource_type=='document' and rt.request.url==URL:
                        return await rt.fulfill(body='<html></html>',content_type='text/html',
                                              headers={'Content-Security-Policy':"form-action 'none';connect-src 'none'"})
                    await rt.abort()
                page=await ctx.new_page()
                await page.route('**/*',fixture)
                await page.goto(URL)
                await ctx.set_offline(True)
                await page.wait_for_function('()=>!navigator.onLine')
                result=dict(version=manifest['version'],sources=sources,browser=ctx.browser.version,offline=True,checks={})
                for name,spec in CASES.items():
                    label=html.escape(spec.get('label',GENERIC))
                    body=f"""<!doctype html><form><label for="entry">{label}</label>
                    <div class="{spec.get('wrapper','')}"><div><input id="entry" {spec.get('attrs','')} required>
                    {spec.get('extra','')}</div></div></form>"""
                    await page.set_content(body)
                    await page.evaluate(INSTALL,spec)
                    args=dict(profile=PROFILE,url=URL)
                    scan=await sw.evaluate(OP,dict(args,mode='scan'))
                    if spec.get('change')=='after-scan':
                        await page.evaluate('()=>document.querySelector("input").placeholder="YYYY"')
                    fill=await sw.evaluate(OP,dict(args,mode='fill',preview=scan['preview']))
                    data=await page.evaluate('()=>({...stats,value:document.querySelector("input").value,offline:!navigator.onLine})')
                    assert page.url==URL and data['offline']
                    data.update(scan=scan['fields'],result=fill['fields'])
                    data['passed']=bool(correct(name,data))
                    result['checks'][name]=data
                    print('PASS' if data['passed'] else 'FAIL',name,data if not data['passed'] else '',flush=True)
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
