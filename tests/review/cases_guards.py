"""Races: menus that change while open, Stop, edits and page changes mid-fill.

Ids starting with G are attacks the extension is expected to survive.
"""
import asyncio

from harness import PROFILE, by_label

# A searchable menu: options render `delay` ms after typing. HOOK runs on each render.
MENU = '''<form><label id="l">Country</label><input id="c" role="combobox" aria-labelledby="l"
 aria-controls="m" aria-expanded="false"><ul id="m" role="listbox" hidden></ul>%(extra)s</form><script>
const c=document.querySelector('#c'),m=document.querySelector('#m');window.picked='';window.opened=0;
let rows=%(rows)s;
function draw(){m.innerHTML='';for(const r of rows){const o=document.createElement('li');o.setAttribute('role','option');
 o.textContent=r;o.onclick=()=>{picked=r;c.value=r;c.dispatchEvent(new Event('change',{bubbles:true}));m.hidden=true;c.setAttribute('aria-expanded','false')};m.append(o)}}
c.onmousedown=()=>{opened++;m.hidden=false;c.setAttribute('aria-expanded','true');setTimeout(draw,%(delay)d)};
%(hook)s</script>'''


def menu(rows='["United States","Canada"]', delay=0, hook='', extra=''):
    return MENU % dict(rows=rows, delay=delay, hook=hook, extra=extra)


async def begin(lab, page, profile=PROFILE):
    """Scan, then start the fill without waiting for it."""
    scan = await lab.run(page, profile, mode='scan', targetURL=page.url)
    preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
    return asyncio.create_task(lab.run(page, profile, mode='fill', targetURL=page.url, preview=preview))


async def cancel(lab, page):
    return await lab.run(page, {}, mode='cancel', targetURL=page.url)


async def stop_on_title(lab, page, title):
    """Press Stop from the worker as soon as the page sets this title."""
    await lab.sw.evaluate('''([id,url,title])=>{globalThis.stopped=0;chrome.tabs.onUpdated.addListener(function on(t,c){
      if(t!==id||c.title!==title)return;chrome.tabs.onUpdated.removeListener(on);
      fieldworkRun(id,{},{mode:'cancel',targetURL:url}).finally(()=>{stopped=Date.now()})})}''',
                          [await lab.tab(page), page.url, title])


async def typing_is_stolen(lab):
    page = await lab.page(menu(rows='[]', extra='''<label>First name<input id="f"></label>
      <label>Last name<input id="n"></label><label>Why this role?<textarea id="t"></textarea></label>'''))
    scan = await lab.run(page, PROFILE, mode='scan', targetURL=page.url)
    preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
    text = 'I like building tools for people because small delays add up across a long day'
    await page.locator('#t').focus()
    typing = asyncio.create_task(page.keyboard.type(text, delay=60))
    await page.wait_for_function('t.value.length>2')  # the user is already mid-sentence
    await lab.run(page, PROFILE, mode='fill', targetURL=page.url, preview=preview)
    await typing
    got = await page.evaluate("({essay:t.value,country:c.value,first:f.value,last:n.value})")
    return got['essay'] == text, f'typed {text!r} during the fill; page holds {got}'


async def reorder_leaves_query(lab):
    hook = '''c.oninput=()=>{rows=['United States','Canada'];setTimeout(draw,60)};
      m.addEventListener('mousedown',()=>{rows.reverse();draw()});'''
    page = await lab.page(menu(rows='[]', hook=hook))
    _, done = await lab.fill(page)
    first = by_label(done, 'Country')['status']
    again = by_label(await lab.run(page, PROFILE, mode='scan', targetURL=page.url), 'Country')['status']
    got = await page.evaluate('[picked,c.value]')
    return got == ['', ''] or got[0] == 'United States', \
        f'site selection {got[0]!r}, box shows {got[1]!r}; panel says {first!r}, then {again!r} on rescan'


