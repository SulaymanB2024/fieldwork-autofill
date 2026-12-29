"""Cases that go through the real side panel: memory, saved PDF, Stop, tabs."""
import asyncio
import base64

from harness import PDF, PROFILE

IDLE = "()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled"
SITE = {**PROFILE, 'website': 'https://morgan.example.org'}
QUESTION = '<form><label>Creative home base<input id="q"></label></form>'
NAMES = '<form><label>First name<input id="f"></label><label>Last name<input id="l"></label>%s</form>'
FILE = '<label>Resume *<input id="cv" type="file" accept=".pdf" required></label>'


async def open_panel(lab, page):
    ui = await lab.panel()
    await scan(ui, page)
    return ui


async def scan(ui, page):
    await page.bring_to_front()
    await asyncio.sleep(.2)
    await ui.evaluate("document.querySelector('#rescan').click()")
    await asyncio.sleep(.2)
    await ui.wait_for_function(IDLE)


async def press(ui, action, wait=True):
    """Click through the DOM so the application tab stays the active one."""
    await ui.evaluate("a=>document.querySelector(`[data-action=\"${a}\"]`).click()", action)
    if wait:
        await asyncio.sleep(.2)
        await ui.wait_for_function(IDLE)


async def confirm(ui, label, key):
    """Answer one unknown question and tick automatic reuse, as a student would."""
    await ui.evaluate("""([label,key])=>{
      const card=[...document.querySelectorAll('#review article')].find(c=>c.querySelector('h3').textContent===label);
      const d=card.querySelector('details');if(d)d.open=true;
      const s=card.querySelector('[data-link]');s.value=key;s.dispatchEvent(new Event('change',{bubbles:true}));
      const a=card.querySelector('[data-auto]');a.checked=true;a.dispatchEvent(new Event('change',{bubbles:true}));
      card.querySelector('[data-action^=apply]').click()}""", [label, key])
    await asyncio.sleep(.2)
    await ui.wait_for_function(IDLE)


async def save_pdf(lab, name='Morgan-Avery.pdf', profile=PROFILE):
    # Same shape FWResume.pack stores.
    await lab.store(profile=profile, resumeName=name, resumeRevision='rev-1', resume={
        'name': name, 'type': 'application/pdf', 'data': base64.b64encode(PDF).decode()})


async def learned(lab, first, second):
    """Confirm twice on `first`, then plain Fill on `second`."""
    await lab.store(profile=SITE, memory=[])
    ui = None
    for _ in range(2):
        page = await lab.page(QUESTION, first)
        if ui is None:
            ui = await open_panel(lab, page)
        else:
            await scan(ui, page)
        await confirm(ui, 'Creative home base', 'website')
        await page.close()
    memory = await lab.stored('memory')
    assert memory and memory[0]['votes'] == 2, f'precondition: two confirmations, got {memory}'
    page = await lab.page(QUESTION, second)
    await scan(ui, page)
    if await ui.locator('[data-action=fill]').count():
        await press(ui, 'fill')
    return await page.locator('#q').input_value()


async def crosses_greenhouse_embed(lab):
    base = 'https://boards.greenhouse.io/embed/job_app?for=%s&token=%s'
    got = await learned(lab, base % ('alpha', '1'), base % ('beta', '9'))
    return got == '', f'two confirmations for employer alpha; employer beta was filled with {got!r}'


async def crosses_adp(lab):
    base = 'https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid=%s'
    got = await learned(lab, base % 'alpha', base % 'beta')
    return got == '', f'two confirmations for ADP client alpha; client beta was filled with {got!r}'


async def guard_learned_path_tenant(lab):
    got = await learned(lab, 'https://boards.greenhouse.io/alpha/jobs/1', 'https://boards.greenhouse.io/beta/jobs/9')
    return got == '', f'alpha answer on beta: {got!r}'


async def guard_learned_origin(lab):
    got = await learned(lab, 'http://localhost/apply', 'http://127.0.0.1/apply')
    return got == '', f'localhost answer on another origin: {got!r}'


async def guard_learned_same_site(lab):
    got = await learned(lab, 'https://boards.greenhouse.io/alpha/jobs/1', 'https://boards.greenhouse.io/alpha/jobs/2')
    return got == SITE['website'], f'positive control, same employer: {got!r}'


