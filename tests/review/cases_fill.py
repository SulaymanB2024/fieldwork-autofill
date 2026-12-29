"""Wrong answers and overwritten edits produced by an ordinary scan and fill."""
from harness import PROFILE, by_label

# A Material UI style select: the committed answer is the text of a
# div[role=combobox]; the value never appears in an <input> we can read.
SELECT = '''<form><label id="l">Country</label>
<div id="c" role="combobox" tabindex="0" aria-labelledby="l" aria-controls="m" aria-expanded="false">%s</div>
<ul id="m" role="listbox" hidden><li role="option" data-value="US">United States</li>
<li role="option" data-value="CA">Canada</li></ul></form><script>
const c=document.querySelector('#c'),m=document.querySelector('#m');
c.onmousedown=()=>{m.hidden=false;c.setAttribute('aria-expanded','true')};
m.onclick=e=>{c.textContent=e.target.textContent;m.hidden=true;c.setAttribute('aria-expanded','false')}
</script>'''


async def select_overwrites_answer(lab):
    page = await lab.page(SELECT % 'Canada')
    scan, _ = await lab.fill(page)
    text = await page.locator('#c').inner_text()
    return text == 'Canada', f"scan said {by_label(scan, 'Country')['status']!r}; Canada became {text!r}"


async def select_overwrites_manual_edit(lab):
    page = await lab.page(SELECT % '&nbsp;')
    scan = await lab.run(page, PROFILE, mode='scan', targetURL=page.url)
    await page.locator('#c').click()
    await page.get_by_role('option', name='Canada').click()
    preview = [{'documentId': f['documentId'], 'id': f['id']} for f in scan['fields']]
    await lab.run(page, PROFILE, mode='fill', targetURL=page.url, preview=preview)
    text = await page.locator('#c').inner_text()
    return text == 'Canada', f'user chose Canada after the scan; fill left {text!r}'


async def rows_mix_jobs(lab):
    page = await lab.page('''<form><section><h3>Work experience</h3>
      <div class="row"><label>Company<input id="company"></label></div>
      <div class="row"><label>Job title<input id="title"></label></div>
      <div class="row"><label>Start date<input id="start" type="month"></label></div></section></form>''')
    await lab.fill(page)
    got = await page.evaluate("[...document.querySelectorAll('input')].map(e=>e.value)")
    jobs = [[j['company'], j['jobTitle'], j['startDate']] for j in PROFILE['experience']]
    ok = any(all(not v or v == want for v, want in zip(got, job)) for job in jobs)
    return ok, f'one job block received {got}'


async def job_location_uses_home(lab):
    page = await lab.page('''<form><section><h3>Work experience</h3><div data-row="0">
      <label>Company<input id="company" value="Older Cafe"></label><label id="l">Location</label>
      <input id="loc" role="combobox" aria-labelledby="l" aria-controls="m" aria-expanded="false" readonly>
      <ul id="m" role="listbox" hidden><li role="option">Boston, MA</li><li role="option">Denver, CO</li></ul>
      </div></section></form><script>const c=document.querySelector('#loc'),m=document.querySelector('#m');
      c.onmousedown=()=>{m.hidden=false;c.setAttribute('aria-expanded','true')};
      m.onclick=e=>{c.value=e.target.textContent;m.hidden=true;c.setAttribute('aria-expanded','false')}</script>''')
    _, done = await lab.fill(page)
    value, row = await page.locator('#loc').input_value(), by_label(done, 'Location')
    return value in ('', 'Denver, CO'), \
        f"Older Cafe was in Denver, CO; page has {value!r}; panel shows {row['status']!r} {row['value']!r}"


async def employer_phone(lab):
    page = await lab.page('''<form><fieldset><legend>Work experience</legend>
      <label>Company<input id="company"></label><label>Phone<input id="phone"></label>
      <label>Email<input id="email"></label></fieldset></form>''')
    await lab.fill(page)
    got = [await page.locator(s).input_value() for s in ('#phone', '#email')]
    return got == ['', ''], f'employer phone and email received {got}'


async def previous_job_heading(lab):
    out = []
    for heading in ('Previous job', 'Previous employment'):
        page = await lab.page(f'''<form><fieldset><legend>{heading}</legend>
          <label>Company<input id="company"></label><label>Job title<input id="title"></label>
          </fieldset></form>''', 'http://localhost/' + heading.split()[1])
        await lab.fill(page)
        out.append(await page.locator('#company').input_value())
    return 'Current Labs' not in out, f'"Previous job" / "Previous employment" received {out}'


async def other_places_and_people(lab):
    labels = ['City of birth', 'State of birth', 'City you want to work in',
              'Which city are you most excited about?', 'Professor email', 'Landlord phone',
              "Mother's last name", 'How do you pronounce your first name?', 'State license number']
    page = await lab.page('<form>' + ''.join(
        f'<div><label>{x}<input></label></div>' for x in labels) + '</form>')
    await lab.fill(page)
    got = await page.evaluate("[...document.querySelectorAll('input')].map(e=>e.value)")
    wrong = {k: v for k, v in zip(labels, got) if v}
    return not wrong, f'{len(wrong)} of {len(labels)} filled: {wrong}'


async def shared_radio_value(lab):
    page = await lab.page('''<form><fieldset><legend>Are you currently a student?</legend>
      <label><input type="radio" name="s" id="y">Yes</label><label><input type="radio" name="s" id="n">No</label>
      </fieldset></form><script>document.querySelector('#y').addEventListener('change',()=>
      setTimeout(()=>{document.querySelector('#n').checked=true},20))</script>''')
    _, done = await lab.fill(page, {**PROFILE, 'student': True, 'education': [
        {'school': 'Example University', 'degree': 'BS', 'startDate': '2025-09', 'endDate': '2099-05'}]})
    no = await page.locator('#n').is_checked()
    row = done['fields'][0]
    return not (no and row['status'] == 'filled'), \
        f"page ended on {'No' if no else 'Yes'}; panel reports {row['status']!r} {row['value']!r}"


CASES = [
    ('R01', 'critical', 'manual edits', 'A select shown as text is treated as blank and overwritten', select_overwrites_answer),
    ('R01b', 'critical', 'manual edits', 'The same select overwrites a choice made after the scan', select_overwrites_manual_edit),
    ('R02', 'critical', 'wrong answer', 'One job block mixes facts from different jobs', rows_mix_jobs),
    ('R03', 'high', 'menus', 'A past job location menu picks the home city and reports another', job_location_uses_home),
    ('R04', 'high', 'wrong answer', 'Birthplace, preference and third-party questions get the student\'s facts', other_places_and_people),
    ('R05', 'high', 'wrong answer', 'Employer phone and email receive the student\'s own', employer_phone),
    ('R06', 'high', 'wrong answer', 'A "Previous job" section receives the current job', previous_job_heading),
    ('R14', 'low', 'readback', 'Radios sharing one value verify against the wrong choice', shared_radio_value),
]
