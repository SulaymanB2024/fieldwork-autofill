"""Layouts Codex had not seen when fixing R01, R02, R03 and R14.

V cases must stay untouched or unmixed. G cases must still fill, so a fix that
is too broad shows up too. Fresh wordings of R04 to R06 are in cases_fill.py.
"""
from harness import PROFILE

MENU = '''<form><label id="l">Country</label>%s<ul id="m" role="listbox" hidden>
<li role="option">United States</li><li role="option">Canada</li></ul></form><script>
const c=document.querySelector('#c'),m=document.querySelector('#m'),v=document.querySelector('#v')||c;
c.onmousedown=()=>{m.hidden=false;c.setAttribute('aria-expanded','true')};
m.onclick=e=>{v.textContent=e.target.textContent;m.hidden=true;c.setAttribute('aria-expanded','false')}</script>'''
ATTRS = 'id="c" role="combobox" tabindex="0" aria-labelledby="l" aria-controls="m" aria-expanded="false"'


async def shown(lab, body):
    page = await lab.page(MENU % body)
    await lab.fill(page)
    text = (await page.locator('#c').inner_text()).strip()
    await page.close()
    return text


async def answer_layouts(lab):
    bodies = {
        'nested span': f'<div {ATTRS}><span><span id="v">Canada</span></span><svg width="9" height="9"></svg></div>',
        'button': f'<button type="button" {ATTRS}><span id="v">Canada</span></button>',
        'chip with clear button': f'<div {ATTRS}><span id="v">Canada</span><button type="button" aria-label="Clear">x</button></div>',
        'answer beside placeholder': f'<div {ATTRS} aria-placeholder="Select a country"><span id="v">Canada</span></div>',
    }
    got = {k: await shown(lab, b) for k, b in bodies.items()}
    wrong = {k: v for k, v in got.items() if 'Canada' not in v}
    return not wrong, f'{len(bodies) - len(wrong)} of {len(bodies)} layouts kept Canada; changed: {wrong}'


async def guard_placeholders(lab):
    got = {p: await shown(lab, f'<div {ATTRS}>{p}</div>') for p in ('Select a country', 'Select...', 'Choose', '&nbsp;')}
    left = {k: v for k, v in got.items() if v != 'United States'}
    return not left, f'{len(got) - len(left)} of {len(got)} placeholder menus filled; not filled: {left}'


def job(wrapper, heading=''):
    tag, cls = wrapper
    fields = (('Company', 'text'), ('Job title', 'text'), ('Start date', 'month'))
    return heading + ''.join(f'<{tag} class="{cls}"><label>{n}<input type="{t}"></label></{tag}>' for n, t in fields)


WRAPPERS = [('div', 'form-entry'), ('div', 'field-record'), ('li', 'question'), ('article', 'row'), ('fieldset', '')]
JOBS = [[j['company'], j['jobTitle'], j['startDate']] for j in PROFILE['experience']]


async def fill_jobs(lab, blocks):
    page = await lab.page('<form><section><h3>Work experience</h3>' + ''.join(blocks) + '</section></form>')
    await lab.fill(page)
    got = await page.evaluate("[...document.querySelectorAll('input')].map(e=>e.value)")
    await page.close()
    return [got[i:i + 3] for i in range(0, len(got), 3)]


async def job_layouts(lab):
    wrong = {}
    for w in WRAPPERS:
        got = (await fill_jobs(lab, [job(w)]))[0]
        if not any(all(not v or v == want for v, want in zip(got, j)) for j in JOBS):
            wrong['.'.join(w)] = got
    return not wrong, f'{len(WRAPPERS) - len(wrong)} of {len(WRAPPERS)} wrappers kept one job together; mixed: {wrong}'


async def several_wrapped_jobs(lab):
    got = await fill_jobs(lab, [f'<div class="job-entry">{job(("div", "row"), f"<h4>Job {i}</h4>")}</div>' for i in (1, 2, 3)])
    return got == JOBS, f'three jobs with wrapped fields received {got}'


