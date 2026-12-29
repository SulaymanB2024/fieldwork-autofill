"""Generate a small single-page PDF from the public synthetic benchmark persona.

No real applicant data. Bench trials provide the exact bytes from the committed
fixture only to an isolated offline browser and never return it online.
"""
import json
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import letter

HERE = Path(__file__).resolve().parent
PROFILE = HERE.parent / 'fresh/profile.json'
PDF = HERE / 'Morgan_Testwell_Resume.pdf'


def generate(path=PDF):
    p = json.loads(PROFILE.read_text())
    e, w = p['education'][0], p['experience'][0]
    c = Canvas(str(path), pagesize=letter, invariant=True, pageCompression=0)
    c.setTitle('Synthetic QA fixture for local file selection')
    c.setAuthor('Fieldwork QA')
    c.setFont('Helvetica-Bold', 14)
    c.drawString(54, 735, 'SYNTHETIC QA FIXTURE   /   NO JOB APPLICATION')
    c.setFont('Helvetica-Bold', 22)
    c.drawString(54, 670, p['firstName'] + ' ' + p['lastName'])
    c.setFont('Helvetica', 11)
    c.drawString(54, 640, '   |   '.join(p[k] for k in ['location', 'email', 'phone']))
    for i, (title, line, detail) in enumerate([
        ('Education', e['school'] + '  /  ' + e['degree'] + ', ' + e['major'],
         'Expected graduation ' + e['endDate']),
        ('Experience', w['company'] + '  /  ' + w['jobTitle'], w['description'])
    ]):
        y = 572 - i * 92
        c.setFont('Helvetica-Bold', 14)
        c.drawString(54, y, title)
        c.setFont('Helvetica', 11)
        c.drawString(54, y - 22, line)
        c.drawString(54, y - 39, detail)
    c.showPage()
    c.save()


if __name__ == '__main__':
    generate()
