"""Time the actual picker calls, separately from full installed-extension and human times."""
import argparse
import asyncio
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ARCHIVE=ROOT/'versions/0.3.2.zip'
LOCK=ROOT/'results/release_qa/0.3.2/lock.json'
WIDGET=HERE.parent/'performance/widgets.html'
TYPES={
    'school':('school--0','School','school','Dove Technical College','Dove Technical College'),
    'discipline':('discipline--0','Discipline','major','Mathematics','Mathematics'),
    'degree':('degree--0','Degree','degree','Bachelor of Science',"Bachelor's Degree"),
    'greenhouse':('candidate-location','Current location','city','Boston','Boston, Massachusetts, United States'),
    'lever':('location-input','Current location','city','Boston','Boston, MA, USA'),
    'ashby':('position','Current location','city','Boston','Boston, MA, US')
}
ARMS=['base','filtered']
SIZES=(8,64,512)
REPEATS=8
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

CALL="""async ([id,key,value])=>{
    const e=document.getElementById(id), geo={city:'Boston',state:'Massachusetts',country:'United States'};
    const picker=key==='city'?FWGeo:FWEdu, f={e,key,value,geo};
    const token={url:location.href,menu:(e,box)=>fieldwork.menuWatch(token,e,box),sameQuestion:()=>true};
    const initial=observe();
    if(initial.values[id].selected||initial.values[id].value||initial.audit.commits.length||
       !picker.handles(f)||navigator.onLine)throw Error('Invalid initial state '+
         JSON.stringify([initial.values[id],initial.audit.commits.length,picker.handles(f),navigator.onLine]));
    const t=performance.now();
    const committed=await picker.pick(f,token,()=>e.isConnected);
    const valid=picker.verified(f);
    const ms=Math.round((performance.now()-t)*100)/100;
    const take=()=>{
        const r=observe();
        const rows=[...document.querySelectorAll('[role=option][data-value]')];
        return {...r.values[id],kept:r.kept,chosen:r.audit.commits.map(c=>c.slice(0,2)),
          optionCount:rows.length,masked:rows.filter(o=>getComputedStyle(o).display==='none').length,
          first:rows.at(0).dataset.value,last:rows.at(-1).dataset.value,
          queries:r.audit.queries.map(c=>c.slice(0,2)),offline:!navigator.onLine,
          changes:[...r.audit.edits,...r.audit.clears,...r.audit.updates,...r.audit.actions,...r.audit.guard]};
    };
    const first=take();
    await new Promise(done=>setTimeout(done,180));
    return {initialURL:initial.url,samePage:initial.url===location.href,committed,valid,ms,first,late:take()};
}"""


def require(ok,why):
    if not ok:
        raise ValueError(why)


def materials():
    items=[Path(__file__),WIDGET,LOCK,ARCHIVE,HERE/'variants.cjs',HERE/'clock.cjs',HERE/'trial.cjs']
    code={}
    with tempfile.TemporaryDirectory() as folder:
        with ZipFile(ARCHIVE) as z:
            require(all(n.startswith('extension/') and '..' not in Path(n).parts for n in z.namelist()),'Bad source')
            z.extractall(folder)
        ext=Path(folder)/'extension'
        lock=json.loads(LOCK.read_bytes())['sources']
        require({p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}==lock,'Build drift')
        for arm in ARMS:
            s=subprocess.check_output(['node','-e',
                "process.stdout.write(JSON.stringify(require('./variants.cjs').sources(...process.argv.slice(1))))",
                str(ext),arm],cwd=HERE)
            modules=json.loads(s)
            code[arm]='\n'.join(modules[k] for k in ('policy','education','geo','engine'))
        require(code['base']!=code['filtered'],'No intervention')
    return code,dict(files={str(p.relative_to(ROOT)):digest(p) for p in items},
                     injected={a:hashlib.sha256(s.encode()).hexdigest() for a,s in code.items()})


