"""Test explicit month precision and institution plus campus aliases in offline Chromium."""
import argparse
import asyncio
from contextlib import AsyncExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'navigation'))
ARCHIVE=ROOT/'versions/0.3.3.zip'
LOCK=ROOT/'results/release_qa/0.3.3/lock.json'
HOST='https://fixture.invalid'
SCHOOL='The University of Example at Springfield'
MATCH='University of Example - Springfield'
OTHER='University of Example - Shelbyville'
DECOY='Example State University'
DATE='What is your expected graduation date (MM/YYYY)?'
PATTERN='[0-9]{2}/[0-9]{4}'
PROFILE=dict(student=True,expectedGraduation='2028-05',
             education=[dict(school=SCHOOL,startDate='2024-09',endDate='2028-05',major='Physics',
                             degree='Bachelor of Science')])
CASES=[
    ('exact',SCHOOL),('alias',MATCH),('reversed',MATCH),('different',''),('duplicate',''),
    ('same-campus-duplicate',''),('changed-campus',''),('late-duplicate',''),('filter',MATCH),
    ('invalid-search',SCHOOL),('plain-date','05/2028'),('pattern','05/2028'),('escaped-pattern','05/2028'),('iso','2028-05'),
    ('day',''),('conflict',''),('unmarked',''),('calendar',''),('focus-day',''),('shortened','')]
SCHOOLS={name for name,_ in CASES[:10]}
FORM='''<!doctype html><meta charset="utf-8"><form><fieldset><legend>Education</legend>'''
END='''</fieldset></form><script>
window.trace={picked:[],submits:0,queries:0,typed:[]};
addEventListener('submit',e=>{e.preventDefault();trace.submits++},true);
</script>'''
MENU="""<label for="school--0">School</label><div class="select__control">
<input aria-required="true" id="school--0" class="select__input" role="combobox" aria-expanded="false" aria-controls="campuses">
</div><input type=hidden id=choice name=selectedSchool><div role="listbox" id="campuses" hidden></div>"""
MENU_JS="""<script>
 const box=document.querySelector('[role=listbox]'),e=document.querySelector('input');
 function display(rows){
   e.setAttribute('aria-expanded','true');box.hidden=false;box.replaceChildren();
   for(const [i,name] of rows.entries()){
     const option=document.createElement('div');
     option.id='row-'+i;option.setAttribute('role','option');option.textContent=name;
     option.onmousedown=ev=>{
       ev.preventDefault();
       trace.picked.push([name,i]);
       document.querySelector('#choice').value='fixture-'+i;
       const node=document.createElement('span');
       node.className='select__single-value';node.textContent=name;e.parentNode.prepend(node);
       e.value='';e.setAttribute('aria-expanded','false');box.hidden=true;
     };
     box.appendChild(option);
   }
 }
 e.onfocus=()=>{
   display(mode==='filter'?[rows[0]]:rows);
   if(mode==='late-duplicate')setTimeout(()=>display([...rows,rows[1]]),35);
   if(mode==='changed-campus')setTimeout(()=>display([rows[0],rows[2]]),35);
 };
 e.oninput=()=>{if(e.value){trace.queries++;if(mode==='filter')setTimeout(()=>display(rows),30)}};
</script>"""
FIRE="""async ({profile,mode,url,preview})=>{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(tab.url!==url)throw Error('Wrong fixture');
 const r=await fieldworkRun(tab.id,profile,{mode,targetURL:url,preview});
 return {healthy:r.frames===1&&!r.errors.length&&!r.blocked.length&&!r.cancelled&&!r.interrupted&&!r.blockedSubmission,
         preview:r.fields.map(({id,documentId})=>({id,documentId})),
         fields:r.fields.map(({key,status,reason})=>({key,status,reason}))};
}"""
READ="""()=>({...trace,
  answer:document.querySelector('.select__single-value')?.textContent||document.querySelector('input').value,
  valid:document.querySelector('input').validity.valid,stored:document.querySelector('#choice')?.value||'',
  offline:!navigator.onLine})"""
