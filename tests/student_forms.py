"""Exercise actual course, program and date choices in an offline installed panel."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/student'))
URL='http://localhost/application/student'
PROFILE=dict(student=True,schoolEmail='student@example.invalid',email='home@example.invalid',
             degreeLevel="Bachelor's",expectedGraduation='2098-05',
             education=[dict(school='Example College',schoolCountry='Canada',startDate='2025-09',
                 endDate='2098-05',degree='Bachelor of Science',major='Economics',graduationTerm='Spring 2098',
                 gpa='3.81',gpaScale='4.0')])
# These are visible labels, not a lookup of extension result keys.
PROMPTS=[
    ('What is your current GPA?','3.81 to 4.0',['3.0 to 3.8','3.81 to 4.0']),
    ('What is your expected graduation timeline?','March to June 2098',['March to June 2098','July to December 2098']),
    ('When are you expected to complete your studies?', '2098-05',None),
    ('Major or field of study', 'Economics',None),
    ('Which university are you currently attending?', 'Example College',None),
    ('Please provide your university email address.',PROFILE['schoolEmail'],None),
    ('Are you currently enrolled in higher education?', 'Yes',['No','Yes']),
    ('Are you currently enrolled in a PhD program?', 'No',['Yes','No']),
    ('Will you be graduating in 2097?', 'No',['No','Yes']),
    ('Are you currently pursuing a degree in Economics, Mathematics, or a related field?', 'Yes',['Yes','No']),
    ('Are you currently pursuing a bachelor’s degree?', 'Yes',['No','Yes']),
    ('Are you currently attending a college or university in the United States or Canada?', 'Yes',['Yes','No']),
    ('Graduation semester','Spring 2098',None),
    ('Are you currently enrolled at an accredited university?', '',['Yes','No']),
    ('Are you pursuing a degree in Theater or a related subject?', '',['No','Yes']),
    ('Expected graduation date and major', '',None),
    ('Are you a student in good standing?', '',['Yes','No']),
    ('Expected graduation timeline','',None),
    ('Expiration date of your student visa','',None),
    ('If you answered "Yes" above, please specify relevant details (company name, job title, deadline date).','',None),
    ('Professor email','',None),
    ('Current major GPA','',None),
    ('When do you expect to graduate?', '',['Jan to May 2098','May to July 2098']),
    ('Are you a registered student with a disability?', '',['Yes','No']),
]


def build():
    markup='<!doctype html><meta charset="utf-8"><form><h2>Education</h2>'
    for i,(label,_,choices) in enumerate(PROMPTS):
        field=(f'<select id="f{i}"><option value="">Choose</option>'+
               ''.join(f'<option>{choice}</option>' for choice in choices)+'</select>') if choices else f'<input id="f{i}">'
        markup+=f'<div><label for="f{i}">{label}</label>{field}</div>'
    return markup+"""<button type=submit>Submit application</button></form><script>
      window.submissions=0;addEventListener('submit',e=>{e.preventDefault();submissions++},true)
      </script>"""


async def main():
    result={'sources':{str(f.relative_to(EXT)):hashlib.sha256(f.read_bytes()).hexdigest()
                       for f in sorted(EXT.rglob('*')) if f.is_file()}}
    expect.set_options(timeout=22000)
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ext=Path(tmp)/'extension'
            shutil.copytree(EXT,ext)
            m=json.loads((ext/'manifest.json').read_text())
            result['version']=m['version']
            m['host_permissions']=['http://localhost/*']
            (ext/'manifest.json').write_text(json.dumps(m))
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'browser'),channel='chromium',
                headless=True,ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}'])
            try:
                sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
                await sw.evaluate('p=>chrome.storage.local.set({profile:p})',PROFILE)
                ui,app=await ctx.new_page(),await ctx.new_page()
                await app.route('**/*',lambda rt: rt.fulfill(content_type='text/html',body=build())
                    if rt.request.url==URL and rt.request.method=='GET' else rt.abort())
                await app.goto(URL)
                await ctx.set_offline(True)
                await app.wait_for_function('()=>!navigator.onLine')
                await app.bring_to_front()
                await ui.set_viewport_size({'width':350,'height':900})
                await ui.goto(sw.url.rsplit('/',1)[0]+'/panel.html')
                fill=ui.locator('[data-action="fill"]')
                await expect(fill).to_be_visible()
                preview=await ui.locator('#review').inner_text()
                assert 'Current student' in preview and 'School country' in preview,preview[:400]
                read="Array.from(document.querySelectorAll('input,select'),e=>e.value)"
                empty=['']*len(PROMPTS)
                assert await app.evaluate(read)==empty
                await fill.click()
                undo=ui.locator('[data-action="undo"]')
                await expect(undo).to_be_visible()
                after=await app.evaluate(read)
                await app.wait_for_timeout(550)
                assert await app.evaluate(read)==after
                misses=[(p[0],p[1],v) for p,v in zip(PROMPTS,after,strict=True) if p[1]!=v]
                assert not misses,misses
                await undo.click()
                await expect(ui.locator('[data-action="fill"]')).to_be_visible()
                assert await app.evaluate(read)==empty
                assert await app.evaluate('()=>!navigator.onLine&&window.submissions===0') and app.url==URL
                result.update(offline=True,submitEvents=0,undo=True,derivedExplanation=True,browser=ctx.browser.version,
                              checks=[dict(label=p[0],expected=p[1],observed=v) for p,v in zip(PROMPTS,after)])
            finally:
                await ctx.close()
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/(result['version']+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',len(result['checks']),'installed student panel cases, review explanations and undo')


if __name__=='__main__':
    asyncio.run(main())
