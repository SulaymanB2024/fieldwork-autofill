import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from harness import lab
import cases_fill as c
BLANK = ["Roommate's last name", 'Name of your thesis advisor', 'Email of your internship manager', "Doctor's phone number", 'City of your university', 'State of incorporation',
 'Emergency contact email', "Father's full name", "Employer's phone", 'City of employer', 'Name of your high school principal', 'Phone of a professional reference', "Translator's email", 'Dream state', 'Name of the person completing this form for you', "Legal guardian's last name"]
FILL = ["Applicant's first name", "Candidate's last name", "Student's email", 'Your first name', 'Your phone number', 'Contact number', 'Preferred email address',
 'Email for correspondence', 'Given name', 'Family name', 'Surname', 'E-mail', 'Cell phone', 'Current state', 'City you live in', 'Where are you currently located?', 'Country', 'Personal email']
HEAD = ['Employment before current role', 'Third most recent position', 'Fourth most recent job', 'Job prior to your previous job', 'Penultimate employer', 'First job ever', 'Oldest employment', 'Position held before your last one', 'Current position', 'Most recent job', 'Previous job']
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
