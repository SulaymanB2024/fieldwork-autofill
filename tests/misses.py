"""Fields 0.3.3 left blank, or dropped from Review, although the profile had the answer.

  python tests/misses.py            exit 0 only when every case holds
  FIELDWORK_EXTENSION=DIR ...       test another build, e.g. the one before the fix

Offline fixtures through the installed extension. All identities are invented.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'review'))
from cases_panel import open_panel, press, save_pdf  # noqa: E402
from harness import lab  # noqa: E402

PROFILE = {
    'firstName': 'Morgan', 'lastName': 'Avery', 'email': 'morgan@example.org', 'phone': '+1 617 555 0142',
    'phoneCode': '+1', 'city': 'Boston', 'state': 'MA', 'country': 'United States', 'location': 'Boston, MA',
    'company': 'Current Labs', 'jobTitle': 'Research Assistant', 'portfolio': 'https://morgan.example.org/work',
    'website': 'https://morgan.example.org', 'linkedin': 'https://www.linkedin.com/in/morgan-avery-example',
    'student': True, 'degreeLevel': "Bachelor's", 'expectedGraduation': '2028-05',
    'education': [{'school': 'Example State University', 'degree': 'Bachelor of Science', 'major': 'Economics',
                   'endDate': '2028-05', 'gpa': '3.62', 'gpaScale': '4.0'}],
    'experience': [{'company': 'Current Labs', 'jobTitle': 'Research Assistant', 'location': 'Boston, MA',
                    'startDate': '2025-09', 'current': True},
                   {'company': 'Older Cafe', 'jobTitle': 'Barista', 'location': 'Denver, CO',
                    'startDate': '2023-05', 'endDate': '2024-08'}],
}
ABROAD = {**PROFILE, 'city': 'Toronto', 'state': 'ON', 'country': 'Canada', 'location': 'Toronto, ON'}
IDLE = {**PROFILE, 'company': '', 'jobTitle': '', 'experience': [PROFILE['experience'][1]]}

# A custom menu that shows its options only once opened, as Greenhouse's does.
MENU = """<script>
for(const i of document.querySelectorAll('[role=combobox]')){let m;
const close=()=>{m?.remove();m=null;i.setAttribute('aria-expanded','false');i.removeAttribute('aria-controls')};
const open=()=>{close();m=document.createElement('div');m.id=i.id+'-listbox';m.setAttribute('role','listbox');
 for(const t of i.dataset.options.split('|')){const o=document.createElement('div');o.setAttribute('role','option');
  o.className='select__option';o.textContent=t;o.addEventListener('mousedown',e=>e.preventDefault());
  o.addEventListener('click',()=>{let s=i.parentElement.querySelector('.select__single-value');
   if(!s){s=document.createElement('div');s.className='select__single-value';i.before(s)}s.textContent=t;i.value='';close()});m.append(o)}
 i.closest('.select__container').append(m);i.setAttribute('aria-expanded','true');i.setAttribute('aria-controls',m.id)};
i.addEventListener('input',open);i.addEventListener('mousedown',open);
i.addEventListener('keydown',e=>{if(e.key==='Escape')close();if(e.key==='ArrowDown')open()});
i.addEventListener('blur',()=>setTimeout(()=>{close();i.value=''},100));}
</script>"""
CHOSEN = "[...document.querySelectorAll('[role=combobox]')].map(e=>e.parentElement.querySelector('.select__single-value')?.textContent||'')"


def combo(key, label, options, described=''):
    return (f'<div class="select__container"><label id="{key}-label" for="{key}">{label}*</label><div class="select__control">'
            f'<div class="select__value-container"><input id="{key}" role="combobox" aria-expanded="false" aria-autocomplete="list" '
            f'aria-labelledby="{key}-label" aria-describedby="{described}" aria-required="true" autocomplete="off" '
            f'data-options="{options}"></div></div></div>')


async def education(box, extra='', ids='{0}-placeholder {0}-error'):
    rows = [('school--0', 'School', 'Example State University|Other College'),
            ('degree--0', 'Degree', "Bachelor's Degree|Master's Degree"),
            ('discipline--0', 'Discipline', 'Economics|History')]
    page = await box.page('<form><div class="education--form">' + ''.join(
        combo(k, l, o, ids.format('react-select-' + k if ids.startswith('{0}-p') else k)) for k, l, o in rows) +
        extra + '</div></form>' + MENU, 'https://boards.greenhouse.io/example/jobs/1')
    await box.fill(page, PROFILE)
    return await page.evaluate(CHOSEN)


async def missing_description(box):
    got = await education(box)
    return got == ['Example State University', "Bachelor's Degree", 'Economics'], got


async def placeholder_menus(box, prompt):
    """Menus described by their own prompt. School lists its match only after a search, which removes the prompt."""
    rows = [('school--0', 'School', 'Sample College 1|Sample College 2|Sample College 3'),
            ('degree--0', 'Degree', "Bachelor's Degree|Master's Degree"),
            ('discipline--0', 'Discipline', 'Economics|History')]
    html = ''.join(combo(k, l, o, f'react-select-{k}-placeholder {k}-error').replace(
        '<input ', f'<div class="select__placeholder" id="react-select-{k}-placeholder">{prompt}</div><input ', 1) for k, l, o in rows)
    search = """<script>for(const i of document.querySelectorAll('[role=combobox]'))i.addEventListener('input',()=>{
      document.getElementById('react-select-'+i.id+'-placeholder')?.remove();
      if(i.id==='school--0')i.dataset.options=i.value?'Example State University|Example Technical College':'Sample College 1|Sample College 2'},true)</script>"""
    page = await box.page('<form><div class="education--form">' + html + '</div></form>' + search + MENU,
                          'https://boards.greenhouse.io/example/jobs/1')
    await box.fill(page, PROFILE)
    return await page.evaluate(CHOSEN)


async def vanishing_placeholder(box):
    got = {}
    for prompt in ('Select...', 'Select&hellip;', 'Choose', 'Search...', 'Select an option'):
        await box.reset()
        got[prompt] = await placeholder_menus(box, prompt)
    return all(v == ['Example State University', "Bachelor's Degree", 'Economics'] for v in got.values()), got


async def worded_placeholder(box):
    """A prompt that says whose school it wants is a real note and must still stop School."""
    got = await placeholder_menus(box, "Select your parent's school")
    return got == ['', '', ''], got


async def present_description(box):
    """A real note that changes the question must still stop the fill."""
    got = await education(box, '<p id="note">Enter the school your parent attended</p>', 'note')
    return got == ['', '', ''], got


async def misplaced_description(box):
    """The note exists on the page, but outside this control's shadow tree. Its text is unread, so hold."""
    page = await box.page("""<form><p id="note">Enter your parent's school</p><div id="host"></div></form><script>
      document.querySelector('#host').attachShadow({mode:'open'}).innerHTML=
        '<label for="s">School</label><input id="s" aria-describedby="note">'</script>""")
    await box.fill(page, PROFILE)
    got = await page.evaluate("document.querySelector('#host').shadowRoot.querySelector('#s').value")
    return got == '', got