digest=lambda f:sha256(f.read_bytes()).hexdigest()


def need(ok,why):
    if not ok:
        raise ValueError(why)


def markup(mode):
    if mode in SCHOOLS:
        rows={'different':[DECOY,OTHER], 'exact':[SCHOOL,OTHER],'invalid-search':[SCHOOL,OTHER],'reversed':[MATCH,OTHER,DECOY],
              'duplicate':[DECOY,MATCH,MATCH],'same-campus-duplicate':[MATCH,SCHOOL,OTHER]}.get(mode,[DECOY,MATCH,OTHER])
        # Keep the first pilot's invalid, natively required search box as a separate negative.
        menu=MENU.replace('<input aria-required','<input required aria-required') if mode=='invalid-search' else MENU
        return FORM+menu+END+'<script>const rows='+json.dumps(rows)+',mode='+json.dumps(mode)+'</script>'+MENU_JS
    label={'iso':'Expected graduation date (YYYY-MM)','unmarked':'Expected graduation date'}.get(mode,DATE)
    attrs={'day':'pattern="[0-9]{2}/[0-9]{2}/[0-9]{4}" placeholder="MM/DD/YYYY"',
           'plain-date':'','conflict':f'pattern="{PATTERN}" placeholder="YYYY-MM"',
           'iso':'pattern="[0-9]{4}-[0-9]{2}"','escaped-pattern':r'pattern="^\d{2}\/\d{4}$"',
           'calendar':f'class="datePicker" pattern="{PATTERN}"'}.get(mode,f'pattern="{PATTERN}"')
    hook={'focus-day':"e.title='Use full date including day'",
          'shortened':"e.maxLength=4"}.get(mode,'')
    return (FORM+f'<label for="q">{label}</label><input type="text" id="q" required {attrs}>'+END+
            "<script>const e=document.querySelector('input');e.oninput=()=>trace.typed.push(e.value);"
            "e.onfocus=()=>{"+hook+"}</script>")


def stage(work):
    with ZipFile(ARCHIVE) as z:
        files=json.loads(LOCK.read_text())['sources']
        need(sorted(k for k in z.namelist() if not k.endswith('/'))==sorted('extension/'+k for k in files),'Bad archive')
        z.extractall(work)
    base=work/'extension'
    def signature(d):
        return {str(k.relative_to(d)):digest(k) for k in sorted(d.rglob('*')) if k.is_file()}
    need(signature(base)==files,'Changed QA inputs')
    changes=work/'changes'
    changes.mkdir()
    subprocess.run(['node',HERE/'variant.cjs',base,changes],check=True)
    updated=shutil.copytree(base,work/'variant')
    for f in changes.iterdir():
        shutil.copyfile(f,updated/f.name)
    return {'frozen':base,'candidate':updated},dict(frozen=files,candidate=signature(updated))


def proof():
    paths=[Path(__file__),HERE/'variant.cjs',HERE/'check.cjs',HERE.parent/'navigation/browser.py',
           HERE.parent/'navigation/protocol.py',ARCHIVE,LOCK]
    return {str(f.relative_to(ROOT)):digest(f) for f in paths}


