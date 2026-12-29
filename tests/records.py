"""Offline Chrome regressions for record identity and committed selections.

A row must get the exact expected facts. Crediting any non-empty answer or
accepting abstention on positive examples would hide record assignment bugs.
"""
import asyncio
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/records'))
PROFILE=dict(firstName='Riley',lastName='Example',email='test@example.invalid',country='United States',
             phone='+1 617 555 0163',city='Boston',state='MA',location='Boston, MA',
             student=True,education=[dict(school='Example College',degree='BS',startDate='2025-09',endDate='2099-05')],
             experience=[
                 dict(company='North',jobTitle='Developer',location='Cambridge, MA',startDate='2026-01',current=True),
                 dict(company='South',jobTitle='Designer',location='Denver, CO',startDate='2024-08',endDate='2025-12'),
                 dict(company='West',jobTitle='Assistant',location='Phoenix, AZ',startDate='2023-08',endDate='2024-05')])
FIELDS=['company','jobTitle','startDate','location']
JOBS=[[r[k] for k in FIELDS] for r in PROFILE['experience']]
BLANK=['']*4
GUARD="""<script>
window.attempts=0;
addEventListener('submit',e=>{attempts++;e.preventDefault();e.stopImmediatePropagation()},true);
</script>"""
URL='http://localhost/roles/'


def row(title='Work experience',company='',layout='row',wrapper='fieldset'):
    cells=[f'<label>{key}<input type="{kind}" value="{value}"></label>'
           for key,kind,value in [('Company','text',company),('Job title','text',''),('Start date','month',''),('Location','text','')]]
    n=2 if layout=='columns' else 1
    content=''.join('<div class="'+layout+' row">'+''.join(cells[i:i+n])+'</div>' for i in range(0,4,n))
    tag='legend' if wrapper=='fieldset' else 'h3'
    return f'<{wrapper}><{tag}>{title}</{tag}>{content}</{wrapper}>'


COMBO="""<label id="label">Country</label>
<div id="dest" role="combobox" aria-labelledby="label" aria-controls="menu"
      aria-expanded="false" tabindex="0">VALUE</div>
<ul id="menu" role="listbox" hidden>
<li role="option">Norway</li><li role="option">United States</li></ul>
<script>
{const c=document.getElementById('dest'), m=document.getElementById('menu');
c.onmousedown=()=>{m.hidden=false;c.setAttribute('aria-expanded','true')};
m.onclick=e=>{m.hidden=true;c.textContent=e.target.textContent;c.setAttribute('aria-expanded','false')};}
</script>"""
RADIOS="""<fieldset><legend>Are you currently a student?</legend>
<label><input id="a" type="radio" name="x">Yes</label>
<label><input id="b" type="radio" name="x">No</label></fieldset>"""
TRAP="""<script>document.querySelector('#a').onchange=()=>setTimeout(()=>document.querySelector('#b').checked=true,20);</script>"""


