"""Adversarial academic form writes on an installed extension, fully offline."""
import asyncio
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import shutil
import tempfile

from playwright.async_api import async_playwright
from calendar_cases import OP

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/academic-context'))
URL='https://example.test/education'
ACTIVE=dict(school='Willow State College',major='Biochemistry',degree='Bachelor of Arts',
            gpa='3.72',gpaScale='4',startDate='2025-09',endDate='2029-05')
OLD=dict(school='First Institute',major='Biology',degree='Associate of Science',
         gpa='3.89',gpaScale='4',startDate='2021-09',endDate='2023-06')
ONE=dict(education=[ACTIVE],student=True,degreeLevel="Bachelor's",expectedGraduation=ACTIVE['endDate'])
TWO=ONE|dict(education=[OLD,ACTIVE])
JOINED='Are you currently enrolled in a college or university? If yes, please provide your school and major.'
CASES={}


def add(name,label,want='',**kw):
    assert name not in CASES
    CASES[name]=dict(label=label,want=want,**kw)


add('active','What is your current major?',ACTIVE['major'],profile=TWO)
add('active-first','What is your current major?',ACTIVE['major'],profile=ONE|dict(education=[ACTIVE,OLD]))
add('active-school','Name of your current university',ACTIVE['school'],profile=TWO)
add('active-grade','Current GPA',ACTIVE['gpa'],profile=TWO)
add('joined',JOINED,'Yes, Willow State College, Biochemistry',kind='textarea',profile=TWO)
add('concurrent',JOINED,kind='textarea',profile=ONE|dict(education=[OLD|dict(endDate='2029-04'),ACTIVE]))
add('unclear',JOINED,kind='textarea',profile=ONE|dict(education=[OLD|dict(endDate=''),ACTIVE]))
add('wrong-order','Graduation date (MM.YYYY)','05.2029')
add('spaced','Expected graduation date (MM / YYYY)','05 / 2029')
add('named','Graduation month','May',placeholder='Full month name')
add('year','Expected graduation date','2029',note='Please enter the year only')
add('heading','Which college or university do you currently attend?',ACTIVE['school'],heading='Educational information')
add('badge','Current major (Required)',ACTIVE['major'],heading='Education background')
add('contraction',"What's your cumulative GPA?",ACTIVE['gpa'])
add('prefix','Enter your grade point average (GPA)',ACTIVE['gpa'])
add('pick','Select your major',ACTIVE['major'],options=['Biology',ACTIVE['major']])
add('only-major','Select your major and minor')
add('stale','When will you graduate?',profile={'education':[OLD],'student':False})
add('privacy','Name of school',heading='Your spouse')
add('nested','Major',outer='Dependent information',heading='Education')
add('conflicting','High school graduation date',aria='Graduation date')
add('different','GPA',aria='Major')
add('described','GPA',note='Your grade should be reported as a percentage.')
add('name','GPA',hint='departmentGpa')
add('scale','GPA',note='Report your GPA out of 5.0')
add('fraction','GPA',title='Include both score and scale')
add('digits','GPA',note='Round to one decimal place')
add('max','GPA',kind='number',attrs='max="5" step="any"')
add('step','GPA',kind='number',attrs='step="0.1"')
add('record','Previous school',aria='School')
add('ambiguity','Current major',profile=TWO|dict(education=[ACTIVE,ACTIVE|dict(major='Literature')]))
add('precision','Graduation date',title='Use the exact date shown on your diploma.')
add('mask-conflict','Expected graduation date (YYYY-MM)',note='In MM/YYYY format')
add('assistant','Are you currently a student?',options=['No','Yes'],heading='Student details for a dependent')
add('instruction','School',note='Also enter your campus city')
add('grades-select','GPA',options=['3.50–3.79','3.80–4.00'],note='GPA in your major only')
add('selected','Select your major',options=['Biology',ACTIVE['major']],initial='Biology')
for moment in ('between','focus'):
    for issue,label,kind in [('helper','Current GPA','text'),('heading','School','text'),
            ('title','GPA','text'),('required','Expected graduation date','text'),
            ('owner','Current major','text'),('first-label','Major','text'),('scale','GPA','number')]:
        add(moment+'-'+issue,label,moment=moment,issue=issue,kind=kind,
            aria='Major' if issue=='first-label' else '',note='',attrs='step="any"' if issue=='scale' else '')


