"""Offline installed Chromium. Focus the correct document, even with colliding field IDs."""
import argparse
import asyncio
import json
from pathlib import Path
import tempfile
from playwright.async_api import async_playwright
from browser import READY, NEXT, HOST, ROOT, HERE, digest, setup, load_fixture

# Both documents deliberately use q0, q1 and q2. Command receipts are relative to
# the document, so checking just an element ID cannot pass this test.
TOP=HOST+'/nav/top'
CHILD=HOST+'/nav/child'
CAPTURE="""()=>{
 const controls=()=>[...document.querySelectorAll('input,textarea,select,[role=radio]')]
   .map(e=>[e.id,e.value,e.getAttribute('aria-checked'),e.getAttribute('aria-valuetext')]);
 const snapshot=JSON.stringify(controls());
 const events={writes:0,focus:[],settled:[]};
 const listener=e=>{events.writes++};
 const focused=e=>{if(e.target instanceof Element&&e.target.tagName!=='IFRAME')events.focus.push(e.target.id)};
 const settled=e=>{if(e.target instanceof Element&&e.target.tagName!=='IFRAME')events.settled.push(e.target.id)};
 addEventListener('input',listener,true);addEventListener('change',listener,true);
 // A synchronous redirect in an onfocus handler can prevent the original
 // element from receiving focusin. Capture both event streams independently.
 addEventListener('focus',focused,true);addEventListener('focusin',settled,true);
 window.finish=()=>{
   removeEventListener('input',listener,true);removeEventListener('change',listener,true);
   removeEventListener('focus',focused,true);removeEventListener('focusin',settled,true);
   return {...events,active:document.activeElement?.id||'',unchanged:JSON.stringify(controls())===snapshot,
           offline:!navigator.onLine,submits:window.submits,trustedInputs:window.trustedInputs};
 };
}"""
# Only used for functional tests. The paired timing runner leaves the
# transport untouched. Corrupt the response AFTER the worker finishes.
INSTRUMENT="""mode=>{
 const send=chrome.runtime.sendMessage.bind(chrome.runtime);
 const {fields}=data;
 const documents=Object.fromEntries(fields.filter(f=>f.label.startsWith('Project detail '))
     .map(f=>[f.documentId,f.label.split(' ')[2]]));
 window.called=[];
 chrome.runtime.sendMessage=async msg=>{
   const o=msg.options;
   called.push({doc:documents[o.documentId]||'missing',mode:o.mode,
     profile:Object.keys(msg.profile).length,memory:o.memory?.length||0,suggest:!!o.localSuggestions,
     size:o.ids?.length||1});
   const r=await send(msg);
   if(mode==='cancelled'||mode==='interrupted')return {...r,[mode]:true,fields:[]};
   if(mode==='wrong-doc')return {...r,fields:[{...r.fields[0],documentId:'other'}]};
   if(mode==='wrong-id')return {...r,fields:[{...r.fields[0],id:'9999'}]};
   if(mode==='bad-status')return {...r,fields:[{...r.fields[0],status:'missing'}]};
   if(mode==='partial')return {...r,fields:r.fields.slice(0,1)};
   if(mode==='no-envelope')return {fields:r.fields};
   if(mode==='wrong-frame')return {...r,fields:r.fields.map(f=>({...f,frameId:99}))};
   return r;
 };
 if(mode==='missing-doc')delete fields.find(f=>f.label==='Project detail A 0').documentId;
}"""
PRESS="""async twice=>{
 const button=document.querySelector('[data-action=nextRequired]');
 const note=document.querySelector('#notification');
 called.length=0;
 const old=guideAfter;
 note.textContent='';
 button.click();
 if(twice)button.click();
 for(let i=0;i<1000;i++){
   await new Promise(r=>setTimeout(r,10));
   if(!guiding&&note.textContent)return {text:note.textContent,advanced:guideAfter!==old,calls:called};
 }
 throw Error('Missing notification');
}"""
CASES={
    # Manual answers, control expected in focus, UI response, expected document requests
    'first':('', 'A0','focused','A'),
    'skips-typed':('A0 A1','A2','focused','A'),
    'cross':('A0 A1 A2 B0','B1','focused','AB'),
    'all':('A0 A1 A2 B0 B1 B2','','empty','AB'),
    'invalid':('A0 A1 A2 B0','A1','focused','A'),
    'cleared':('A0 A1 A2 B0','A1','focused','A'),
    'blank-spaces':('A0 A1 A2','A1','focused','A'),
    'wrap':('A1 A2 B0 B1 B2','A0','focused','ABA'),
    'wrap-cross':('A1 A2','B0','focused','AB'),
    'twice':('', 'A0','focused','A'),
    'stale':('A0 A1 A2','','changed','A'),
    'child-url':('A0 A1 A2','','changed','AB'),
    'removed':('A0 A1 A2','','changed','A'),
    'redirect':('', 'A2','redirect','A'),
    'missing-doc':('', '','changed',''),
    'bad-status':('A0 A1 A2','','changed','A'),
    'partial':('A0 A1 A2','','changed','A'),
    'wrong-id':('', 'A0','changed','A'),
    'wrong-doc':('', 'A0','changed','A'),
    'interrupted':('A0 A1 A2','','stop','A'),
    'cancelled':('A0 A1 A2','','stop','A'),
    'no-envelope':('A0 A1 A2','','changed','A'),
    'wrong-frame':('A0 A1 A2','','changed','A'),
    'new-form':('','','changed','A'),
    'new-name':('','','changed','A'),
    'late-redirect':('', 'A2','redirect','A'),
    'late-owner':('', 'A0','changed','A'),
    'cleared-automatic':('A0 A1 A2 B0 B1 B2','Aname','focused','A'),
    'combo-query':('A0','A0','focused','A'),
    'combo-chosen':('A0','A1','focused','A'),
    'combo-open':('A0','A0','focused','A'),
    'group-empty':('','A0','focused','A'),
    'group-chosen':('','A1','focused','A'),
    'group-invalid':('','A0','focused','A'),
}


