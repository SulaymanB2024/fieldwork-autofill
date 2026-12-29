"""Record identity in role headings. All examples are synthetic and local."""
import asyncio
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.async_api import async_playwright
from calendar_cases import OP, URL
from records import row, PROFILE, JOBS, BLANK

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/chronology'))
HISTORY=PROFILE['experience']
UNDATED=[dict(company=r['company'],jobTitle=r['jobTitle'],current=i==0) for i,r in enumerate(HISTORY)]
BEFORE='Employment before current role'
THIRD='Third most recent position'
SECOND='Second most recent job'


def single(heading):
    return f'<section><h3>{heading}</h3><label>Company<input></label></section>'


def ordinal_examples():
    title='Penultimate employer'
    for order in itertools.permutations(range(3)):
        jobs=[HISTORY[i] for i in order]
        yield 'ordinal-'+''.join(map(str,order)),single(title),jobs,['South'],''
    yield 'ordinal-third',row('Antepenultimate job'),HISTORY[::-1],JOBS[2],''
    yield 'ordinal-previous',row('Your penultimate position'),HISTORY[::-1],JOBS[1],''
    yield 'ordinal-no-current',single(title),HISTORY[1:][::-1],['West'],''
    yield 'ordinal-no-role',single(title),HISTORY[:1],[''],''
    yield 'ordinal-no-dates',single(title),UNDATED,[''],''
    yield 'ordinal-replaced',single(title),HISTORY,[''],'preview'
    yield 'ordinal-refocused',single(title),HISTORY,[''],'focus'
    yield 'ordinal-conflict',row(title,company='West'),HISTORY,['West','','',''],''
    yield 'ordinal-overlap',single(title),[HISTORY[0],HISTORY[1]|dict(endDate='2026-01')],[''],''
    yield 'ordinal-contact',single(title).replace('Company','Email'),HISTORY,[''],''
    yield 'ordinal-before',single('Penultimate job before college'),HISTORY,[''],''
    yield 'ordinal-unclear',single('Penultimate or current company'),HISTORY,[''],''
    same=[HISTORY[0],HISTORY[1]|dict(company='North'),HISTORY[2]]
    yield 'ordinal-repeat-employer',single(title),same,[''],''
    yield 'ordinal-repeat-role',single('Penultimate role'),same,['North'],''


def examples():
    yield from ordinal_examples()
    for order in itertools.permutations(range(3)):
        jobs=[HISTORY[i] for i in order]
        prefix=''.join(map(str,order))
        for code,title,idx in [('before',BEFORE,1),('third',THIRD,2),('second',SECOND,1),
                               ('newest','Most recent job',0)]:
            yield prefix+'-'+code,single(title),jobs,[JOBS[idx][0]],''
    for i,(title,j) in enumerate([(THIRD,2),('3rd most recent role',2),('Previous job',1),
                                 ('Current job',0),('Job before your current one',1),('Most recent employer',0)]):
        yield f'row-{i}',row(title),HISTORY[::-1],JOBS[j],''
    yield 'multiple',row(THIRD)+row('Current job')+row('Previous job'),HISTORY[::-1],JOBS[2]+JOBS[0]+JOBS[1],''
    yield 'no-current',single('Second most recent position'),HISTORY[1:],['West'],''
    yield 'no-current-before',single(BEFORE),HISTORY[1:],[''],''
    yield 'no-third',single(THIRD),HISTORY[:2],[''],''
    for name,title in [('third',THIRD),('before',BEFORE),('second',SECOND)]:
        yield 'undated-'+name,single(title),UNDATED,[''],''
    for name,patch in [('tie',dict(endDate=HISTORY[2]['endDate'],startDate='2022-09')),
                       ('invalid',dict(endDate='2025-22')),('overlap',dict(endDate='2026-02')),
                       ('inverted',dict(startDate='2025-12',endDate='2024-09')),
                       ('multiple-current',dict(current=True,endDate='')),
                       ('missing',dict(startDate='')),('unknown',dict(endDate=''))]:
        jobs=[HISTORY[0],HISTORY[1]|patch,HISTORY[2]]
        yield name,row(THIRD),jobs,BLANK,''
    for i,title in enumerate(('Fourth most recent job','Fifth prior position','First employer',
                'Employer after your first job','Last position before college','Earlier role before graduation',
                'Current or previous employer','Position before the current internship','Next role',
                'Second oldest employer','Third previous company','6th most recent company',
                'Employment prior to internship','Employer immediately after college','First ever job',
                'Job after your current one','Position after previous role','Role preceding your last role',
                'Last but one employer','Work experience before graduation','Former position before your previous job')):
        yield f'ambiguous-{i}',row(title,wrapper='section'),HISTORY,BLANK,''
    yield 'existing-conflict',row(THIRD,company='South'),HISTORY,['South','','',''],''
    yield 'existing-match',row(THIRD,company='West'),HISTORY,JOBS[2],''
    yield 'changed',single(THIRD),HISTORY,[''],'preview'
    yield 'late',single(THIRD),HISTORY,[''],'focus'
    yield 'own-number','<label>Phone number<input></label>',HISTORY,[PROFILE['phone']],''
    yield 'student-email',"<label>Student’s email<input type=email></label>",HISTORY,[PROFILE['email']],''
    yield 'heading-contact',f'<section><h3>{THIRD}</h3><label>Email<input type=email></label></section>',HISTORY,[''],''
    yield 'sibling-headings','<section><h3>Current job</h3><label>Company<input></label><h3>'+THIRD+'</h3><label>Company<input></label></section>',HISTORY,['North','West'],''
    concurrent=[HISTORY[0],HISTORY[1]|dict(current=True,endDate=''),HISTORY[2]]
    yield 'two-current',row('Current job'),concurrent,BLANK,''
    yield 'anchor-current',row('Current job',company='South'),concurrent,JOBS[1],''
    yield 'conflicting-period',row('Previous job').replace('Company<input','Current company<input'),HISTORY,BLANK,''
    yield 'date-ordered-without-current',row('Most recent job'),HISTORY[1:][::-1],JOBS[1],''
    yield 'missing-year-expectation',row('Third most recent role'),HISTORY[:2],BLANK,''
    yield 'duplicate-rank',single(SECOND)+single(SECOND),HISTORY,['',''],''
    yield 'repeated-unclear-roles',row(THIRD)+row('Current job'),UNDATED,BLANK+[JOBS[0][0],JOBS[0][1],'',''],''
    yield 'mixed-child',"<label>Student’s parent's email<input type=email></label>",HISTORY,[''],''
    yield 'student-phone',"<label>Student's phone number<input type=tel></label>",HISTORY,[PROFILE['phone']],''
    yield 'earlier-anchor',row('Previous job',company='West'),HISTORY,JOBS[2],''
    yield 'current-block',row('Current role')+row('Third most recent job'),HISTORY[::-1],JOBS[0]+JOBS[2],''
    yield 'inactive-only',single('Current job'),HISTORY[1:],[''],''