NAMED = '<label>First name<input id="f"></label><label>Resume *<input id="cv" type="file" accept=".pdf" required></label>'
REVIEW = """()=>[...document.querySelectorAll('#review article')].map(c=>c.querySelector('h3')?.textContent)"""


async def review_tab(ui):
    tab = ui.locator('[data-action="filter:pending"]')
    if not await tab.count():
        return []
    await tab.first.evaluate('e=>e.click()')
    return await ui.evaluate(REVIEW)


async def dropdown_stays(box):
    await save_pdf(box, profile=PROFILE)
    page = await box.page('<form>' + NAMED + combo('school', 'School', 'Example State University - East|Example State University - West') + '</form>' + MENU)
    ui = await open_panel(box, page)
    await press(ui, 'fill')
    before = await review_tab(ui)
    await ui.evaluate("[...document.querySelectorAll('#review button')].find(b=>/^attach/.test(b.dataset.action)).click()")
    await asyncio.sleep(.3)
    await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled")
    after = await review_tab(ui)
    attached = await page.evaluate("document.querySelector('#cv').files.length")
    return 'School' in before and 'School' in after and attached == 1, f'Review before attach {before}, after {after}, files {attached}'


async def newly_ready(box):
    """A list that only gained its options after another answer is ready, not stuck in Review."""
    await save_pdf(box, profile=PROFILE)
    page = await box.page('<form>' + NAMED + """<label>State *<select id="st" required><option value="">Select</option></select></label></form>
      <script>document.querySelector('#cv').addEventListener('change',()=>{for(const s of ['MA','NY'])document.querySelector('#st').add(new Option(s,s))})</script>""")
    ui = await open_panel(box, page)
    await press(ui, 'fill')
    before = await review_tab(ui)
    await ui.evaluate("[...document.querySelectorAll('#review button')].find(b=>/^attach/.test(b.dataset.action)).click()")
    await asyncio.sleep(.3)
    await ui.wait_for_function("()=>!document.querySelector('[data-action=cancel]')&&!document.querySelector('#rescan').disabled")
    offered = await ui.locator('[data-action=fill]').count()
    if offered:
        await press(ui, 'fill')
    got = await page.evaluate("document.querySelector('#st').value")
    return 'State' in before and got == 'MA', f'before {before}, fill offered {offered}, state {got!r}'


