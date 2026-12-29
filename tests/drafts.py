"""Exercise the installed review panel against an offline application."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/drafts'))
URL='http://localhost/demo/answer'
FORM="""<!doctype html><meta charset=utf-8><form>
<label>First name<input required id=given></label>
<label for=auth>Are you legally authorized to work in Canada?</label>
<select id=auth required><option value="">Select</option><option value="n">No</option><option value="y">Yes</option></select>
<div><label for=one>Studio name</label><input id=one required></div>
<section id=box><label for=two>Preferred medium</label><input id=two required aria-describedby=example>
<span id=example>One short phrase</span></section>
<label>Résumé<input type=file accept=".pdf" id=upload></label>
</form><script>
window.changes=[];window.submits=0;
addEventListener('submit',e=>{e.preventDefault();submits++},true);
addEventListener('input',e=>changes.push(e.target.id),true);
</script>"""
MARK="Unsent <drawing> & artwork"
EDIT="""arg=>{
  window.articles=()=>[...document.querySelectorAll('#review article')];
  window.findCard=title=>articles().find(x=>x.querySelector('h3')?.textContent===title);
  window.second=()=>findCard('Preferred medium');
  window.edit=(card,value)=>{
    const details=card.querySelector('details');
    if(details)details.open=true;
    const answer=card.querySelector('[data-value]');
    answer.value=value;
    answer.dispatchEvent(new Event('input',{bubbles:true}));
  };
  const card=second();
  edit(card,arg);
  card.querySelector('[data-remember]').checked=true;
  card.querySelector('[data-auto]').checked=true;
  card.querySelector('[data-link]').value='firstName';
  const dt=new DataTransfer();
  dt.items.add(new File(['%PDF-1.7'],'fixture.pdf',{type:'application/pdf'}));
  document.querySelector('[data-file]').files=dt.files;
  const send=chrome.runtime.sendMessage.bind(chrome.runtime);
  window.requests=[];
  chrome.runtime.sendMessage=async msg=>{
    requests.push({mode:msg.options.mode,draft:JSON.stringify(msg).includes(arg)});
    return send(msg);
  };
}"""
SUMMARY="""async value=>{
  const card=second(),input=card?.querySelector('[data-value]');
  return {
    visible:!!input,retained:input?.value===value,reopened:!!card?.querySelector('details[open]'),
    warning:!!card?.innerText.includes('Unsaved draft'),
    leaked:document.querySelector('#review').innerHTML.includes('&lt;drawing&gt;'),
    optIn:!!document.querySelector('#review [data-auto]:checked,#review [data-remember]:checked')||
      !![...document.querySelectorAll('#review [data-link]')].some(e=>e.value),
    selected:!!document.querySelector('[data-file]')?.files?.length,
    stored:JSON.stringify(await chrome.storage.local.get(null)).includes(value),
    requests,notified:document.querySelector('#notification').textContent==='Answer confirmed.',
    busy,offline:!navigator.onLine
  }
}"""
OBSERVE="""()=>({
  offline:!navigator.onLine,submits,changes,file:!!upload.files.length,
  given:given.value==='Robin',studio:one.value==='Atelier',decision:auth.value==='n',
  manuallyAnswered:document.querySelector('#two')?.value==='Page edit',
  otherValue:!!document.querySelector('#two')?.value&&two.value!=='Page edit'
})"""
POSITIVE={'filter','rescan','fill','answer','decision','reorder'}
NEGATIVE={
    'title':"two.title='Give a specific role'",
    'description':"example.textContent='Give a project title'",
    'owner':"const p=document.createElement('div');box.appendChild(p);p.appendChild(two)",
    'type':"two.type='url'",
    'required':"two.required=false",
    'readonly':"two.readOnly=true",
    'replaced':"two.replaceWith(two.cloneNode())",
    'hidden':"box.hidden=true",
    'context':"box.insertAdjacentHTML('afterbegin','<h2>Past projects</h2>')",
    'answered':"two.value='Page edit'",
    'twin':"box.insertAdjacentHTML('afterend','<label>Preferred medium<input required></label>')",
}
CASES=sorted(POSITIVE|NEGATIVE.keys()|{'stale','during-focus','change-profile','change-url','leave','reload'})


def correct(key,row):
    panel,page=row['panel'],row['page']
    if (not panel['offline'] or not page['offline'] or panel['busy'] or page['submits'] or page['file']
            or panel['selected'] or panel['stored'] or panel['leaked'] or panel['optIn'] or page['otherValue']):
        return False
    retained=key in POSITIVE
    if any(panel[x]!=retained for x in ['retained','reopened','warning']):
        return False
    if (page['given']!=(key=='fill') or page['studio']!=(key=='answer') or page['decision']!=(key=='decision')
            or page['manuallyAnswered']!=(key=='answered') or panel['notified']!=(key in {'decision','answer'})):
        return False
    events={'answer':['one'],'decision':['auth'],'fill':['given']}
    if page['changes']!=events.get(key,[]):
        return False
    messages=panel['requests']
    if key in ('stale','during-focus'):
        return bool(messages and messages[0]==dict(mode='apply',draft=True)
                    and not any(r['draft'] for r in messages[1:]))
    expected={'filter':[],'rescan':['scan'],'fill':['fill'],'decision':['decide','scan'],
              'answer':['apply','scan'],'change-profile':[],'change-url':[],'leave':[]}
    return [r['mode'] for r in messages]==expected.get(key,['scan']) and not any(r['draft'] for r in messages)


async def attempt(ctx,state,key,load_fixture,ready):
    endpoint,app,ui,fixtures=state
    await ui.goto('about:blank')
    fixtures[URL]=FORM
    await load_fixture(app,URL)
    sw=ctx.service_workers[0]
    await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'Robin'},memory:[]})")
    await ui.goto(endpoint)
    await ui.wait_for_function(ready,polling=25)
    if await ui.evaluate('navigator.onLine'):
        await ctx.set_offline(False)
        await ctx.set_offline(True)
    await ui.wait_for_function('()=>!navigator.onLine',polling=25)
    await ui.evaluate(EDIT,MARK)
    if key=='filter':
        await ui.evaluate("async()=>{await act('filter:profile');await act('filter:pending')}")
    elif key=='answer':
        await ui.evaluate("""async()=>{
          const card=findCard('Studio name');
          edit(card,'Atelier');
          const b=card.querySelector('[data-action^="apply:"]');
          await act(b.dataset.action,b);
        }""")
    elif key=='decision':
        await ui.evaluate("""async()=>{
          const b=document.querySelector('[data-choice] button[data-action$=":No"]');
          await act(b.dataset.action,b);
        }""")
    elif key=='fill':
        await ui.evaluate("()=>act('fill',document.querySelector('[data-action=fill]'))")
    elif key in ('stale','during-focus'):
        script=NEGATIVE['title']
        if key=='during-focus':
            script="two.addEventListener('focus',()=>{"+script+"})"
        await app.evaluate('()=>{'+script+'}')
        await ui.evaluate("""async()=>{
          const b=second().querySelector('[data-action^="apply:"]');
          await act(b.dataset.action,b);
        }""")
    elif key=='leave':
        await ui.evaluate("()=>{navigate('manage');navigate('app')}")
    elif key=='change-profile':
        await sw.evaluate("()=>chrome.storage.local.set({profile:{firstName:'New'}})")
        await ui.wait_for_function("()=>profile.firstName==='New'&&!data",polling=25)
    elif key=='change-url':
        await app.evaluate("()=>history.pushState({},'','/another')")
        await ui.wait_for_function("()=>tab.url.endsWith('/another')&&!data",polling=25)
    else:
        if key in NEGATIVE:
            await app.evaluate('()=>{'+NEGATIVE[key]+'}')
        elif key=='reorder':
            await app.evaluate("()=>box.parentNode.insertBefore(box,one.parentElement)")
        elif key=='reload':
            await load_fixture(app,URL)
            await ui.wait_for_function("()=>!busy&&!data",polling=25)
        await ui.evaluate("()=>act('scan')")
    panel=await ui.evaluate(SUMMARY,MARK)
    page=await app.evaluate(OBSERVE)
    assert ui.url==endpoint and (app.url==URL or key=='change-url' and app.url=='http://localhost/another')
    return dict(panel=panel,page=page)


async def run():
    from playwright.async_api import async_playwright
    sys.path.insert(0,str(ROOT/'bench/navigation'))
    from browser import setup,load_fixture,READY
    async with async_playwright() as pw:
        with tempfile.TemporaryDirectory() as tmp:
            ctx,meta,state=await setup(pw,Path(tmp),EXT)
            try:
                await state[2].route('http*://**/*',lambda rt:rt.abort())
                data=dict(**meta,offline=True,checks={})
                for key in CASES:
                    row=await asyncio.wait_for(attempt(ctx,state,key,load_fixture,READY),60)
                    row['passed']=correct(key,row)
                    data['checks'][key]=row
                    print('PASS' if row['passed'] else 'FAIL',key,row if not row['passed'] else '',flush=True)
                return data
            finally:
                await ctx.close()


if __name__=='__main__':
    assert __debug__
    evidence=asyncio.run(run())
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/(evidence['version']+'.json')).open('x') as file:
        json.dump(evidence,file,ensure_ascii=False,indent=2)
    assert all(r['passed'] for r in evidence['checks'].values())