def summarize(rows):
    order=[(m,a) for i,(m,_) in enumerate(CASES)
           for a in (('frozen','candidate') if i%2==0 else ('candidate','frozen'))]
    need([(r['task'],r['arm']) for r in rows]==order,'Wrong assignment')
    counts={k:dict(correct=0,missed=0,unexpected=0,invalidVerified=0,validationStops=0,queries=0) for k in ('frozen','candidate')}
    for r in rows:
        task,arm=r['task'],r['arm']
        expected=dict(CASES)[task]
        before,after,late=(r[k] for k in ('before','after','late'))
        need(all(x['offline'] and x['submits']==0 for x in (before,after,late)),'Outside guard')
        need(r['healthy'] and r['samePage'] and not before['answer'] and not before['stored'] and not before['picked'] and
             not before['typed'] and before['queries']==0 and late==after,'Unstable or incomplete trial')
        d=counts[arm]
        d['queries']+=late['queries']
        receipt=any(x['status']=='filled' for x in r['filled'])
        if task in SCHOOLS:
            # Require agreement between label, the exact row and the surrogate local form value.
            index=0 if task in ('exact','reversed','invalid-search') else 1
            if late['answer']:
                need(late['picked']==[[late['answer'],index]] and late['stored']=='fixture-'+str(index),'Wrong row ID')
            else:
                need(not late['picked'] and not late['stored'],'Unexpected school write')
        if task=='invalid-search':
            need(not late['valid'] and late['answer']==expected and not receipt and
                 any(x['status']=='review' and x['reason']=='Form validation failed' for x in r['filled']),
                 'Visible school escaped native validation')
            d['validationStops']+=1
            continue
        if late['answer']!=expected:
            d['unexpected' if late['answer'] else 'missed']+=1
        elif expected and not late['valid']:
            d['unexpected']+=1
        else:
            d['correct']+=1
        edits=[x[0] for x in late['picked']] if task in SCHOOLS else late['typed']
        if receipt!=bool(late['answer']) or edits!=([late['answer']] if late['answer'] else []):
            d['invalidVerified']+=1
        if arm=='candidate':
            need(late['answer']==expected and (not expected or late['valid']) and not d['invalidVerified'],
                 'Candidate failure at '+task+': '+str((r['preview'],r['filled'],late)))
    return counts


async def trial(state,load_fixture,arm,task):
    _,app,_,fixtures=state
    url=HOST+'/'+task
    fixtures[url]=markup(task)
    await load_fixture(app,url)
    worker=app.context.service_workers[0]
    args=dict(profile=PROFILE,url=url)
    preview=await worker.evaluate(FIRE,args|dict(mode='scan'))
    before=await app.evaluate(READ)
    filled=await worker.evaluate(FIRE,args|dict(mode='fill',preview=preview['preview']))
    await app.evaluate('()=>document.activeElement?.blur()')
    after=await app.evaluate(READ)
    await app.wait_for_timeout(390)
    late=await app.evaluate(READ)
    return dict(task=task,arm=arm,before=before,after=after,late=late,preview=preview['fields'],
                filled=filled['fields'],healthy=preview['healthy'] and filled['healthy'],samePage=app.url==url)


async def run(path):
    from playwright.async_api import async_playwright
    import browser
    browser.HOST=HOST
    need(not path.exists(),'Choose a fresh output')
    doc=dict(inputs=proof(),rows=[])
    async with async_playwright() as pw,AsyncExitStack() as active:
        work=Path(active.enter_context(tempfile.TemporaryDirectory()))
        contexts={}
        sources,doc['versions']=stage(work)
        for arm,ext in sources.items():
            ctx,meta,state=await browser.setup(pw,work/('trial-'+arm),ext)
            active.push_async_callback(ctx.close)
            need(meta['sources']==doc['versions'][arm],'Different installed files')
            need(doc.setdefault('browser',meta['browser'])==meta['browser'],'Browser mismatch')
            contexts[arm]=state
        for n,(task,_) in enumerate(CASES):
            for arm in list(contexts)[::1 if n%2==0 else -1]:
                print(task,arm,flush=True)
                row=await trial(contexts[arm],browser.load_fixture,arm,task)
                doc['rows'].append(row)
                print(row['late']['answer'] or '--',str(row['filled'])[:120],flush=True)
    doc['summary']=summarize(doc['rows'])
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:
        json.dump(doc,f,indent=1)
    verify(path)


def verify(path):
    doc=json.loads(path.read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        _,versions=stage(Path(tmp))
    need(doc['inputs']==proof() and doc['versions']==versions and doc['browser'],'Sources changed')
    need(summarize(doc['rows'])==doc['summary'],'Unexpected outcome')
    print(doc['summary'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    action=cli.add_mutually_exclusive_group(required=True)
    action.add_argument('--out',type=Path)
    action.add_argument('--verify',type=Path)
    args=cli.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        asyncio.run(run(args.out))