EMPLOYER, TITLE, PLACE, COUNTRY, STATE, CITY = 'Current Labs', 'Research Assistant', 'Boston, MA', 'United States', 'MA', 'Boston'
FILL = {
    # Wordings from the real forms, then others the same grammar should reach.
    'Who is your current or previous employer?*': EMPLOYER, 'What is your current or previous job title?*': TITLE,
    'If located in the US, in what city and state do you reside?*': PLACE, 'Please select the country where you currently reside. *': COUNTRY,
    'Who is your current or most recent employer?': EMPLOYER, 'What is your current or most recent job title?': TITLE,
    'If you are in the US, which city and state do you live in?': PLACE, 'Please choose the country where you currently live.': COUNTRY,
    'Country in which you presently reside': COUNTRY, 'What city and state are you living in right now?': PLACE,
    'Name of your present employer': EMPLOYER, 'Where are you based today (city, state)?': PLACE,
    'Who do you currently work for?': EMPLOYER, 'What company do you currently work for?': EMPLOYER,
    'Name of the company you currently work for': EMPLOYER, 'Most recent or current employer': EMPLOYER,
    'Current/most recent company name': EMPLOYER, 'Please provide the name of your current employer': EMPLOYER,
    'Which organization are you currently employed by?': EMPLOYER, "Who's your current employer?": EMPLOYER,
    'What position do you currently hold?': TITLE, 'Present job title': TITLE, 'Most recent job title': TITLE,
    'What is your job title at your current employer?': TITLE, 'Please enter your current position title': TITLE,
    'In which country do you currently reside?': COUNTRY, 'What country are you based in at the moment?': COUNTRY,
    'Where do you live now? (Country)': COUNTRY, 'Please choose your present country of residence': COUNTRY,
    'If you live in the United States, what state do you live in?': STATE, 'Select the state you presently live in': STATE,
    'Please choose the city where you presently live': CITY, 'Which city are you living in right now?': CITY,
    'City/State where you now live': PLACE, 'Portfolio': PROFILE['portfolio'],
}
BLANK = [
    # Past or several employers
    'Who was your previous employer?', 'Who is your previous employer?', 'Who was your employer before your current one?', 'Name of your former employer', 'List your current and previous employers',
    'What are your current and previous job titles?', 'Current and previous employer', 'What was your previous job title?', 'Who did you work for before?',
    'What company did you last leave?', 'Who else do you currently work for?', 'Which company would you like to work for?', 'Who is your most admired employer?',
    # Someone else, or a fact about the employer
    "Who is your parent's current employer?", "Your spouse's current job title", "What is your reference's current employer?", "Your manager's current job title",
    'Country where your parents currently live', 'What city and state do your parents live in?', "What is your current employer's address?", 'Where is your current employer located?',
    'Who is your contact at your current employer?', 'City and state of your current employer', 'In what city and state is your school?', 'Phone number of your most recent employer',
    # Birth, citizenship, past or future places
    'What country were you born in?', 'City and state where you were born', 'Country of birth', 'Country of citizenship', 'Which country issued your passport?',
    'What city and state did you live in before?', 'Previous country of residence', 'Country where you previously resided', 'In what city and state do you want to live?',
    'Which country will you be living in next summer?', 'Where would you like to be based (city, state)?', 'What city and state do you plan to work in?',
    'Countries where you have lived', 'In which country are you authorized to work?', 'Which country do you live in for tax purposes?',
    'If you are not in the US, which city and state do you live in?', 'If you live outside the US, which country do you live in?', 'What state are you a resident of for tuition?',
    'If located in Canada, in what city and state do you reside?', 'What city or state do you reside in?', 'Is your current employer aware of this application?',
    'Do you live in the country where this job is located?', 'What is your current or expected job title here?', 'Describe your portfolio',
    # 0.3.3 typed the job title, website or LinkedIn address into every one of these
    "Parent's occupation", "Parents\u2019 occupation", "Supervisor\u2019s job title", "Supervisor's website", "Your parent's LinkedIn", 'Expected job title',
    'Dream job title', 'Job title you are applying for', 'How many people do you manage in your current role?', 'What do you like about your current role?',
    'What are your main responsibilities in your current position?', 'When did you start your current position?', 'How many months have you been in your current role?',
    'Reason for leaving your current position', 'What do you do in your current role?', 'What can you do in your current role?', 'What tools do you use in your current role?',
    'Who do you report to in your current position?', 'What is your notice period in your current position?', 'Which team are you on in your current role?',
    'Current job title and company',
]
# Ordinary short titles that 0.3.3 filled and that must keep filling.
TITLES = ['Job title', 'Job Title (current or most recent)', 'Your current title', 'Current position', 'What is your current role?', 'Occupation', 'Position title',
          'Current title (if employed)', "Applicant's current job title", 'Current Job Title / Role', "What's your current job title?"]