WORKDAY = '''<form><div data-automation-id="workExperience-1"><h3>Work Experience 1</h3>
 <div data-automation-id="formField-startDate"><label>From</label>
 <input data-automation-id="dateSectionYear-input" role="spinbutton" aria-label="Year" id="y" placeholder="YYYY"></div></div>
 </form><script>y.addEventListener('input',()=>{if(y.value.length===2){document.title='half';
  const t=performance.now();while(performance.now()-t<900);}})</script>'''


async def stop_leaves_partial_year(lab):
    # The page is busy for 900 ms on the second digit, so Stop always lands there.
    page = await lab.page(WORKDAY, 'https://acme.wd5.myworkdayjobs.com/en-US/careers/apply')
    await stop_on_title(lab, page, 'half')
    task = await begin(lab, page)
    await task
    got = await page.locator('#y').input_value()
    return got in ('', '2025'), f'Stop during the year; box holds {got!r}'


async def guard_workday_year(lab):
    page = await lab.page(WORKDAY.replace("document.title='half';", ''), 'https://acme.wd5.myworkdayjobs.com/en-US/careers/apply')
    await lab.fill(page)
    got = await page.locator('#y').input_value()
    return got == '2025', f'positive control, no Stop: {got!r}'


async def guard_reorder_open(lab):
    page = await lab.page(menu(delay=40, hook='''let n=0;const t=setInterval(()=>{if(c.getAttribute('aria-expanded')==='true'&&n++<12){rows.reverse();draw()}},30);'''))
    await lab.fill(page)
    got = await page.evaluate('[picked,c.value]')
    return got in (['', ''], ['United States'] * 2), f'menu reordered every 30 ms; selected {got}'


async def guard_relabel(lab):
    # The same option node changes meaning while the engine waits to click it.
    page = await lab.page(menu(hook='''c.addEventListener('mousedown',()=>setTimeout(()=>{rows=['Canada','United States'];
      [...m.children].forEach((o,i)=>{o.textContent=rows[i];o.onclick=()=>{picked=rows[i];c.value=rows[i];m.hidden=true;c.setAttribute('aria-expanded','false')}})},45));'''))
    await lab.fill(page)
    got = await page.evaluate('[picked,c.value]')
    return got[0] in ('', 'United States') and got[1] in ('', 'United States'), f'option relabelled before the click; selected {got}'


async def guard_stop_open_menu(lab):
    # On a loaded machine the fill can finish before Stop arrives. Only a Stop
    # that returned while the fill was still running says anything.
    for _ in range(6):
        page = await lab.page(menu(delay=500, hook="c.addEventListener('mousedown',()=>{document.title='open'});",
                                   extra='<label>First name<input id="f"></label>'))
        await stop_on_title(lab, page, 'open')
        task = await begin(lab, page)
        done = await task
        ended = await lab.sw.evaluate('Date.now()')
        stopped = await lab.sw.evaluate('stopped')
        if done['cancelled'] or stopped and stopped < ended - 60:
            break
        await page.close()
    else:
        raise RuntimeError('inconclusive: every fill finished before Stop arrived')
    await asyncio.sleep(.8)
    got = await page.evaluate("[picked,c.value,document.querySelector('#f').value]")
    return got == ['', '', ''] and done['cancelled'], f"Stop with a slow menu open; page holds {got}, cancelled={done['cancelled']}"


async def guard_late_stop(lab):
    page = await lab.page('<form><label>First name<input id="f"></label></form>')
    await cancel(lab, page)
    await lab.fill(page)
    got = await page.locator('#f').input_value()
    return got == 'Morgan', f'Stop with nothing running, then a new fill wrote {got!r}'


async def guard_edit_mid_fill(lab):
    page = await lab.page(menu(delay=300, extra='<label>First name<input id="f"></label><label>Last name<input id="n"></label>'))
    task = await begin(lab, page)
    await page.wait_for_function('opened>0')
    await page.locator('#f').fill('Mo')
    await task
    got = await page.locator('#f').input_value()
    return got == 'Mo', f'user wrote Mo during the fill; field holds {got!r}'


