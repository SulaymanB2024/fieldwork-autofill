import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from harness import lab
import cases_fill as c
BLANK = ["Husband's last name", "Guarantor's first name", "Your manager's full name", "Dean's email", 'Babysitter phone', 'First name of your advisor',
 "Pet's name", 'Last name of person who referred you', "Co-applicant first name", 'Counselor email', 'Email of your department head', 'City of your last employer',
 'City where you attended high school', 'State you were born in', 'Country of birth', 'Phone number of a friend', "Your mentor's phone", 'Company phone', 'School email of registrar', 'Witness name']
FILL = ["Applicant's first name", "Candidate's last name", "Student's email", 'Your first name', 'Your phone number', 'Contact number', 'Preferred email address',
 'Email for correspondence', 'Given name', 'Family name', 'Surname', 'E-mail', 'Cell phone', 'Current state', 'City you live in', 'Where are you currently located?', 'Country', 'Personal email']
HEAD = ['Employment before current role', 'Third most recent position', 'Current position', 'Most recent job', 'Work experience']
async def fields(box, labels):
    page = await box.page('<form>' + ''.join(f'<div><label>{x}<input></label></div>' for x in labels) + '</form>')
    await box.fill(page)
    return dict(zip(labels, await page.evaluate("[...document.querySelectorAll('input')].map(e=>e.value)")))
async def main():
    async with lab() as box:
        await box.reset(); g = await fields(box, BLANK); w = {k: v for k, v in g.items() if v}; print(f'must stay blank: {len(w)} of {len(BLANK)} filled', w)
        await box.reset(); g = await fields(box, FILL); print(f'must fill: blank {[k for k, v in g.items() if not v]}', g)
        for h in HEAD:
            await box.reset(); page = await box.page(f'<form><fieldset><legend>{h}</legend><label>Company<input id="company"></label></fieldset></form>')
            await box.fill(page); print('heading', h, '->', repr(await page.locator('#company').input_value()))
asyncio.run(main())