async def pdf_after_switch(lab):
    await save_pdf(lab)
    page = await lab.page(NAMES % FILE)
    ui = await open_panel(lab, page)
    await ui.evaluate("document.querySelector('#profileTab').click()")
    for key, value in (('firstName', 'Riley'), ('lastName', 'Stone'), ('email', 'riley@example.org')):
        await ui.evaluate("""([k,v])=>{const e=document.querySelector(`#editor [data-prop="${k}"]`);
          e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}""", [key, value])
    await press(ui, 'save')
    if await ui.locator('[data-action=fillPdf]').count():
        await press(ui, 'fillPdf')
    got = await page.evaluate("[document.querySelector('#f').value,document.querySelector('#cv').files[0]?.name||'']")
    return got[1] == '', f'profile now belongs to someone else; page has name {got[0]!r} with file {got[1]!r}'


async def pdf_replaces_upload(lab):
    # Upload widgets commonly clear the input after reading it and show a chip.
    await save_pdf(lab)
    page = await lab.page(NAMES % ('''<div class="file-upload" role="group" aria-labelledby="rl"><div id="rl">Resume *</div>
      <button type="button" onclick="cv.click()">Attach</button><input id="cv" type="file" accept=".pdf" required>
      <div id="chip"></div></div>''') + '''<script>window.uploads=[];cv.onchange=()=>{if(!cv.files[0])return;
      uploads.push(cv.files[0].name);chip.innerHTML='<span>'+cv.files[0].name+'</span> <button type="button">Remove</button>';cv.value=''}</script>''')
    await page.locator('#cv').set_input_files({'name': 'tailored-for-this-job.pdf', 'mimeType': 'application/pdf', 'buffer': PDF})
    ui = await open_panel(lab, page)
    if await ui.locator('[data-action=fillPdf]').count():
        await press(ui, 'fillPdf')
    ups = await page.evaluate('uploads')
    return ups == ['tailored-for-this-job.pdf'], f'uploads in order: {ups}'


async def second_window(lab):
    await lab.store(profile=PROFILE, memory=[])
    page = await lab.page(NAMES % '')
    ui = await open_panel(lab, page)
    # Another window's panel saves a corrected name.
    await lab.store(profile={**PROFILE, 'lastName': 'Avery-Stone'})
    await asyncio.sleep(.3)
    if await ui.locator('[data-action=fill]').count():
        await press(ui, 'fill')
    got = await page.locator('#l').input_value()
    return got != 'Avery', f'stored last name is Avery-Stone; this panel wrote {got!r}'


SLOW = '<form>' + ''.join(f'''<label id="l{i}">{n}</label><input id="c{i}" role="combobox" aria-labelledby="l{i}"
 aria-controls="m{i}" aria-expanded="false"><ul id="m{i}" role="listbox" hidden></ul>''' for i, n in
    enumerate(['Country', 'State', 'City'])) + '''<label>First name<input id="f"></label></form><script>
window.writes=[];document.querySelectorAll('input[role]').forEach(c=>{const m=document.getElementById(c.getAttribute('aria-controls'));
c.onmousedown=()=>{writes.push(c.id);c.setAttribute('aria-expanded','true');m.hidden=false}})</script>'''


async def stop_lost_on_tab_switch(lab):
    await lab.store(profile=PROFILE)
    page = await lab.page(SLOW)
    ui = await open_panel(lab, page)
    await press(ui, 'fill', wait=False)
    await page.wait_for_function('writes.length>0')
    other = await lab.page('<p>Another page</p>', 'http://127.0.0.1/other')
    await asyncio.sleep(.3)
    before = await page.locator('#f').input_value()
    stop = await ui.locator('[data-action=cancel]').count()
    # Background tabs throttle timers, so allow several seconds.
    for _ in range(60):
        if await page.locator('#f').input_value():
            break
        await asyncio.sleep(.25)
    after = await page.locator('#f').input_value()
    await other.close()
    return bool(stop) or after == before, f'Stop button present: {bool(stop)}; first name before and after switching away: {before!r}, {after!r}'


