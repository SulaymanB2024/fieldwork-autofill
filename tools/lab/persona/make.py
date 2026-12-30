"""Writes the made-up applicant's person.json and résumé PDF. Everything here is fictional."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).parent
jobs = [
  dict(company='Acme Sample Co', jobTitle='Data Analyst Intern', location='Columbus, OH', startDate='2026-05', current=True, bullets=[
    'Built 6 SQL and Tableau dashboards that the sales team uses in its weekly pipeline review.',
    'Automated a monthly revenue report in Python, cutting preparation from 5 hours to 20 minutes.',
    'Interviewed 14 account managers to define the metrics for customer retention.']),
  dict(company='Buckeye Student Consulting', jobTitle='Project Lead', location='Columbus, OH', startDate='2025-09', endDate='2026-04', bullets=[
    'Led a team of 5 students on a pricing study for a local software company.',
    'Presented recommendations to the founders, who adopted a new three-tier price list.']),
  dict(company='Riverside Community Tutoring', jobTitle='Math Tutor', location='Columbus, OH', startDate='2024-09', endDate='2025-05', bullets=[
    'Tutored 12 high school students in algebra and statistics each week.']),
]
profile = dict(firstName='Jordan', lastName='Testerly', email='jordan.testerly@example.com', schoolEmail='jtesterly@example.edu',
  phone='+12025550147', phoneCode='+1', phoneCountry='United States', student=True, degreeLevel="Bachelor's", expectedGraduation='2028-05',
  location='Columbus, OH', address='100 Sample Street', city='Columbus', state='OH', postalCode='43215', country='United States',
  linkedin='https://www.linkedin.com/in/jordan-testerly-example', github='https://github.com/jordan-testerly-example',
  website='https://jordantesterly.example.com', portfolio='https://jordantesterly.example.com',
  company='Acme Sample Co', jobTitle='Data Analyst Intern', yearsExperience='1',
  education=[dict(school='The Ohio State University', schoolCountry='United States', degree='Bachelor of Science', major='Economics',
    startDate='2024-08', endDate='2028-05', graduationTerm='Spring 2028', gpa='3.62', gpaScale='4.0')],
  experience=[{**{k: v for k, v in j.items() if k != 'bullets'}, 'description': ' '.join(j['bullets'])} for j in jobs],
  answers=dict(confirmed='2026-12-30', workAuthorized='Yes', sponsorship='No', over18='Yes', onsite='Yes', relocate='Yes', languages='English',
    source='Internships.com', familyEmployers='Buckeye Sample Bank', conflicts='No', government='No', nonCompete='No', criminal='No', applied='No',
    referred='No', accommodation='No', notices='Yes', citizenship='Citizen', gender='Woman', pronouns='She/her', hispanic='No', race='White',
    lgbtq='No', transgender='No', orientation='Straight', disability='No', veteran='No', firstGen='No', startDate='2027-05-17', salary='30 per hour'))
(HERE / 'person.json').write_text(json.dumps(profile, indent=1, ensure_ascii=False) + '\n')
mon = lambda s: ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(s[5:]) - 1] + ' ' + s[:4] if s else 'Present'
work = ''.join(f"<p class=r><b>{j['jobTitle']}</b>, {j['company']}<span>{mon(j['startDate'])} – {mon(j.get('endDate'))}</span></p><ul>{''.join(f'<li>{b}</li>' for b in j['bullets'])}</ul>" for j in jobs)
html = f"""<style>body{{font:11pt/1.42 Georgia,serif;color:#1c1c1c}}h1{{font-size:22pt;margin:0;font-weight:400}}h2{{font:700 9.5pt Helvetica;margin:19px 0 7px;border-bottom:1px solid #999;padding-bottom:3px}}p{{margin:3px 0}}ul{{margin:2px 0 11px;padding-left:18px}}.r span{{float:right}}</style>
<h1>Jordan Testerly</h1><p>Columbus, OH · (202) 555-0147 · jordan.testerly@example.com</p><p>linkedin.com/in/jordan-testerly-example · github.com/jordan-testerly-example · jordantesterly.example.com</p>
<h2>Education</h2><p class=r><b>The Ohio State University</b>, B.S. Economics<span>Expected May 2028</span></p><p>GPA 3.62/4.0. Coursework: Econometrics, Statistics, Databases, Corporate Finance</p>
<h2>Experience</h2>{work}<h2>Skills</h2><p>SQL, Python, Tableau, Excel, R, Figma, Git</p>"""
with sync_playwright() as pw:
    b = pw.chromium.launch(); g = b.new_page(); g.set_content(html)
    g.pdf(path=str(HERE / 'Jordan_Testerly_Resume.pdf'), format='Letter', margin=dict(top='0.8in', bottom='0.8in', left='0.9in', right='0.9in')); b.close()