def layout(tag,name=''):
    parts=['<!doctype html><meta charset="utf-8"><form>']
    if tag=='A':
        parts.append('<label>First name<input id=name required></label>')
    for i in range(3):
        if tag=='A' and i==0 and name.startswith('combo-'):
            parts.append('<div><label for=q0>Project detail A 0</label><input role=combobox aria-expanded=false id=q0 required></div>')
            continue
        if tag=='A' and i==0 and name.startswith('group-'):
            parts.append('<div role=radiogroup aria-label="Project detail A 0" aria-required=true>'
                         '<div role=radio id=q0 tabindex=0 aria-checked=false onclick="this.setAttribute(\'aria-checked\',\'true\')">No</div>'
                         '<div role=radio tabindex=-1 aria-checked=false>Yes</div></div>')
            continue
        parts.append(f'<div><label for=q{i}>Project detail {tag} {i}</label><textarea id=q{i} required></textarea></div>')
    parts.append("""</form><script>
        window.submits=0;window.trustedInputs=0;
        addEventListener('submit',e=>{e.preventDefault();submits++},true);
        addEventListener('input',e=>{if(e.isTrusted)trustedInputs++},true);
        </script>""")
    if tag=='A':
        parts.append(f'<iframe src="{CHILD}" id=child title="More questions"></iframe>')
    return ''.join(parts)


def good(name,trial):
    typed,target,status,route=CASES[name]
    calls=trial['calls']
    if ''.join(c['doc'] for c in calls)!=route or any(
        c['profile'] or c['memory'] or c['suggest'] or c['mode']!='focus' for c in calls):
        return False
    for doc,proof in trial['frames'].items():
        expected=sum(q.startswith(doc) for q in typed.split())
        if (proof['writes'] or proof['submits'] or not proof['offline'] or not proof['unchanged']
                or proof['trustedInputs']<expected):
            return False
    a,b=trial['frames']['A'],trial['frames']['B']
    active=('Aname' if a['active']=='name' else 'A'+a['active'][1:] if a['active'].startswith('q') else
            'B'+b['active'][1:] if a['active']=='child' and b['active'].startswith('q') else '')
    def stream(key):
        return [k+(v[1:] if v.startswith('q') else v) for k in ('A','B') for v in trial['frames'][k][key]]
    focus,arrived=stream('focus'),stream('settled')
    expected=[target] if target else []
    if arrived!= (['A0','A2'] if name=='late-redirect' else expected):
        return False
    if active!=target or focus!=(['A0','A2'] if status=='redirect' else expected):
        return False
    if trial['advanced']!=(status=='focused' and name!='wrap'):
        return False
    message=trial['text']
    if status=='focused':
        return message==('First name' if target=='Aname' else 'Project detail '+target[0]+' '+target[1])
    if status=='changed':
        return 'changed' in message.lower() and 'scan' in message.lower()
    return message.startswith({'empty':'No more empty','redirect':'Focus moved','stop':'Navigation stopped'}[status])