async def main():
    result={'sources':{str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest()
                       for f in sorted(EXT.rglob('*')) if f.is_file()},'checks':[]}
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ext=Path(tmp)/'ext'
            shutil.copytree(EXT,ext)
            m=json.loads((ext/'manifest.json').read_text())
            result['version']=m['version']
            m['host_permissions']=['http://localhost/*']
            (ext/'manifest.json').write_text(json.dumps(m))
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),channel='chromium',
                headless=True,ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                worker=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
                page=await ctx.new_page()
                markup=''
                async def serve(route):
                    req=route.request
                    if req.method=='GET' and req.resource_type=='document' and req.url.startswith(URL):
                        return await route.fulfill(body=markup,content_type='text/html')
                    return await route.abort()
                await ctx.route('**/*',serve)
                await page.goto(URL)
                await ctx.set_offline(True)
                await page.wait_for_function('()=>!navigator.onLine',timeout=4000)
                result['browser']=ctx.browser.version
                async def run(name,html,want,profile=PROFILE,between=None,read=None,status=None):
                    nonlocal markup
                    markup='<!doctype html>'+GUARD+'<form>'+html+'<button type="submit">Submit application</button></form>'
                    await page.set_content(markup)
                    await page.evaluate('u=>history.replaceState({}, "", u)',URL+name)
                    await page.bring_to_front()
                    assert not await page.evaluate('navigator.onLine')
                    async def op(mode,**opts):
                        return await worker.evaluate("""async ([p,o])=>{
                           const [t]=await chrome.tabs.query({active:true,currentWindow:true});
                           return fieldworkRun(t.id,p,o);
                        }""",[profile,dict(mode=mode,targetURL=page.url,**opts)])
                    preview=await op('scan')
                    if between:
                        await page.evaluate(between)
                    done=await op('fill',preview=[dict(documentId=f['documentId'],id=f['id']) for f in preview['fields']])
                    await page.wait_for_timeout(135)
                    actual=await page.evaluate(read or "Array.from(document.querySelectorAll('input'),i=>i.value)")
                    assert not await page.evaluate('window.attempts') and page.url==URL+name
                    assert not done['blockedSubmission'] and not done['cancelled'] and not done['errors']
                    assert actual==want,(name,actual,want,[(f['label'],f['status'],f.get('reason')) for f in done['fields']])
                    if status:
                        assert [f['status'] for f in done['fields']]==[status],(name,done['fields'])
                    result['checks'].append(name)

                for layout in ['row','form-entry','record','columns']:
                    await run('layout-'+layout,row(layout=layout,wrapper='section'),JOBS[0])
                await run('two-roles',row()+row(),JOBS[0]+JOBS[1])
                await run('reorder',row(company='West')+row(company='North'),JOBS[2]+JOBS[0])
                await run('missing-unmatched',row(company='Unknown'),['Unknown','','',''])
                await run('ambiguous-flat','<section><h3>Work experience</h3>'+
                          '<label>Company<input></label><label>Job title<input></label>'*2+'</section>',BLANK)
                await run('stale',row(),['South','','',''],between="document.querySelector('input').value='South'")
                await run('no-history',row(),BLANK,profile={**PROFILE,'experience':[]})
                location='<label>What is your current country of residence, including state/province/region and city?<input></label>'
                await run('residence',location,['Boston, MA, United States'])
                await run('missing-country',location,[''],profile={**PROFILE,'country':''})
                await run('city-country','<label>What is your city and country of residence?<input></label>',['Boston, United States'])
                await run('future-base','<label>Location (where you will be based while working)<input></label>',[''])
                await run('home-page','<label>Home Page<input type="url"></label><label>Website / other link<input type="url"></label>',
                          ['https://example.invalid',''],profile={**PROFILE,'website':'https://example.invalid'})
                for i,title in enumerate(['Prior employer','Previous employment','Previous job','Former role','Past job']):
                    await run('prior-'+str(i),row(title),JOBS[1])
                await run('no-prior',row('Previous job'),BLANK,profile={**PROFILE,'experience':PROFILE['experience'][:1]})
                await run('unknown-prior',row('Previous employment'),BLANK,
                          profile={**PROFILE,'experience':[dict(company='Unknown status',jobTitle='Assistant')]})
                await run('mixed-periods',row('Previous job')+row('Current role')+row('Past job'),JOBS[1]+JOBS[0]+JOBS[2])
                await run('inconsistent',row('Previous job',company='North'),['North','','',''])
                await run('contacts',"""<section><h3>Work experience</h3>
                    <label>Company<input></label><label>Email<input type="email"></label><label>Phone<input></label></section>
                    <section><h3>Personal information</h3><label>Email<input type="email"></label><label>Phone<input></label></section>""",
                    ['North','','',PROFILE['email'],PROFILE['phone']])
                for i,shown in enumerate(['Norway','<span>Norway</span>','Select…','Choose a country','&#8203;']):
                    value='Norway' if i<2 else PROFILE['country']
                    await run('display-'+str(i),COMBO.replace('VALUE',shown),value,
                              read="document.querySelector('#dest').innerText",status='preserved' if i<2 else 'filled')
                await run('menu-edited',COMBO.replace('VALUE','&nbsp;'),'Norway',
                          between="document.querySelector('#dest').textContent='Norway'",
                          read="document.querySelector('#dest').innerText",status='preserved')
                for i,extra in enumerate(['',TRAP]):
                    await run('radio-'+str(i),RADIOS+extra,'b' if i else 'a',
                              read="document.querySelector(':checked').id",status='review' if i else 'filled')
                first=dict(school='First Institute',degree='Bachelor of Arts',major='History',gpa='3.8')
                second=dict(school='Second Institute',degree='Associate of Arts',major='Music',gpa='3.5')
                one={**PROFILE,'education':[first]}
                two={**PROFILE,'education':[first,second]}
                qa=list(first.values())
                qb=list(second.values())
                def education(number,wrapped=False,anchor='',indexed=False):
                    cells=[]
                    for index,(label,attr) in enumerate(zip(['School','Degree','Major','GPA'],first)):
                        name=f'education[{number}][{attr}]' if indexed else attr
                        value=anchor if not index else ''
                        cells.append(f'<label>{label}<input id="{attr}-{number+index}" name="{name}" value="{value}"></label>')
                    block=''.join(cells)
                    return f'<fieldset data-row="{number}"><legend>Education</legend>{block}</fieldset>' if wrapped else block
                await run('random-ids',education(20),qa,profile=one)
                await run('two-candidates',education(20),BLANK,profile=two)
                await run('structured-names',education(0,indexed=True)+education(1,indexed=True),qa+qb,profile=two)
                await run('out-of-order',education(1,indexed=True)+education(0,indexed=True),qb+qa,profile=two)
                await run('reordered-anchors',education(0,True,second['school'])+education(1,True,first['school']),qb+qa,profile=two)
                await run('two-groups',education(5,True)+education(12,True),qa+qb,profile=two)
                await run('unknown-institution',education(0,True,'Not on file'),['Not on file','','',''],profile=two)
                guest='''<div>
                    <input type="text" id="guestFirstName" aria-label="First Name">
                    <input type="text" id="guestLastName" aria-label="Last Name">
                    <input type="text" id="guestEmail" name="Email" aria-label="Email">
                    <input type="tel" id="login_view_phone" name="phone" aria-label="Mobile Number" autocomplete="tel">
                    <button type="button">Continue</button></div>'''
                identity=[PROFILE[k] for k in ['firstName','lastName','email']]
                await run('guest-mobile',guest,[*identity,PROFILE['phone']])
                await run('guest-wrong-label',guest.replace('Mobile Number','Mobile login code'),[*identity,''])
                await run('login',guest+'<input type=password>',BLANK+[''])
                await run('login-only','<input type=tel id=login_view_phone name=phone aria-label="Mobile Number" autocomplete=tel>', [''])
                await run('guest-no-annotation',guest.replace('autocomplete="tel"',''),[*identity,''])
                await run('guest-signin-button',guest.replace('Continue','Sign in'),[*identity,''])
                await run('guest-missing-owner',guest.replace('guestFirstName','first'),[*identity,''])
                result.update(attempts=0,offline=True)
            finally:
                await ctx.close()
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/(result['version']+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',len(result['checks']),'offline role, selection and correction checks')


if __name__=='__main__':
    asyncio.run(main())