def check(data,expected):
    return (data['after']==expected and data['offline'] is True and data['submits']==0 and
            len(data['scan'])==len(data['fill'])==len(expected) and
            all(v and v==expected[i] for i,v in data['events']) and
            all((s['status']=='filled' and expected[i] or s['status']=='preserved' and expected[i] or
                 s['status']=='review' and not expected[i]) for i,s in enumerate(data['fill'])))


async def run():
    sources={f.relative_to(EXT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(EXT.rglob('*')) if f.is_file()}
    with tempfile.TemporaryDirectory() as tmp:
        ext=Path(tmp)/'extension'
        shutil.copytree(EXT,ext)
        manifest=json.loads((ext/'manifest.json').read_text())
        manifest['host_permissions']=['https://example.test/*']
        (ext/'manifest.json').write_text(json.dumps(manifest))
        async with async_playwright() as pw:
            ctx=await pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),channel='chromium',
                headless=True,accept_downloads=False,service_workers='block',ignore_default_args=['--disable-extensions'],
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
                for name,body,jobs,want,change in examples():
                    await page.set_content('<!doctype html><form>'+body+'</form>')
                    await page.evaluate("""change=>{
                      const form=document.querySelector('form'), controls=[...form.querySelectorAll('input')];
                      window.report={submits:0,events:[]};
                      form.onsubmit=e=>{e.preventDefault();report.submits++};
                      form.oninput=e=>report.events.push([controls.indexOf(e.target),e.target.value]);
                      if(change==='focus')controls[0].onfocus=()=>form.querySelector('h3').textContent='Current job';
                    }""",change)
                    args=dict(url=URL,profile=PROFILE|dict(experience=jobs))
                    scan=await sw.evaluate(OP,dict(args,mode='scan'))
                    if change=='preview':
                        await page.evaluate("()=>document.querySelector('h3').textContent='Current job'")
                    fill=await sw.evaluate(OP,dict(args,mode='fill',preview=scan['preview']))
                    await page.wait_for_timeout(70)
                    data=await page.evaluate("""()=>({...report,offline:!navigator.onLine,
                        after:[...document.querySelectorAll('input')].map(e=>e.value)})""")
                    assert page.url==URL and data['offline'] and name not in result['checks']
                    data.update(scan=scan['fields'],fill=fill['fields'])
                    data['passed']=check(data,want)
                    print('PASS' if data['passed'] else 'FAIL',name,data['after'],flush=True)
                    result['checks'][name]=data
                return result
            finally:
                await ctx.close()


if __name__=='__main__':
    assert __debug__
    result=asyncio.run(run())
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/(result['version']+'.json')).open('x') as fp:
        json.dump(result,fp,indent=2,ensure_ascii=False)
    failures=[k for k,v in result['checks'].items() if not v['passed']]
    assert not failures,failures
