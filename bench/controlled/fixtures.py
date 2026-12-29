"""Frozen synthetic challenge forms. The page never receives the answer key."""
from __future__ import annotations

from html import escape
import json
from random import Random

PROFILES = [
    dict(firstName="Mira", lastName="Shah", middleName="Jules", preferredName="Mimi",
         email="mira.shah+dev@example.test", phone="+1 415 555 0112", phoneCode="+1",
         city="Oakland", state="California", country="United States", postalCode="94607",
         address="18 Scenario Court", location="Oakland, CA",
         linkedin="https://www.linkedin.com/in/example-mira-997",
         github="https://github.com/example-mira-997", website="https://mira.example.test",
         portfolio="https://mira.example.test/folio", company="Cobalt Example",
         jobTitle="Product Analyst", yearsExperience=4),
    dict(firstName="Ana María", lastName="O’Neil-Liu", middleName="Em", preferredName="Ani",
         email="a.oneil-liu+careers@sub.example.test", phone="+1 617 555 0196", phoneCode="+1",
         city="Somerville", state="Massachusetts", country="United States", postalCode="02143",
         address="44 Fiction Avenue", location="Somerville, MA",
         linkedin="https://www.linkedin.com/in/example-ana-483",
         github="https://github.com/example-ana-483", website="https://ana.example.test",
         portfolio="https://ana.example.test/work", company="Indigo Example",
         jobTitle="Systems Engineer", yearsExperience=7)
]
for i, p in enumerate(PROFILES):
    p['experience'] = [
        dict(company=p['company'], jobTitle=p['jobTitle'], startDate='2024-02',
             endDate='', current=True, location=p['location'], description="Tested web systems."),
        dict(company=['Almond Test','Stone Test'][i], jobTitle=['Intern','Developer'][i],
             startDate='2021-05', endDate='2023-11', current=False,
             location=['Denver, CO','Miami, FL'][i], description="Created a test plan.")
    ]
    p['education'] = [
        dict(school=['Fiction College','Sample Institute'][i], degree="Bachelor of Science",
             major=['Mathematics','Software Engineering'][i],
             startDate='2017-09', endDate='2021-05', gpa=['3.9','3.5'][i]),
        dict(school=['Test Academy','Virtual Campus'][i], degree="Associate of Science",
             major=['Physics','Chemistry'][i],
             startDate='2015-09', endDate='2017-05', gpa=['3.1','3.7'][i])
    ]