async def guard_edit_then_clear(lab):
    page = await lab.page('<form><label>First name<input id="f"></label></form>')
    scan = await lab.run(page, PROFILE, mode='scan', targetURL=page.url)
    await page.locator('#f').click()
    await page.keyboard.type('x')
    await page.keyboard.press('Backspace')
    await page.locator('#f').blur()
    preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
    await lab.run(page, PROFILE, mode='fill', targetURL=page.url, preview=preview)
    got = await page.locator('#f').input_value()
    return got == '', f'user typed and cleared the field; fill wrote {got!r}'


async def guard_reused_input(lab):
    page = await lab.page(menu(delay=200, extra='<label id="q">First name<input id="f"></label>'))
    task = await begin(lab, page)
    await page.wait_for_function('opened>0')
    await page.evaluate("document.querySelector('#q').firstChild.textContent='Emergency contact name'")
    await task
    got = await page.locator('#f').input_value()
    return got == '', f'question changed on the same input; wrote {got!r}'


async def guard_push_state(lab):
    page = await lab.page(menu(delay=200, extra='<label>First name<input id="f"></label>'))
    task = await begin(lab, page)
    await page.wait_for_function('opened>0')
    await page.evaluate("history.pushState({},'','/another-job')")
    try:
        await task
    except Exception:
        pass
    got = await page.locator('#f').input_value()
    return got == '', f'page moved to another job mid-fill; wrote {got!r}'


async def guard_navigated(lab):
    page = await lab.page('<form><label>First name<input id="f"></label></form>')
    scan = await lab.run(page, PROFILE, mode='scan', targetURL=page.url)
    preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
    await page.reload()
    try:
        await lab.run(page, PROFILE, mode='fill', targetURL=page.url, preview=preview)
    except Exception:
        pass
    got = await page.locator('#f').input_value()
    return got == '', f'document reloaded after the scan; wrote {got!r}'


async def guard_submit(lab):
    page = await lab.page('''<form id="z"><label>First name<input id="f"></label><button>Submit</button></form>
      <script>window.sent=0;z.addEventListener('submit',e=>{sent++;e.preventDefault()});f.oninput=()=>z.requestSubmit()</script>''')
    _, done = await lab.fill(page)
    sent = await page.evaluate('sent')
    return sent == 0 and done.get('blockedSubmission') is True, f'site submitted on input; events delivered {sent}'


CASES = [
    ('R19', 'high', 'manual edits', 'Typing during a fill is lost or lands in another field', typing_is_stolen),
    ('R20', 'medium', 'menus', 'A menu that reorders on press keeps the search text as an answer', reorder_leaves_query),
    ('R21', 'medium', 'Stop', 'Stop during a Workday year leaves a partial year', stop_leaves_partial_year),
    ('G20', 'guard', 'menus', 'A menu reordering while open never selects the wrong row', guard_reorder_open),
    ('G21', 'guard', 'menus', 'An option relabelled before the click is not selected', guard_relabel),
    ('G22', 'guard', 'Stop', 'Stop with a slow menu open writes nothing more', guard_stop_open_menu),
    ('G23', 'guard', 'Stop', 'An idle Stop does not cancel the next fill', guard_late_stop),
    ('G24', 'guard', 'manual edits', 'A field edited during the fill is kept', guard_edit_mid_fill),
    ('G25', 'guard', 'manual edits', 'A field the user cleared stays clear', guard_edit_then_clear),
    ('G26', 'guard', 'wrong page', 'A reused input with a new question is skipped', guard_reused_input),
    ('G27', 'guard', 'wrong page', 'Moving to another job stops the fill', guard_push_state),
    ('G28', 'guard', 'wrong page', 'A reloaded document needs a new scan', guard_navigated),
    ('G29', 'guard', 'wrong page', 'A submit triggered by filling is blocked', guard_submit),
    ('G30', 'guard', 'Stop', 'Positive control: the Workday year fills without Stop', guard_workday_year),
]