async def ask(box, labels, profile, tag='input', wrap='{}'):
    page = await box.page('<form>' + wrap.format(''.join(
        f'<div><label for="q{i}">{x}</label><{"textarea" if x == "Portfolio" or tag == "textarea" else "input"} id="q{i}">'
        + ('</textarea>' if x == 'Portfolio' or tag == 'textarea' else '') + '</div>' for i, x in enumerate(labels))) + '</form>')
    await box.fill(page, profile)
    return dict(zip(labels, await page.evaluate("[...document.querySelectorAll('input,textarea')].map(e=>e.value)")))


async def sentences(box):
    got = await ask(box, list(FILL), PROFILE)
    wrong = {k: v for k, v in got.items() if v and v != FILL[k]}
    blank = [k for k, v in got.items() if not v]
    return not wrong and not blank, f'{len(FILL) - len(wrong) - len(blank)} of {len(FILL)} filled; wrong {wrong}; blank {blank}'


async def negatives(box):
    got = await ask(box, BLANK, PROFILE)
    wrong = {k: v for k, v in got.items() if v}
    return not wrong, f'{len(BLANK)} must stay blank; filled {wrong}'


async def titles(box):
    got = await ask(box, TITLES, PROFILE)
    return all(v == TITLE for v in got.values()), {k: v for k, v in got.items() if v != TITLE}


async def scoped(box):
    """The same good questions under a heading that names someone or somewhere else.

    A previous address says nothing about the current job, so only the place questions are asked there."""
    wrong = {}
    for head in ('Emergency contact', 'Reference 1', 'Parent or guardian', 'Previous employment', 'Previous address', 'Spouse', "Your manager's details"):
        await box.reset()
        got = await ask(box, [k for k, v in FILL.items() if k != 'Portfolio' and not (head == 'Previous address' and v in (EMPLOYER, TITLE))], PROFILE, wrap=f'<fieldset><legend>{head}</legend>{{}}</fieldset>')
        wrong.update({f'{head}: {k}': v for k, v in got.items() if v})
    return not wrong, f'filled under another heading: {wrong}'


async def abroad(box):
    """'If you are in the US' does not apply to a student in Canada."""
    asks = [k for k in FILL if k.startswith('If ')]
    got = await ask(box, asks, ABROAD)
    return not any(got.values()), got


async def no_job(box):
    """Without a current job there is no current employer; a past one is never substituted."""
    asks = [k for k, v in FILL.items() if v in (EMPLOYER, TITLE)]
    got = {k: v for k, v in (await ask(box, asks, IDLE)).items() if v}
    return not got, got


async def portfolio_note(box):
    page = await box.page('<form><label for="p">Portfolio</label><p id="n">Paste a written summary of three projects</p><textarea id="p" aria-describedby="n"></textarea></form>')
    await box.fill(page, PROFILE)
    got = await page.locator('#p').input_value()
    return got == '', got


CASES = [missing_description, vanishing_placeholder, worded_placeholder, present_description, misplaced_description, dropdown_stays, newly_ready,
         sentences, titles, negatives, scoped, abroad, no_job, portfolio_note]


async def main(chosen):
    failed = 0
    async with lab() as box:
        for case in CASES:
            if chosen and case.__name__ not in chosen:
                continue
            await box.reset()
            try:
                good, detail = await asyncio.wait_for(case(box), 90)
            except Exception as error:
                good, detail = False, f'{type(error).__name__}: {str(error)[:300]}'
            failed += not good
            print(f"{'PASS' if good else 'FAIL'} {case.__name__}\n     {detail}")
    print(f'{failed} failed')
    return bool(failed)


if __name__ == '__main__':
    sys.exit(asyncio.run(main(sys.argv[1:])))