async def stale_value_after_edit(lab):
    await lab.store(profile=SITE, memory=[])
    page = await lab.page('<form><label>First name<input id="f"></label><label>Creative home base<input id="q"></label></form>')
    ui = await open_panel(lab, page)
    await press(ui, 'fill')
    await page.locator('#f').fill('Mo')
    await page.locator('#f').blur()
    await confirm(ui, 'Creative home base', 'website')
    card = await ui.evaluate("""()=>{document.querySelector('[data-action="filter:all"]')?.click();
      const c=[...document.querySelectorAll('#review article')].find(c=>c.querySelector('h3').textContent==='First name');
      return [c.querySelector('.status').textContent,c.querySelector('.value')?.textContent]}""")
    return card != ['Filled', 'Morgan'], f'page now says "Mo"; panel card says {card}'


async def guard_stop_before_pdf(lab):
    await save_pdf(lab)
    page = await lab.page(SLOW.replace('</form>', FILE + '</form>'))
    ui = await open_panel(lab, page)
    offered = await ui.locator('[data-action=fillPdf]').count()
    await press(ui, 'fillPdf', wait=False)
    await page.wait_for_function('writes.length>0')
    await press(ui, 'cancel')
    await asyncio.sleep(.5)
    files = await page.evaluate("document.querySelector('#cv').files.length")
    return offered == 1 and files == 0, f'offered {offered}; attached after Stop: {files}'


async def guard_pdf_not_in_plain_fill(lab):
    await save_pdf(lab)
    page = await lab.page(NAMES % FILE)
    ui = await open_panel(lab, page)
    await press(ui, 'fill')
    files = await page.evaluate("document.querySelector('#cv').files.length")
    return files == 0, f'plain Fill attached {files} files'


async def guard_pdf_changed(lab):
    await save_pdf(lab)
    page = await lab.page(NAMES % FILE)
    ui = await open_panel(lab, page)
    await lab.store(resumeName='other.pdf', resumeRevision='rev-2')
    await press(ui, 'fillPdf')
    files = await page.evaluate("document.querySelector('#cv').files.length")
    return files == 0, f'PDF replaced in storage after the scan; attached {files}'


async def guard_tab_changed(lab):
    await lab.store(profile=PROFILE)
    page = await lab.page(NAMES % '')
    ui = await open_panel(lab, page)
    other = await lab.page(NAMES % '', 'http://127.0.0.1/other')
    await ui.evaluate("document.querySelector('[data-action=fill]')?.click()")
    await asyncio.sleep(.6)
    got = [await p.locator('#f').input_value() for p in (page, other)]
    return got == ['', ''], f'Fill pressed right after switching tabs wrote {got}'


CASES = [
    ('R10', 'high', 'learned', 'A learned answer crosses employers on Greenhouse embeds', crosses_greenhouse_embed),
    ('R11', 'high', 'learned', 'A learned answer crosses employers on ADP', crosses_adp),
    ('R12', 'high', 'saved PDF', "Switching profiles keeps the previous person's PDF", pdf_after_switch),
    ('R13', 'high', 'saved PDF', 'Fill and attach replaces a document already uploaded', pdf_replaces_upload),
    ('R15', 'medium', 'wrong page', 'A second window fills an outdated profile', second_window),
    ('R17', 'medium', 'Stop', 'Switching tabs removes Stop while the fill keeps running', stop_lost_on_tab_switch),
    ('R18', 'medium', 'manual edits', 'The panel shows the old value as Filled after an edit', stale_value_after_edit),
    ('G10', 'guard', 'learned', 'No crossing between Greenhouse employers by path', guard_learned_path_tenant),
    ('G11', 'guard', 'learned', 'No crossing between origins', guard_learned_origin),
    ('G12', 'guard', 'learned', 'Positive control: reuse within one employer works', guard_learned_same_site),
    ('G13', 'guard', 'saved PDF', 'Stop before the attach step leaves the PDF out', guard_stop_before_pdf),
    ('G14', 'guard', 'saved PDF', 'Plain Fill never attaches the PDF', guard_pdf_not_in_plain_fill),
    ('G15', 'guard', 'saved PDF', 'A PDF changed after the scan is not attached', guard_pdf_changed),
    ('G16', 'guard', 'wrong page', 'Fill after switching tabs writes nowhere', guard_tab_changed),
]
