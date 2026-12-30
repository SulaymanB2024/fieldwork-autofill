import json
from pathlib import Path
from playwright.sync_api import sync_playwright
h=Path(__file__).parent
p=json.loads((h/'profile.json').read_text())
p.update(firstName='Jordan',lastName='Testerly',email='jordan.testerly@example.com',schoolEmail='jtesterly@example.edu',phone='+12025550147',
 expectedGraduation='2028-05',location='Columbus, OH',address='100 Sample Street',city='Columbus',state='OH',postalCode='43215',
 linkedin='https://www.linkedin.com/in/jordan-testerly-example',github='https://github.com/jordan-testerly-example',
 website='https://jordantesterly.example.com',portfolio='https://jordantesterly.example.com',company='Acme Sample Co',jobTitle='Data Analyst Intern')
e=p['education'][0]
for k,v in {'school':'The Ohio State University','degree':'Bachelor of Science','major':'Economics','fieldOfStudy':'Economics','endDate':'2028-05','gpa':'3.62','startDate':'2024-08'}.items():
    if k in e: e[k]=v
p['experience']=[{'company':'Acme Sample Co','jobTitle':'Data Analyst Intern','location':'Columbus, OH','startDate':'2026-05','current':True}]
(h/'fake/profile.json').write_text(json.dumps(p,indent=1))
print({k:v for k,v in p['education'][0].items()})
html='<h1>Jordan Testerly</h1><p>jordan.testerly@example.com | +1 202 555 0147 | Columbus, OH</p><h2>Education</h2><p>The Ohio State University, B.S. Economics, May 2028. GPA 3.62/4.0</p><h2>Experience</h2><p>Acme Sample Co, Data Analyst Intern, May 2026 - Present</p><ul><li>Built sample dashboards.</li></ul><h2>Skills</h2><p>Excel, SQL, Python</p>'
with sync_playwright() as pw:
    b=pw.chromium.launch();g=b.new_page();g.set_content(html);g.pdf(path=str(h/'fake/Jordan_Testerly_Resume.pdf'))