def schedule(repeats):
    tasks=[(k,n) for n in SIZES for k in TYPES]
    for rep in range(repeats):
        order=tasks[rep:]+tasks[:rep]
        if rep%2:
            order=order[::-1]
        for k,n in order:
            i=tasks.index((k,n))
            yield dict(rep=rep,kind=k,size=n,position='last' if (rep//2+i)%2 else 'first',
                       exposure='hidden' if (rep//4+i)%2 else 'visible',
                       order=ARMS if (rep+i)%2==0 else ARMS[::-1])


def markup(row):
    k=row['kind']
    uid,title,key,_,label=TYPES[k]
    items=[['alt'+str(i),'Boston, Georgia, USA' if key=='city' else 'Other program '+str(i)]
           for i in range(row['size']-1)]
    if row['exposure']=='hidden':
        # Include a same-label but ineligible identity even for the shortest list.
        items[0]=['alt0',label]
    items.insert(0 if row['position']=='first' else len(items),['approved',label])
    cfg=dict(competitor=label,controls=[dict(kind=k,id=uid,label=title,items=items,onFocus=True)])
    sheet='<style>[role=option][data-value^=alt]{display:none!important}</style>' if row['exposure']=='hidden' else ''
    return WIDGET.read_text().replace('FIXTURE_CONFIG',json.dumps(cfg)).replace('<form>',sheet+'<form>')


def check(row,obs):
    k=row['kind']
    uid,_,key,value,label=TYPES[k]
    chip=k in ('school','degree','discipline','greenhouse')
    expected=dict(value='' if chip else label,label=label if chip else '',selected='approved',
                  invalid=False,open=False,visible=True,connected=True,
                  optionCount=row['size'],masked=row['size']-1 if row['exposure']=='hidden' else 0,
                  first='approved' if row['position']=='first' else 'alt0',
                  last='approved' if row['position']=='last' else 'alt'+str(row['size']-2),
                  kept=['','keep@example.invalid',False],chosen=[[uid,'approved']],offline=True,
                  queries=[[uid,value]] if key=='city' else [],changes=[])
    require(obs['first']==obs['late']==expected,'Wrong or unstable selection '+k)
    require(obs['valid'] is True and obs['committed'] is True and obs['samePage'] is True and
            obs['initialURL']=='about:blank' and type(obs['ms']) in (float,int) and 40<obs['ms']<10000,
            'Unverified outcome or clock')


def stats(measured):
    def dist(name):
        xs=sorted(m[name] for m in measured)
        return dict(median=round(median(xs),2),p95=xs[math.ceil(.95*len(xs))-1])
    ds=[round(m['base']-m['filtered'],2) for m in measured]
    return dict(n=len(ds),baseMs=dist('base'),filteredMs=dist('filtered'),
                medianPairedSavedMs=round(median(ds),2),meanPairedSavedMs=round(sum(ds)/len(ds),2),
                faster=sum(x>0 for x in ds),ties=ds.count(0),slower=sum(x<0 for x in ds))


def summary(records,repeats):
    times=[]
    for record,row in zip(records,schedule(repeats),strict=True):
        require(record['task']==row and [x['arm'] for x in record['readings']]==row['order'],'Trial order changed')
        for obs in record['readings']:
            check(row,obs)
        times.append(row|{obs['arm']:obs['ms'] for obs in record['readings']})
    result=dict(all=stats(times))
    for key in ('size','kind','position','exposure'):
        result[key]={str(k):stats([m for m in times if m[key]==k]) for k in sorted(set(m[key] for m in times))}
    result['byMenu']={str(n):{e:stats([m for m in times if m['size']==n and m['exposure']==e])
                              for e in ('visible','hidden')} for n in SIZES}
    return result


def verify(path):
    doc=json.loads(path.read_bytes())
    require(doc['materials']==materials()[1] and doc['repeats']==REPEATS and doc['browser'],'Protocol mismatch')
    require(summary(doc['pairs'],REPEATS)==doc['summary'],'Result mismatch')
    print('Verified',doc['summary']['all'])


async def run(path,pilot):
    from playwright.async_api import async_playwright
    require(not path.exists(),'Output already exists')
    code,info=materials()
    repeats=1 if pilot else REPEATS
    records=[]
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking'])
        try:
            ctx=await browser.new_context(service_workers='block')
            await ctx.route('**/*',lambda route:route.abort())
            page=await ctx.new_page()
            await ctx.set_offline(True)
            for row in schedule(repeats):
                print(row['rep'],row['kind'],row['size'],flush=True)
                uid,_,key,value,_=TYPES[row['kind']]
                readings=[]
                for arm in row['order']:
                    await page.goto('about:blank')
                    await page.set_content(markup(row))
                    # Some fresh renderers inherit the old online indicator.
                    # All requests remain blocked while resetting that flag.
                    if await page.evaluate('navigator.onLine'):
                        await ctx.set_offline(False)
                        await ctx.set_offline(True)
                    await page.wait_for_function('()=>!navigator.onLine',timeout=3000)
                    await page.add_script_tag(content=code[arm])
                    obs=await page.evaluate(CALL,[uid,key,value])
                    check(row,obs)
                    readings.append(dict(arm=arm,**obs))
                records.append(dict(task=row,readings=readings))
            doc=dict(materials=info,browser=browser.version,pairs=records,repeats=repeats,
                     summary=summary(records,repeats))
        finally:
            await browser.close()
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x') as f:
        json.dump(doc,f,separators=(',',':'))
        f.write('\n')
    if not pilot:
        verify(path)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',action='store_true')
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--out',type=Path)
    group.add_argument('--verify',type=Path)
    a=p.parse_args()
    if a.verify:
        verify(a.verify)
    else:
        asyncio.run(run(a.out,a.pilot))
