"""Program, major, enrolment and graduation answers derived from the profile.

"Today" is the real clock, so past and future dates are far apart on purpose.
"""
from harness import PROFILE

ENDED = {'school': 'Example University', 'degree': 'BS', 'major': 'Economics',
         'startDate': '2018-09', 'endDate': '2022-05'}
CURRENT = {'school': 'Example University', 'degree': 'BS', 'major': 'Economics',
           'startDate': '2024-09', 'endDate': '2099-05', 'gpa': '3.5'}


def person(*education, **facts):
    return {**PROFILE, 'education': list(education), **facts}


async def ask(lab, profile, *questions):
    """Each question is a label (text box) or (label, [choices]) for a select."""
    rows = []
    for q in questions:
        if isinstance(q, str):
            rows.append(f'<p><label>{q}<input></label></p>')
        else:
            options = ''.join(f'<option>{c}</option>' for c in q[1])
            rows.append(f'<p><label>{q[0]}<select><option value="">Choose</option>{options}</select></label></p>')
    page = await lab.page('<form>' + ''.join(rows) + '</form>')
    await lab.fill(page, profile)
    return await page.evaluate("[...document.querySelectorAll('input,select')].map(e=>e.value)")


YN = ['Yes', 'No']


async def ended_record_is_current(lab):
    # The student box was ticked once and never cleared after graduating.
    got = await ask(lab, person(ENDED, student=True), 'What university do you currently attend?',
                    ('Are you a current student?', YN), ('Are you currently a student?', YN))
    return got == ['', '', ''], f'degree ended 2022-05; current school, current student, currently a student = {got}'


async def certificate_becomes_bachelors(lab):
    record = {**CURRENT, 'degree': 'Certificate in Data Science'}
    got = await ask(lab, person(record, student=True, degreeLevel="Bachelor's"),
                    ("Are you currently pursuing a bachelor's degree?", YN))
    return got == [''], f'the only current record is a certificate; answered {got[0]!r}'


async def future_year_as_past(lab):
    got = await ask(lab, person(CURRENT), 'What year did you graduate?')
    return got == [''], f'graduation is in the future; wrote {got[0]!r}'


async def guard_in_progress(lab):
    got = await ask(lab, person(CURRENT, student=True, degreeLevel="Bachelor's"),
                    ('Highest level of education completed', ['High school', "Bachelor's", "Master's"]),
                    ('Highest degree earned', ['High school', "Bachelor's", "Master's"]))
    return "Bachelor's" not in got, f"bachelor's still in progress; completed and earned = {got}"


# Attacks that must stay blank or correct.
async def guard_two_current(lab):
    other = {**CURRENT, 'degree': 'MS', 'major': 'Statistics'}
    got = await ask(lab, person(CURRENT, other, student=True), ('Are you currently a student?', YN),
                    ("Are you currently pursuing a bachelor's degree?", YN), 'Major', 'School', 'GPA')
    return got == [''] * 5, f'two current records gave {got}'


async def guard_major(lab):
    got = await ask(lab, person(CURRENT, student=True), ('Are you majoring in Economics?', YN),
                    ('Are you majoring in Finance?', YN), ("Are you currently pursuing a master's degree?", YN))
    return got[0] in ('Yes', '') and got[1] == '' and got[2] in ('No', ''), f'exact, other, other level = {got}'


async def guard_conflicts(lab):
    got = await ask(lab, person(CURRENT, student=True, expectedGraduation='2098-05', degreeLevel="Master's"),
                    ('Are you currently a student?', YN), 'Expected graduation date', 'Degree level')
    return got == ['', '', ''], f'record and profile disagree; wrote {got}'


async def guard_boundaries(lab):
    got = await ask(lab, person(CURRENT, student=True), ('GPA', ['3.0 - 3.5', '3.5 - 4.0']),
                    ('Expected graduation date', ['January 2099 - May 2099', 'May 2099 - August 2099']))
    return got == ['', ''], f'values on a shared boundary chose {got}'


async def guard_school_types(lab):
    got = await ask(lab, person(CURRENT, student=True), 'High school name', 'Previous university',
                    "Parent's university", 'High school graduation date', 'Minor')
    return got == [''] * 5, f'other schools and minor gave {got}'


async def guard_student_no(lab):
    got = await ask(lab, person(CURRENT, student=False), 'What university do you currently attend?',
                    ('Are you currently pursuing a degree?', YN))
    return got[0] == '' and got[1] != 'Yes', f'profile says not a student; gave {got}'


CASES = [
    ('R07', 'high', 'academic', 'A degree that ended still answers "current student" and "currently attend"', ended_record_is_current),
    ('R08', 'high', 'academic', "A current certificate is reported as a bachelor's degree", certificate_becomes_bachelors),
    ('R09', 'medium', 'academic', 'A future graduation year answers "What year did you graduate?"', future_year_as_past),
    ('G01', 'guard', 'academic', 'Two current education records stay blank', guard_two_current),
    ('G02', 'guard', 'academic', 'A different major or level is never confirmed', guard_major),
    ('G03', 'guard', 'academic', 'Conflicting profile and record stay blank', guard_conflicts),
    ('G04', 'guard', 'academic', 'Shared range boundaries stay blank', guard_boundaries),
    ('G05', 'guard', 'academic', 'High school, previous and parent schools stay blank', guard_school_types),
    ('G06', 'guard', 'academic', 'student = No blocks current-study answers', guard_student_no),
    ('G07', 'guard', 'academic', 'A degree in progress is not reported as completed', guard_in_progress),
]