async def attempt(state,name):
    endpoint,app,ui,fixtures=state
    fixtures.update({TOP:layout('A',name),CHILD:layout('B')})
    await ui.goto('about:blank')
    await load_fixture(app,TOP)
    child=app.frame(url=CHILD)
    assert child and not await child.evaluate('navigator.onLine')
    frames={'A':app,'B':child}
    await ui.goto(endpoint)
    await ui.wait_for_function(READY,polling=25)
    await ui.evaluate("()=>document.querySelector('[data-action=fill]').click()")
    await ui.wait_for_function(NEXT,polling=25)
    assert await app.locator('#name').input_value()=='Robin'
    assert await ui.evaluate('()=>data.fields.filter(manualRequired).length')==6
    await ui.evaluate(INSTRUMENT,name)
    if name.startswith('wrap'):
        assert (await ui.evaluate(PRESS,False))['text']=='Project detail A 0'
    for key in CASES[name][0].split():
        await frames[key[0]].locator('#q'+key[1]).fill('No')
    if name=='invalid':
        await app.locator('#q1').evaluate("e=>e.setAttribute('aria-invalid','true')")
    elif name in ('cleared','blank-spaces'):
        await app.locator('#q1').fill('' if name=='cleared' else '   ')
    elif name=='stale':
        await app.locator('[for=q1]').evaluate("e=>e.textContent='Different question'")
    elif name=='removed':
        await app.locator('#q1').evaluate("e=>e.remove()")
    elif name=='child-url':
        await child.evaluate("()=>history.replaceState({},'',location.pathname+'#changed')")
    elif name=='redirect':
        await app.evaluate("()=>document.querySelector('#q0').onfocus=()=>document.querySelector('#q2').focus()")
    elif name=='late-redirect':
        await app.evaluate("()=>document.querySelector('#q0').onfocus=()=>setTimeout(()=>document.querySelector('#q2').focus(),0)")
    elif name in ('new-form','late-owner'):
        await app.evaluate("""late=>{
          const next=document.createElement('form');next.id='next';document.body.appendChild(next);
          const q=document.querySelector('#q0'),move=()=>q.setAttribute('form','next');
          if(late)q.onfocus=()=>queueMicrotask(move);
          else move();
        }""",name=='late-owner')
    elif name=='new-name':
        await app.locator('#q0').evaluate("e=>e.name='other'")
    elif name=='cleared-automatic':
        await app.locator('#name').fill('')
    elif name in ('combo-chosen','combo-open'):
        await app.locator('#q0').evaluate("""(e,opened)=>{
          e.setAttribute('aria-valuetext','No');e.setAttribute('aria-expanded',String(opened))
        }""",name=='combo-open')
    elif name in ('group-chosen','group-invalid'):
        await app.locator('#q0').click()
        assert await app.locator('#q0').get_attribute('aria-checked')=='true'
        if name=='group-invalid':
            await app.locator('[role=radiogroup]').evaluate("e=>e.setAttribute('aria-invalid','true')")
    await child.evaluate('()=>document.activeElement?.blur()')
    await app.evaluate('()=>document.activeElement?.blur()')
    for frame in frames.values():
        await frame.evaluate(CAPTURE)
    result=await ui.evaluate(PRESS,name=='twice')
    await app.wait_for_timeout(120)
    result['frames']={k:await f.evaluate('()=>finish()') for k,f in frames.items()}
    assert app.url==TOP and ui.url==endpoint and child.url==CHILD+('#changed' if name=='child-url' else '')
    return result


async def run(path,source):
    if not __debug__ or path.exists():
        raise ValueError('Use a new destination and normal Python')
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ctx,build,state=await setup(pw,Path(tmp),source)
            rows={}
            try:
                for name in CASES:
                    row=rows[name]=await attempt(state,name)
                    row['passed']=good(name,row)
                    print('PASS' if row['passed'] else 'FAIL',name,row if not row['passed'] else '',flush=True)
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('x') as file:
                    json.dump(dict(build=build,runner=digest(Path(__file__)),fixture=digest(HERE/'browser.py'),
                                   checks=rows),file,sort_keys=True,indent=2)
                assert all(r['passed'] for r in rows.values())
            finally:
                await ctx.close()


def verify(path):
    data=json.loads(path.read_text())
    assert __debug__ and data['runner']==digest(Path(__file__)) and data['fixture']==digest(HERE/'browser.py')
    ext=ROOT/'extension'
    assert data['build']['sources']=={p.relative_to(ext).as_posix():digest(p) for p in ext.rglob('*') if p.is_file()}
    assert data['checks'].keys()==CASES.keys()
    for name,row in data['checks'].items():
        assert row['passed'] and good(name,row),name
    print('Verified',len(CASES),'two-document Chromium checks')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'extension')
    args=parser.add_mutually_exclusive_group(required=True)
    args.add_argument('--out',type=Path)
    args.add_argument('--verify',type=Path)
    a=parser.parse_args()
    if a.verify:
        verify(a.verify)
    else:
        asyncio.run(run(a.out,a.source))