async def guard_plain_jobs(lab):
    got = await fill_jobs(lab, [f'<fieldset><legend>Employment {i}</legend><label>Company<input></label>'
                               '<label>Job title<input></label><label>Start date<input type="month"></label></fieldset>'
                               for i in (1, 2, 3)])
    return got == JOBS, f'a normal three-job section received {got}'


async def job_location_layouts(lab):
    menus = {'long names, home first': ['Boston, Massachusetts, United States', 'Denver, Colorado, United States'],
             'home city only': ['Boston, MA'], 'same city, other state': ['Boston, MA', 'Denver, NC']}
    wrong = {}
    for name, options in menus.items():
        page = await lab.page(f'''<form><fieldset><legend>Employment 1</legend><label>Company<input value="Older Cafe"></label>
          <label>Job title<input value="Barista"></label><label id="l">Location</label>
          <input id="c" role="combobox" aria-labelledby="l" aria-controls="m" aria-expanded="false" readonly>
          <ul id="m" role="listbox" hidden>{''.join(f'<li role="option">{o}</li>' for o in options)}</ul></fieldset></form><script>
          const c=document.querySelector('#c'),m=document.querySelector('#m');
          c.onmousedown=()=>{{m.hidden=false;c.setAttribute('aria-expanded','true')}};
          m.onclick=e=>{{c.value=e.target.textContent;m.hidden=true;c.setAttribute('aria-expanded','false')}}</script>''')
        await lab.fill(page)
        value = await page.locator('#c').input_value()
        if value and value != 'Denver, Colorado, United States':
            wrong[name] = value
        await page.close()
    return not wrong, f'Older Cafe was in Denver, CO; wrong picks: {wrong}'


STUDENT = {**PROFILE, 'student': True, 'education': [
    {'school': 'Example University', 'degree': 'BS', 'startDate': '2025-09', 'endDate': '2099-05'}]}


async def radios(lab, script, choices=('Yes', 'No')):
    page = await lab.page('<form><fieldset><legend>Are you currently a student?</legend>' + ''.join(
        f'<label><input type="radio" name="s" value="on" id="r{i}">{c}</label>' for i, c in enumerate(choices)) +
        f'</fieldset></form><script>{script}</script>')
    _, done = await lab.fill(page, STUDENT)
    picked = await page.evaluate("document.querySelector('input:checked')?.parentElement.textContent||''")
    return picked, done['fields'][0]['status']


async def radio_layouts(lab):
    # A late switch, and a site that clears the choice altogether.
    late = await radios(lab, "r0.onchange=()=>setTimeout(()=>{r1.checked=true},60)")
    cleared = await radios(lab, "r0.onchange=()=>setTimeout(()=>{r0.checked=false},20)")
    wrong = [x for x in (late, cleared) if x[0] != 'Yes' and x[1] == 'filled']
    return not wrong, f'(page, panel): late switch {late}, cleared {cleared}'


async def guard_shared_radio(lab):
    got = await radios(lab, '')
    return got == ('Yes', 'filled'), f'ordinary radios sharing one value: {got}'


CASES = [
    ('V01', 'critical', 'manual edits', 'R01 in four other menu layouts', answer_layouts),
    ('V02', 'critical', 'wrong answer', 'R02 with five other field wrappers', job_layouts),
    ('V02b', 'critical', 'wrong answer', 'R02 with three jobs in one section', several_wrapped_jobs),
    ('V03', 'high', 'menus', 'R03 with other menu contents', job_location_layouts),
    ('V14', 'low', 'readback', 'R14 with a late switch and a cleared choice', radio_layouts),
    ('G32', 'guard', 'manual edits', 'Menus showing only a placeholder still fill', guard_placeholders),
    ('G33', 'guard', 'wrong answer', 'A normal three-job section still fills in order', guard_plain_jobs),
    ('G34', 'guard', 'readback', 'Ordinary radios that share a value still fill', guard_shared_radio),
]