def markup(spec):
    attrs=' '.join(f'{k}="{escape(str(spec[n]))}"' for n,k in (
        ('placeholder','placeholder'),('title','title'),('aria','aria-label'),('hint','name'))
        if spec.get(n))
    attrs+=(' '+spec.get('attrs','')+' id="field" required')
    if 'note' in spec:
        attrs+=' aria-describedby="helper"'
    kind=spec.get('kind','text')
    if spec.get('options'):
        options=''.join(f'<option>{escape(v)}</option>' for v in spec['options'])
        control=f'<select {attrs}><option value="">Choose</option>{options}</select>'
    elif kind=='textarea':
        control=f'<textarea {attrs}></textarea>'
    else:
        control=f'<input type="{kind}" {attrs}>'
    return f"""<!doctype html><form><h2>{escape(spec.get('outer',''))}</h2>
       <section><h3>{escape(spec.get('heading',''))}</h3>
       <label for="field">{escape(spec['label'])}</label>{control}
       <span id="helper">{escape(spec.get('note',''))}</span></section></form>"""


INSTALL="""({initial,moment,issue})=>{
 const field=document.getElementById('field'), q=s=>document.querySelector(s);
 if(initial)field.value=initial;
 window.stats={inputs:[],submits:0,changes:0};
 field.oninput=()=>stats.inputs.push(field.value);
 q('form').onsubmit=e=>{e.preventDefault();stats.submits++};
 window.alter=()=>{
   ++stats.changes;
   if(issue==='helper')q('#helper').innerText='Use your grades on a scale of 5';
   if(issue==='heading')q('h3').innerText='High school';
   if(issue==='title')field.title='Enter your major GPA only';
   if(issue==='required')field.title='MM/DD/YYYY';
   if(issue==='owner')field.name='spouseMajor';
   if(issue==='scale')field.max='5';
   if(issue==='first-label')q('label').innerText='Your dependent’s major';
 };
 if(moment==='focus')field.onfocus=alter;
}"""


def correct(name,row):
    case=CASES[name]
    desired=case['want']
    target=desired or case.get('initial','')
    if (not row['offline'] or row['submits'] or row['result']!=target or
        row['inputs']!=([desired] if desired else []) or row['changes']!=int('moment' in case)):
        return False
    if len(row['scan'])!=1 or len(row['final'])!=1:
        return False
    before,after=row['scan'][0],row['final'][0]
    if desired:
        return before['status']=='ready' and after['status']=='filled' and row['valid']
    if case.get('moment'):
        return before['status']=='ready' and after['status']!='filled'
    return before['status'] not in ('ready','filled') and after['status']!='filled'


async def run():
    hashes={p.relative_to(EXT).as_posix():sha256(p.read_bytes()).hexdigest()
            for p in sorted(EXT.rglob('*')) if p.is_file()}
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        m=ext/'manifest.json'
        manifest=json.loads(m.read_bytes())|dict(host_permissions=['https://example.test/*'])
        m.write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),channel='chromium',headless=True,
                service_workers='block',accept_downloads=False,ignore_default_args=['--disable-extensions'],
                args=[f'--disable-extensions-except={ext}',f'--load-extension={ext}','--disable-background-networking'])
            try:
                sw=ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event('serviceworker')
                async def serve(rt):
                    if rt.request.url==URL and rt.request.method=='GET' and rt.request.resource_type=='document':
                        return await rt.fulfill(body='<html></html>',content_type='text/html',
                            headers={'Content-Security-Policy':"form-action 'none'; connect-src 'none'"})
                    await rt.abort()
                await ctx.route('**/*',serve)
                page=await ctx.new_page()
                await page.goto(URL)
                await ctx.set_offline(True)
                await page.wait_for_function('()=>!navigator.onLine')
                report=dict(offline=True,sources=hashes,version=manifest['version'],browser=ctx.browser.version,checks={})
                for name,spec in CASES.items():
                    await page.set_content(markup(spec))
                    await page.evaluate(INSTALL,spec)
                    args=dict(profile=spec.get('profile',ONE),url=URL)
                    scan=await sw.evaluate(OP,dict(args,mode='scan'))
                    if spec.get('moment')=='between':
                        await page.evaluate('()=>alter()')
                    filled=await sw.evaluate(OP,dict(args,mode='fill',preview=scan['preview']))
                    observed=await page.evaluate("""()=>{
                      const el=document.getElementById('field');
                      return {...stats,result:el.value,valid:el.validity.valid,offline:!navigator.onLine};
                    }""")
                    assert observed['offline'] and page.url==URL
                    row=observed|dict(scan=scan['fields'],final=filled['fields'])
                    row['passed']=correct(name,row)
                    report['checks'][name]=row
                    print('PASS' if row['passed'] else 'FAIL',name,row if not row['passed'] else '',flush=True)
                return report
            finally:
                await ctx.close()


if __name__=='__main__':
    assert __debug__
    evidence=asyncio.run(run())
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/(evidence['version']+'.json')).open('x') as file:
        json.dump(evidence,file,ensure_ascii=False,indent=2)
    assert all(r['passed'] for r in evidence['checks'].values())