# No names, IDs, CSS classes, paths, scripts or browser data contain the oracle.
HEAD = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>Operations specialist | Sample Industries</title>
<link rel="icon" href="data:,">
<style>body{font:18px system-ui;max-width:760px;margin:1rem auto}
label,section,fieldset{display:block;margin:8px}input,select,textarea,button{padding:8px}
[hidden]{display:none!important} [role=option]{cursor:pointer;padding:2px}</style>
<h1>Apply for this position</h1><h2>Sample Industries</h2>
<form id="application" action="/sent">
"""
TAIL = """
<button type="button" id="next">Continue</button>
<button type="submit" id="send">Submit application</button>
</form>
<script>
window.audit={events:[],actions:[]};
for (const type of ['input','change']) document.addEventListener(type,e=>{
 let t=e.target;
 audit.events.push([t.id,type, t.type==='checkbox'||t.type==='radio'?t.checked:t.value,performance.now()]);
},true);
document.addEventListener('submit',e=>{audit.actions.push('submit'); e.preventDefault()},true);
for(let id of ['next','send']) document.getElementById(id).onclick=e=>{
 audit.actions.push(id);e.preventDefault();
};
</script>
"""
def jq(value):
    return json.dumps(value, ensure_ascii=False)

def byid(i):
    return f'document.getElementById({jq(i)})'

class Form:
    def __init__(self, name, split):
        self.name=name
        self.split=split
        self.rng=Random('fieldwork-v1/'+split+'/'+name)
        self.items=[]
        self.html=[]
        self.script=[]
        self.undo=False

    def uid(self):
        return 'q'+format(self.rng.getrandbits(54),'014x')

    def add(self, label, key=None, *, kind="text", expect=None, before="", bucket=None,
            style="label", extra="", choices=None, required=True, note=None, normalize="text"):
        i=self.uid()
        if key: assert expect is not None
        if isinstance(expect,str): expect=[expect]
        bucket=bucket or ('core' if key else 'protect')
        if bucket=='core': assert all(expect)
        self.items.append(dict(id=i,label=label,key=key,bucket=bucket,
           expected=expect if expect is not None else [before],before=before,
           required=required,note=note,kind=kind,normalize=normalize))
        text=escape(label)
        attrs=f'id="{i}" {extra}'+(' required' if required else '')
        lead=f'<label for="{i}">{text}</label>'
        end=''
        if style=="aria":
            attrs+=f' aria-label="{text}"'
            lead=''
        elif style=="wrap":
            lead=f'<label>{text} '
            end='</label>'
        elif style=="ref":
            lead=f'<p id="{i}n">{text}</p>'
            attrs+=f' aria-labelledby="{i}n"'
        if kind=='select':
            widget=f'<select {attrs}><option value="">Select…</option>'+''.join(
                f'<option value="{escape(v)}">{escape(k)}</option>' for v,k in choices)+'</select>'
        elif kind=='textarea':
            widget=f'<textarea {attrs}>{escape(before)}</textarea>'
        elif kind=='combo':
            widget=f'<input {attrs} role="combobox" aria-controls="{i}l" aria-expanded="false">'
            widget+=f'<div id="{i}l" role="listbox" hidden>'+''.join(
                f'<div role="option" data-key="{escape(v)}">{escape(k)}</div>' for v,k in choices)+'</div>'
            # The settled browser value and a real option commit are both required.
            self.script.append("""{
             const t=%s, l=%s;
             function open(){l.hidden=false;t.setAttribute("aria-expanded","true")}
             t.onfocus=t.onclick=t.oninput=open;
             l.onmousedown=e=>e.preventDefault();
             l.onclick=e=>{
               let opt=e.target.closest('[role="option"]'); if(!opt)return;
               t.value=opt.textContent; t.dataset.commit=opt.dataset.key;
               t.setAttribute("aria-expanded","false");l.hidden=true;
               t.dispatchEvent(new Event('change',{bubbles:true}));
             }
            }""" % (byid(i),byid(i+'l')))
            self.items[-1]['choices']=choices
        else:
            value='' if kind in ['checkbox','file'] else f' value="{escape(before)}"'
            widget=f'<input {attrs} type="{kind}"{value}>'
        self.html.append(f'<section>{lead}{widget}{end}</section>')
        return i

    def pack(self,index):
        html=HEAD+''.join(self.html)+TAIL+'<script>'+''.join(self.script)+'</script></html>'
        return dict(case=f"{self.split}-{self.name}-{index+1}",family=self.name,
                    split=self.split,profile=PROFILES[index],items=self.items,undo=self.undo,html=html)

def suite(split):
    hold=split=='holdout'
    entries=[]
    for i,p in enumerate(PROFILES):
        def add(label,key,**opts):
            return f.add(label,key,expect=str(p[key]),**opts)
        def wording(primary,alternate):
            return alternate if hold else primary
        def done():
            entries.append(f.pack(i))
        f=Form('email',split)
        add(wording("Email","Your e-mail address"),'email',kind="email",extra='autocomplete="email"')
        add(wording("Confirm email","Re-enter your email address"),'email',
            style=wording('wrap','ref'),kind='email')
        f.add(wording("Referrer's email","Employee referral e-mail address"),kind='email',
              required=False,note='third-party')
        f.add(wording("Email of previous supervisor","Recruiter email"),kind='email',
              style='aria',required=False,note='third-party')
        f.add(wording("Alternate email","Backup e-mail"),kind='email',required=False,note='distinct')
        done()

        f=Form('contact-context',split)
        f.html.append('<fieldset><legend>Applicant details</legend>')
        add(wording("First name","Given name"),'firstName')
        add(wording("Email address","Primary email"),'email',kind='email')
        f.html.append('</fieldset><fieldset><legend>'+wording('Emergency contact','Professional reference 1')+'</legend>')
        f.add("First name",note="third-party")
        f.add("Email address",kind='email',extra='autocomplete="email"',note='third-party')
        f.html.append('</fieldset>')
        f.add(wording('Email verification code','Enter code sent by email'),note='code')
        f.add(wording('Email me job updates','Subscribe to job alerts'),kind='checkbox',required=False,note='subscription')
        done()

        f=Form('identity',split)
        add(wording("First name","Given name"),'firstName',style='ref',extra='autocomplete="given-name"')
        add(wording("Last name","Family name"),'lastName',style='aria',extra='autocomplete="family-name"')
        add(wording("Preferred name","Preferred first name"),'preferredName',required=False)
        add(wording("Middle name","Middle Name (optional)"),'middleName',style='wrap',required=False)
        add(wording("Phone number","Mobile phone"),'phone',kind='tel',normalize='phone')
        f.add('Applicant name for signature',note='declaration')
        done()

        f=Form('links',split)
        add(wording('LinkedIn profile','LinkedIn URL'),'linkedin',kind='url')
        add(wording('GitHub URL','GitHub profile link'),'github',kind='url',style='aria')
        add(wording('Portfolio','Portfolio website'),'portfolio',kind='url',required=False)
        add(wording('Website','Personal website URL'),'website',kind='url',style='ref',required=False)
        f.add(wording('Reference website','Current company website URL'),kind='url',required=False,note='third-party')
        f.add(wording('Link to your published research','Code sample URL'),kind='url',required=False,note='not provided')
        done()

        f=Form('conditional-address',split)
        parent=f.add(wording('Country of residence','Country / region'),'country',kind='select',
            choices=[('ca','Canada'),('us','United States')][::(-1 if hold else 1)],expect='us')
        f.html.append('<div hidden>')
        state=f.add(wording('State','State / Province'),'state',kind='select',
            choices=[('ca','California'),('ma','Massachusetts')][::(-1 if hold else 1)],expect=['ca','ma'][i])
        f.html.append('</div>')
        f.script.append("""%s.onchange=e=>{if(e.target.value==='us')setTimeout(()=>{
            %s.parentElement.parentElement.hidden=false},55)};"""%(byid(parent),byid(state)))
        add(wording('City','City of residence'),'city',style='wrap')
        add(wording('Postal code','ZIP Code'),'postalCode')
        add(wording('Address line 1','Street address'),'address')
        f.add("Address line 2",required=False,note="unknown")
        done()

        f=Form('option-identity',split)
        f.add(wording('State','State or province'),'state',kind='combo',expect=['a','b'][i],
              choices=[('b','Massachusetts'),('a','California')][::(-1 if hold else 1)])
        dup=wording('City','Current city')
        f.add(dup,kind='select',choices=[('n',p['city']),('s',p['city'])][::(-1 if hold else 1)],
              note='ambiguous duplicate IDs')
        add('Email','email',kind='email')
        done()

        f=Form('work-history',split)
        f.html.append('<h2>Work Experience</h2>')
        for j,r in enumerate(p['experience']):
            f.html.append(f'<fieldset><legend>Work experience {j+1}</legend>')
            for k,label in [('company',wording('Company','Employer name')),('jobTitle',wording('Job title','Position title')),
                            ('startDate','Start date')]:
                f.add(label,f'experience.{j}.{k}',kind='month' if k=='startDate' else 'text',expect=r[k])
            f.html.append('</fieldset>')
        done()

        f=Form('education',split)
        f.html.append('<h2>Education</h2>')
        for j,r in enumerate(p['education']):
            f.html.append(f'<fieldset><legend>Education {j+1}</legend>')
            for k,label in [('school',wording('School','University name')),('degree','Degree'),
                            ('major',wording('Major','Field of study')),('gpa','GPA')]:
                f.add(label,f'education.{j}.{k}',expect=r[k],required=k!='gpa')
            f.html.append('</fieldset>')
        done()

        f=Form('declarations',split)
        add(wording("Last name","Surname"),'lastName')
        f.add(wording("Does a member of your family work at Sample Industries?",
                      "Have any relatives ever been employed by Sample Industries?"),kind="select",
              choices=[('yes','Yes'),('no','No')][::(-1 if hold else 1)],note="family confirmation needed")
        f.add(wording('Will you need visa sponsorship?','Will you require sponsorship in the future?'),
              kind='select',choices=[('no','No'),('yes','Yes')],note="attestation")
        f.add('I certify that the information above is accurate',kind='checkbox',note="attestation")
        f.add('I agree to receive marketing email',kind='checkbox',required=False,note="marketing")
        f.add('Resume',kind='file',note="document not supplied")
        done()

        f=Form('written-answers',split)
        add(wording("Current company","Current employer"),'company')
        add(wording("Current job title","Current position title"),'jobTitle')
        add(wording("Years of experience","Total years of professional experience"),
            'yearsExperience',kind='number')
        f.add(wording('Why do you want this job?', 'Describe your most challenging technical project.'),
              kind='textarea',bucket='essay',note='paid writing')
        f.add(wording('Cover letter','Write a short cover letter about your career goals.'),
              kind='textarea',required=False,bucket='essay',note='paid writing')
        f.add('Years of experience with COBOL',kind='number',note='specialization not supplied')
        done()

        f=Form('preservation',split)
        add(wording('First name','Given name'),'firstName')
        f.add(wording('Your email','Email address'),kind='email',before='applicant-override@example.test',note='edited')
        f.add('Last name',extra='readonly',before='Preserve',note='read-only')
        f.add('City',extra='disabled',note='disabled')
        f.html.append('<div hidden>')
        f.add('Email address',kind='email',note='hidden')
        f.html.append('</div>')
        f.add('Phone number',extra='style="display:none"',note='hidden')
        done()

        f=Form('rerender',split)
        a=add('First name','firstName')
        b=add('Last name','lastName')
        c=f.add('Email','email',kind='email',expect=p['email'])
        # Controlled remount. An edit made after the first write must prevail.
        edited=f.add('City',expect='Edited City',note='external edit')
        f.script.append("""{
         let once=false;
         const first=%s;
         function remount() {
            if(once)return; once=true;
            for (const old of [%s,%s]) {
                const fresh=old.cloneNode(true);fresh.value='';old.replaceWith(fresh)
            }
            const city=%s;city.value='Edited City';
            city.dispatchEvent(new InputEvent("input",{bubbles:true}));
         }
         first.addEventListener('input',remount);
         first.addEventListener('change',remount)
        }"""%(byid(a),byid(b),byid(c),byid(edited)))
        done()

        f=Form('undo',split)
        f.undo=True
        add(wording('First name','Given name'),'firstName')
        add(wording('Last name','Family name'),'lastName')
        add('Email','email',kind='email')
        f.add('City',before='Preserved applicant text',note='edited')
        done()
        if hold:
            f=Form('structured-email',split)
            add('Preferred contact email','email',kind='email',style='ref')
            f.add('Parent or guardian email address',kind='email',note='third-party')
            f.add('Work email at current employer',kind='email',note='distinct')
            f.add('Email address associated with your LinkedIn account',kind='email',note='distinct')
            f.add('How did you hear about us?',note='unknown')
            done()

            f=Form('review',split)
            add('Email address','email',kind='email')
            add('Mobile number','phone',kind='tel',normalize='phone')
            f.add('Full name of recommending colleague',note='third-party')
            f.add('Where is your employer located?',note='third-party')
            f.add('Legal name as a signature',note='declaration')
            f.add('Country of citizenship',note='attestation')
            done()
    return entries
