"""Verify explicit eligibility answers in the installed panel. All forms are local."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
EXT=Path(os.environ.get('FIELDWORK_EXTENSION',ROOT/'extension'))
OUT=Path(os.environ.get('FIELDWORK_OUTPUT',ROOT/'.tmp/choices'))
URL='http://localhost/demo/eligibility'
FORM="""<!doctype html><meta charset="utf-8"><form>
<label>First name<input required id=given></label>
<label for=auth id=ask>Are you legally authorized to work in Canada?</label>
<select id=auth required><option value="">Select</option><option value="n">No</option><option value="y">Yes</option></select>
<fieldset><legend>Do you need visa sponsorship now?</legend>
<label><input type=radio required name=group id=sy value=yes>Yes</label>
<label><input type=radio name=group id=sn value=no>No</label></fieldset>
<div><label>Will you require sponsorship in the future? *</label><div>
<button type=button id=ty data-option=yes aria-pressed=false>Yes</button>
<button type=button id=tn data-option=no aria-pressed=false>No</button>
</div></div>
<label>Do you consent to a review of your application?<input type=checkbox id=agree required></label>
<label>Project title<input id=title required></label></form>
<script>
window.trace=[];window.submits=0;
for(const b of document.querySelectorAll('[data-option]'))b.onclick=()=>{
  trace.push(b.id);
  for(const el of b.parentElement.children)el.setAttribute('aria-pressed',el===b?'true':'false');
};
addEventListener('submit',e=>{e.preventDefault();submits++},true);
addEventListener('input',e=>trace.push(e.target.id),true);
</script>"""
KEY='.decisions article[data-question]'
OBSERVE="""()=>({trace,submits,offline:!navigator.onLine,
    selection:auth.value,radio:document.querySelector('input[type=radio]:checked')?.id||'',
    toggles:[...document.querySelectorAll('[data-option][aria-pressed=true]')].map(b=>b.id),
    touchedOther:!!(agree.checked||given.value||document.querySelector('#title').value)
})"""
CHECK="""async()=>({
  success:!document.querySelector('#notification').hidden&&document.querySelector('#notification').textContent==='Answer confirmed.',
  notice:!document.querySelector('#notification').hidden&&/stopped|not verify/i.test(document.querySelector('#notification').textContent),
  lost:/earlier answer/i.test(document.querySelector('#warning').textContent),
  receipts:document.querySelectorAll('[data-receipt]').length,
  verified:data?.fields.filter(x=>x.status==='filled').length||0,
  open:document.querySelectorAll('.decisions article[data-question]').length,
  stored:!!(await chrome.storage.local.get('memory')).memory?.length,
  overflow:document.documentElement.scrollWidth>innerWidth,
  focused:document.activeElement?.id||'',
  focusReceipt:!!document.activeElement?.hasAttribute('data-receipt'),
  dependent:!!data?.fields.some(f=>f.label==='Additional project information'&&f.status==='review'),
  requests,busy
})"""
# Pause delivery only after the engine has done its own validation. The next
# read is always a fresh browser scan, never a stored or mocked result.
WIRE="""hold=>{
  const send=chrome.runtime.sendMessage.bind(chrome.runtime);
  window.pending=false;window.requests=[];
  chrome.runtime.sendMessage=async msg=>{
    requests.push(msg.options.mode);
    const result=await send(msg);
    if(hold&&msg.options.mode==='decide'){
      window.pending=true;
      await new Promise(ok=>window.release=()=>{window.pending=false;ok()});
      hold=false;
    }
    return result;
  };
}"""
LATE={
    'clear':"auth.selectedIndex=0",
    'flip':"auth.value='n'",
    'invalid':"auth.setCustomValidity('Needs attention')",
    'rename':"ask.textContent='Are you legally authorized to work in India?'",
    'replace':"const c=auth.cloneNode(true);c.value='y';auth.replaceWith(c)",
    'new-helper':"auth.setAttribute('aria-describedby','info')",
    'double':"tn.setAttribute('aria-pressed','true')",
    'peer':"sy.setAttribute('aria-invalid','true')",
    'dependent':"agree.closest('label').insertAdjacentHTML('afterend','<label>Additional project information<input required></label>')",
    'outside-focus':"",
    'stop':"",
}
STREAM=['keyboard','pointer-then-keys','reverse-answers','repeat-held','changed-earlier']
CASES=[*STREAM,'inert-input',*LATE]
STEADY={'outside-focus','dependent'}


def correct(key,r):
    page,ui=r['page'],r['panel']
    if (not page['offline'] or page['submits'] or page['touchedOther'] or ui['busy'] or ui['stored']
            or ui['overflow'] or not r['initial'] or ui['success']):
        return False
    if key=='inert-input':
        return (not page['trace'] and not page['selection'] and not page['radio'] and not page['toggles']
                and not ui['requests'] and not ui['verified'] and ui['open']==3)
    if key in STREAM:
        rev=key=='reverse-answers'
        lost=key=='changed-earlier'
        return (page['trace']==(['auth','sy','tn'] if rev else ['auth','sn','ty']) and
                page['selection']==('' if lost else 'n' if rev else 'y') and
                page['radio']==('sy' if rev else 'sn') and page['toggles']==(['tn'] if rev else ['ty']) and
                ui['requests']==['decide','scan']*3 and ui['verified']==ui['receipts']==(2 if lost else 3) and
                r['focus']==[True]*5 and ui['open']==int(lost) and ui['lost']==lost and not ui['notice'])
    target='ty' if key=='double' else 'sn' if key=='peer' else 'auth'
    if (page['trace']!=[target] or page['selection']!=('' if target!='auth' or key=='clear' else 'n' if key=='flip' else 'y')
            or page['radio']!=('sn' if target=='sn' else '')
            or page['toggles']!=(['ty','tn'] if target=='ty' else [])):
        return False
    return (ui['requests']==(['decide','cancel'] if key=='stop' else ['decide','scan']) and
            ui['verified']==ui['receipts']==int(key in STEADY) and ui['notice']==(key not in STEADY) and
            ui['dependent']==(key=='dependent') and (key!='outside-focus' or ui['focused']=='settings'))


async def attempt(ctx,state,key,load_fixture,ready):
    endpoint,app,ui,fixtures=state
    await ui.goto('about:blank')
    fixtures[URL]=FORM
    await load_fixture(app,URL)
    await ui.set_viewport_size(dict(width=280 if key=='reverse-answers' else 342,height=900))
    await ui.goto(endpoint)
    await ui.wait_for_function(ready,polling=25)
    initial=await ui.evaluate("""()=>document.querySelectorAll('[data-choice] button[data-action^="decide:"]').length===6&&
      document.querySelectorAll('.decisions [data-question]').length===3&&
      !document.querySelector('.decisions :is(input,select,[aria-pressed=true])')&&
      [...document.querySelectorAll('.decisions h3')].map(h=>h.textContent.split(' ')[0]).join(',')==='Are,Do,Will'&&
      document.documentElement.scrollWidth<=innerWidth""")
    assert initial,await ui.locator('#review').inner_text()
    await ui.evaluate(WIRE,key in LATE)
    focus=[]
    async def wait(n):
        await ui.wait_for_function('n=>!busy&&requests.length>=n',arg=n,polling=20)
    cards=ui.locator(KEY)
    if key in STREAM:
        rev=key=='reverse-answers'
        await cards.first.focus()
        if key=='pointer-then-keys':
            await cards.first.get_by_role('button',name='Yes',exact=True).click()
        elif key=='repeat-held':
            await ui.keyboard.down('y')
            await ui.keyboard.down('y')
        else:
            await ui.keyboard.press('n' if rev else 'y')
        await wait(2)
        if key=='repeat-held':
            await ui.keyboard.down('y')
            await ui.keyboard.up('y')
        focus.append(await ui.evaluate("()=>document.activeElement.hasAttribute('data-receipt')"))
        for index,letter in enumerate('yn' if rev else 'ny',start=1):
            if index==2 and key=='changed-earlier':
                await app.evaluate("()=>auth.selectedIndex=0")
            await ui.keyboard.press('Tab')
            focus.append(await ui.evaluate("()=>document.activeElement===document.querySelector('.decisions article[data-question]')"))
            await ui.keyboard.press(letter)
            await wait(2*(index+1))
            focus.append(await ui.evaluate("()=>document.activeElement.hasAttribute('data-receipt')"))
    elif key=='inert-input':
        await cards.first.focus()
        await ui.keyboard.press('Shift+y')
        await ui.keyboard.press('Control+n')
        await cards.first.evaluate("""e=>{
          e.dispatchEvent(new KeyboardEvent('keydown',{key:'y',bubbles:true}));
          e.querySelector('button').click();
        }""")
        await ui.locator('#settings').focus()
        await ui.keyboard.press('y')
        await ui.locator('#review [data-value]').first.evaluate("e=>{e.closest('details').open=true;e.focus()}")
        await ui.keyboard.press('n')
        await ui.wait_for_timeout(350)
    else:
        target=2 if key=='double' else 1 if key=='peer' else 0
        await cards.nth(target).focus()
        await ui.keyboard.press('n' if key=='peer' else 'y')
        await ui.wait_for_function('()=>window.pending',polling=20)
        if LATE[key]:
            await app.evaluate('()=>{'+LATE[key]+'}')
        elif key=='outside-focus':
            await ui.locator('#settings').focus()
        elif key=='stop':
            await ui.evaluate("()=>document.querySelector('[data-action=cancel]').click()")
            await ui.wait_for_function("()=>requests.includes('cancel')",polling=25)
        await ui.evaluate("()=>release()")
        await wait(2)
    assert app.url==URL and ui.url==endpoint
    return dict(initial=initial,focus=focus,panel=await ui.evaluate(CHECK),page=await app.evaluate(OBSERVE))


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
                    print('Testing',key,flush=True)
                    row=await asyncio.wait_for(attempt(ctx,state,key,load_fixture,READY),65)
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
