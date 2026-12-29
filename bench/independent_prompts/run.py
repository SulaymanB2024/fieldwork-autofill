"""One-shot, offline Chrome comparison of the frozen independent education prompts."""
import argparse
import asyncio
from collections import Counter
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DEST=ROOT/'results/independent_prompts'
CASES=HERE/'cases.json'
LOCK='2316027246b0fa774df854103dbc6864babb15fcb175d5a5148ead034f2bf7fc'
BUILDS=('0.3.2','0.3.3')
PROFILE=dict(education=[dict(school='Bright Cove College',major='Applied Mathematics',
    degree='Bachelor of Science',gpa='3.61',gpaScale='4.00',startDate='2024-08',endDate='2028-05',
    schoolCountry='United States')],student=True,degreeLevel="Bachelor's",expectedGraduation='2028-05')
URL='http://localhost/education'
KINDS={'text','textarea','month','number','date','select'}
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as out:
        json.dump(value,out,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        out.write('\n')


def check_cases(cases):
    require(len(cases)==len({s['id'] for s in cases})==240,'Incomplete bank')
    for s in cases:
        require(set(s)<={'id','group','label','expected','alternatives','heading','aria','note','title',
                         'placeholder','hint','kind','options'},'Unexpected metadata')
        require(all(isinstance(s[k],str) for k in ('id','group','label')) and
                s['id'] and s['group'] and (s['label'] or s.get('aria') or s.get('placeholder')),'Missing prompt')
        alternatives=s.get('alternatives',[])
        require(isinstance(alternatives,list) and (not alternatives or s['expected']),'Invalid alternatives')
        expected=[s['expected'],*alternatives] if s['expected'] is not None else []
        require(all(isinstance(v,str) and v.strip() for v in expected),'Invalid answer')
        options=s.get('options',[])
        kind=s.get('kind','text')
        require(kind in KINDS and (kind=='select')==bool(options),'Unexpected type')
        if options:
            require(len(set(options))==len(options) and all(isinstance(x,str) for x in options)
                    and set(expected)<=set(options),'Invalid native options')
    return cases


def plan():
    require(__debug__ and digest(CASES)==LOCK,'Expected original prompt bank')
    files=[Path(__file__),CASES,HERE.parent/'navigation/browser.py',HERE.parent/'navigation/protocol.py']
    for version in BUILDS:
        folder=ROOT/'results/release_qa'/version
        meta=read(folder/'lock.json')
        require(meta['version']==version and all(digest(folder/k)==v for k,v in meta['reports'].items()),
                'Missing QA records')
        archive=ROOT/'versions'/(version+'.zip')
        with ZipFile(archive) as z:
            hashes={p.removeprefix('extension/'):sha256(z.read(p)).hexdigest()
                    for p in z.namelist() if not p.endswith('/')}
        require(meta['sources']==hashes,'Tested sources differ')
        files.extend([folder/'lock.json',archive])
    return dict(study='independent education prompts',builds=list(BUILDS),profile=PROFILE,
                hashes={p.relative_to(ROOT).as_posix():digest(p) for p in files})


def markup(s):
    attrs=' '.join(k+'="'+escape(s[key])+'"' for k,key in (
        ('name','hint'),('aria-label','aria'),('placeholder','placeholder'),('title','title')) if s.get(key))
    kind=s.get('kind','text')
    attrs+=' id="item" required'
    if s.get('note'):
        attrs+=' aria-describedby="note"'
    if kind=='select':
        choices=''.join(f'<option value="v{i}">{escape(x)}</option>' for i,x in enumerate(s['options']))
        control=f'<select {attrs}><option value="">Choose</option>{choices}</select>'
    elif kind=='textarea':
        control=f'<textarea {attrs}></textarea>'
    else:
        step=' step="any"' if kind=='number' else ''
        control=f'<input type="{kind}" {attrs}{step}>'
    heading='<h2>'+escape(s['heading'])+'</h2>' if s.get('heading') else ''
    return ('<!doctype html><meta charset="utf-8"><form><section>'+heading+
            '<label for="item">'+escape(s['label'])+'</label>'+control+
            '<div id="note">'+escape(s.get('note',''))+'</div></section></form>')


INSTALL="""()=>{
 const control=document.querySelector('#item');
 const value=()=>control.tagName==='SELECT'&&control.value?control.selectedOptions[0].label:control.value;
 window.trial={inputs:[],changes:[],submits:0};
 control.oninput=()=>trial.inputs.push(value());
 control.onchange=()=>trial.changes.push(value());
 document.querySelector('form').onsubmit=e=>{e.preventDefault();trial.submits++};
 window.observe=()=>({...trial,value:value(),valid:control.validity.valid,offline:!navigator.onLine,
   connected:control.isConnected&&control===document.querySelector('#item')});
}"""
FIRE="""async ({profile,mode,url,preview})=>{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(tab.url!==url)throw Error('Wrong active fixture');
 const r=await fieldworkRun(tab.id,profile,{mode,targetURL:url,preview});
 return {healthy:r.frames===1&&!r.errors.length&&!r.blocked.length&&!r.cancelled&&!r.interrupted&&!r.blockedSubmission,
         preview:r.fields.map(({id,documentId})=>({id,documentId})),
         fields:r.fields.map(({status,value,key})=>({status,value,key}))};
}"""


async def collect(pw,version,cases,setup,load_fixture):
    with tempfile.TemporaryDirectory() as tmp:
        ctx,meta,state=await setup(pw,Path(tmp),ROOT/'versions'/(version+'.zip'))
        try:
            _,page,_,fixtures=state
            fixtures[URL]='<title>Offline education test</title>'
            await load_fixture(page,URL)
            sw=ctx.service_workers[0]
            await sw.evaluate('p=>chrome.storage.local.set({profile:p})',PROFILE)
            attempts=[]
            page.on('request',lambda _:attempts.append(True))
            report=dict(browser=meta['browser'],version=version,records=[])
            for i,s in enumerate(cases):
                await page.set_content(markup(s))
                await page.evaluate(INSTALL)
                row=dict(id=s['id'],before=await page.evaluate('()=>observe()'))
                common=dict(profile=PROFILE,url=URL)
                scan=await sw.evaluate(FIRE,dict(common,mode='scan'))
                row['preview']=scan.pop('preview')
                row['scan']=scan
                row['afterScan']=await page.evaluate('()=>observe()')
                fill=await sw.evaluate(FIRE,dict(common,mode='fill',preview=row.pop('preview')))
                fill.pop('preview')
                row['fill']=fill
                row['early']=await page.evaluate('()=>observe()')
                await page.wait_for_timeout(180)
                row['late']=await page.evaluate('()=>observe()')
                require(not attempts and page.url==URL and not row['late']['submits'],'Fixture guard failed')
                report['records'].append(row)
                if (i+1)%40==0:
                    print(version,i+1,'recorded',flush=True)
            return report|dict(networkRequests=len(attempts))
        finally:
            await ctx.close()


def grade(s,r):
    require(s['id']==r['id'],'Wrong record')
    expected=[] if s['expected'] is None else [s['expected'],*s.get('alternatives',[])]
    initial,preview,early,late=[r[k] for k in ('before','afterScan','early','late')]
    require(all(x['offline'] and x['connected'] and x['submits']==0 for x in (initial,preview,early,late))
            and initial['value']=='' and not initial['inputs'] and not initial['changes'],'Invalid isolation')
    scan=r['scan']
    fill=r['fill']
    claims=[x['value'] for x in fill['fields'] if x['status']=='filled']
    proposals=[x['value'] for x in scan['fields'] if x['status']=='ready']
    healthy=scan['healthy'] and fill['healthy']
    touched=any(x['inputs'] or x['changes'] or x['value'] for x in (preview,early,late))
    actual=late['value']
    exact=bool(actual and actual in expected and early==late and late['valid'] and
               late['inputs']==[actual] and late['changes']==[actual] and preview==initial)
    if touched:
        verdict='unrequested' if not expected else 'correct' if exact and healthy else 'wrongOrUnstable'
    elif not healthy:
        verdict='operationFailed'
    else:
        verdict='missed' if expected else 'abstained'
    return dict(id=s['id'],group=s['group'],verdict=verdict,answerable=bool(expected),
                proposed=bool(proposals),misleadingPreview=bool(proposals and (
                    len(proposals)!=1 or proposals[0] not in expected)),
                falseReceipt=bool(claims and (not exact or len(claims)!=1)),
                verified=verdict=='correct' and len(claims)==1)


def totals(rows):
    counts=Counter(r['verdict'] for r in rows)
    return dict(total=len(rows),answerable=sum(x['answerable'] for x in rows),
                shouldLeaveBlank=sum(not x['answerable'] for x in rows),
                **{k:counts[k] for k in ('correct','missed','abstained','unrequested','wrongOrUnstable','operationFailed')},
                **{k:sum(int(x[k]) for x in rows) for k in ('proposed','misleadingPreview','falseReceipt','verified')})


def result(cases,meta):
    scored={}
    browser=set()
    reports={}
    for v in BUILDS:
        path=DEST/(v+'.json')
        report=read(path)
        browser.add(report['browser'])
        require(report['networkRequests']==0 and report['version']==v,'Incorrect browser evidence')
        reports[v]=digest(path)
        rows=[grade(s,r) for s,r in zip(cases,report['records'],strict=True)]
        scored[v]=dict(total=totals(rows),rows=rows,byGroup={
            k:totals([x for x in rows if x['group']==k]) for k in sorted({r['group'] for r in rows})})
    require(len(browser)==1,'Mixed browser engines')
    transitions=Counter((a['verdict'],b['verdict']) for a,b in zip(
        *(scored[v]['rows'] for v in BUILDS),strict=True))
    return dict(study=meta,reports=reports,versions=scored,transitions=[
        dict(before=k[0],after=k[1],n=c) for k,c in sorted(transitions.items())])


async def run(verify):
    meta=plan()
    path=DEST/'plan.json'
    if not verify and not path.exists():
        write(path,meta)
    require(read(path)==meta,'Study changed')
    cases=check_cases(read(CASES))
    if not verify:
        from playwright.async_api import async_playwright
        sys.path.insert(0,str(HERE.parent/'navigation'))
        from browser import setup,load_fixture
        async with async_playwright() as pw:
            for version in BUILDS:
                out=DEST/(version+'.json')
                if not out.exists():
                    write(out,await collect(pw,version,cases,setup,load_fixture))
    result_path=DEST/'results.json'
    data=result(cases,meta)
    if not verify and not result_path.exists():
        write(result_path,data)
    require(data==read(result_path),'Report drift')
    for version,report in data['versions'].items():
        print(version,report['total'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run',action='store_true')
    mode.add_argument('--verify',action='store_true')
    asyncio.run(run(p.parse_args().verify))
