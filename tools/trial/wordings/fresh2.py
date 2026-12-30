import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from harness import lab
import cases_fill as c
BLANK = ['Partner first name','Supervisor first name','Name of spouse','Emergency contact first name','Reference last name','Interviewer name',"Child's name",'Beneficiary full name', 'Pastor email', 'Roommate phone', "Spouse's first name", 'Recruiter email', 'Who referred you? Email', 'Veterinarian phone',
  'Tutor phone number', 'HR contact email', 'Next of kin phone', 'Previous supervisor email', 'Parent or guardian email', 'Lawyer phone',
  'Name of your favorite professor', 'Sibling name', 'Name on bank account', 'Hometown', 'City where you grew up', 'Cities you would relocate to',
  'City of the office you are applying to', 'Which state would you refuse to work in?', 'State where your license was issued',
  "Client's last name", 'Work phone of your manager', 'Email of a colleague who can vouch for you']
FILL = ['Preferred email','Contact email','Primary phone','Telephone','Preferred first name','Preferred phone number','Contact phone number','Email for correspondence', 'First name', 'Legal last name', 'Email address', 'Your email', 'Phone', 'Mobile phone number', 'Contact number', 'Best phone number to reach you',
  'City', 'Current city', 'City of residence', 'State', 'Full name', 'Preferred email address', 'What is your email?', 'Candidate phone number', 'Applicant email', 'Home city']
HEAD = []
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
