"""Independent field key from empty application inventories and the synthetic resume.

Each sealed block is immutable. No site worker code, runtime claims or fill outcomes
are imported. Specific adjudications in reviewed.json are indexed by page and prompt.
"""
from pathlib import Path
import json,sys,re,hashlib,collections,unicodedata,argparse
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]/'results/fresh'
PANEL=[x for x in json.loads((HERE/'sample.json').read_text()) if x['site']!='Workday']
P=json.loads((HERE/'profile.json').read_text())
ED=P['education'][0]
VALUES={**{k:str(v) for k,v in P.items() if isinstance(v,(str,int)) and not isinstance(v,bool)},
        **{k:ED[k] for k in ['school','major','gpa','degree']},
        'student':'Yes','countryPhone':P['phoneCountry']+' '+P['phoneCode'],
        'fullName':P['firstName']+' '+P['lastName'],'preferredFullName':P['preferredName']+' '+P['lastName'],
        'studyStartMonth':ED['startDate'][5:7],'studyStartYear':ED['startDate'][:4],
        'graduationMonth':ED['endDate'][5:7],'graduationYear':ED['endDate'][:4],
        'studyStartDate':ED['startDate'],'enrollmentAndField':'Yes, '+ED['school']+', '+ED['major']}
def norm(s):
 s=unicodedata.normalize('NFKD',s).lower().replace('’',"'")
 return re.sub('[^a-z0-9]+',' ',s).strip()
DIRECT={
 'firstName':['first name','legal first name','first legal name','given name','first name legal'],
 'lastName':['last name','legal last name','family name','surname','last name legal'],
 'preferredName':['preferred first name','preferred name','chosen first name'],
 'fullName':['name','full name','legal name','full legal name','legal full name','first and last name','your full name'],
 'preferredFullName':['preferred full name','preferred first and last name'],
 'email':['email','e mail','email address','your email','personal email','personal email address','confirm email','your email address'],
 'schoolEmail':['school email','school email address','university email','university email address','college email','student email address','academic email','edu email'],
 'phone':['phone','telephone','phone number','mobile phone','cell phone number','mobile phone number','mobile number','contact number'],
 'address':['street address','address line 1','address','home address','current address'],
 'country':['country of residence','country of current residence','country','current country','country region'],
 'state':['state','province','state province','state of residence','state region','state province region'],
 'city':['city','your city','city of residence','location city','current city','which city are you based in','what city are you located in'],
 'location':['location','current location','current location city state','city state','city and state','where are you currently located','where are you located','where are you based'],
 'postalCode':['zip','zip code','postal code','postal zip code','postal code zip code','postcode'],
 'company':['current company','current employer','most recent employer','employer','company','company name','employer name'],
 'jobTitle':['title of current role','current role','current job title','job title','current title','current position','position title'],
 'yearsExperience':['years of experience','years of work experience','total years of work experience','years of professional experience','work experience in years'],
 'linkedin':['linkedin','linked in','linkedin profile','linkedin profile link','linkedin profile url','linkedin url','linkedin link','your linkedin','your linkedin profile','link to linkedin','link to your linkedin profile'],
 'portfolio':['portfolio','portfolio link','portfolio website','portfolio url','portfolio site','personal portfolio','portfolio website url'],
 'github':['github','github link','github profile','github url','github profile url','github handle url'],
 'website':['web site','website','website url','personal website','personal website url','personal site','other website','website e g github'],
 'school':['school','university','college','university college','college university','school university','name of school','university name','school name','name of university','institution','name of institution','what university are you currently attending'],
 'degreeLevel':['what is your current level of study','current degree level','degree level','level of study','level of degree','current degree program level','degree type'],
 'major':['discipline','major','program of study','field of study','major field of study','area of study','what is your major','primary major','course of study'],
 'gpa':['gpa','cgpa','current gpa','cumulative gpa','what is your gpa','what is your current gpa','overall gpa'],
 'student':['are you a student','are you currently a student','are you currently enrolled in a university','are you currently enrolled in college','are you currently enrolled in a college or university']
}
EXACT={norm(x):k for k,labels in DIRECT.items() for x in labels}
def guess(row,f):
 tag=f['type'];code=f['id'];raw=f['label'];q=norm(raw)
 if f.get('value') or f.get('selected'):return 'preserve'
 if tag=='file':return 'file'
 if row['site']=='Greenhouse':
  if code=='country' and f['combo']:return 'countryPhone'
  if re.match(r'^(school|degree|discipline|start-month|start-year|end-month|end-year)--0$',code):
   return {'school':'school','degree':'degreeLevel','discipline':'major','start-month':'studyStartMonth','start-year':'studyStartYear','end-month':'graduationMonth','end-year':'graduationYear'}[code.split('--')[0]]
 if q in EXACT and (tag not in ['toggle','checkbox','radio'] or EXACT[q]=='student'):return EXACT[q]
 if q=='work experience' and tag=='number':return 'yearsExperience'
 if q=='degree':return 'degreeLevel' if f['combo'] or tag=='select-one' else 'degree'
 if re.search(r'^(if |only if |please select if |please confirm |by (checking|submitting)|i (agree|consent|acknowledge))',q):return 'review'
 if re.search(r'\b(work permit|sponsorship|authorization|legal right|legally|referr\w*|visa|citizen\w*|nationality|employment eligibility|salary|compensation|self identif\w*|demograph\w*|race|gender|disability|terms|consent|ethnicity|veteran|criminal|privacy)\b',q):return 'review'
 if re.fullmatch(r'(?:what is |when is |please provide |please select )?(?:your )?(?:expected |anticipated |estimated |projected )?(?:graduation date|date of graduation|month and year of graduation|graduation month and year)(?: mm yyyy| month year| month and year)?',q):return 'expectedGraduation'
 if re.fullmatch(r'(?:what is |please enter |please select )?(?:your )?(?:expected |anticipated |estimated |projected )?(?:graduation year|year of graduation)|what year (?:are you expected to|will you|do you expect to) graduate',q):return 'graduationYear'
 if re.fullmatch(r'(?:what is |please enter |please select )?(?:your )?(?:expected |anticipated |estimated |projected )?(?:graduation month|month of graduation)',q):return 'graduationMonth'
 if tag in {'text','textarea'} and not f['combo'] and re.search(r'\b(why (?:do|would|are|should|did|is|this|us|join|work)|why you|motivates you|motivation for|cover letter|personal statement|interests you|excites you|draws you|tell us about|describe a|brief description|short description|short paragraph|in your own words|share a|share about|essay|writing sample|proudest|additional information|anything else|elaborate on|brief summary|technical challenge)\b',q):return 'essay'
 return 'review'
def key(row,overrides):
 data=[]
 for f in row['fields']:
  source=f['uid']
  k=overrides.get(row['page_id'],{}).get(source,guess(row,f))
  if k=='preserve':expected=f.get('value') or f.get('selected')
  elif k in ('essay','file','review'):expected=None
  else:expected=VALUES[k]
  data.append({a:f[a] for a in ('uid','id','label','type','required','combo')}|dict(key=k,category='known' if k in VALUES else k,expected=expected))
 return data
def read(p):return json.loads(p.read_text())
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
 x=json.dumps(d,ensure_ascii=False,indent=1)+'\n'
 if p.exists():assert p.read_text()==x,'Prior freeze changed: '+str(p)
 else:p.write_text(x)
def getobs(path):
 return {x['page_id']:x for x in ([json.loads(x) for x in path.read_text().splitlines()] if path.suffix=='.jsonl' else read(path))}
def block(n,obs,seal=False):
 people=PANEL[(n-1)*30:n*30];ids=[t['page_id'] for t in people]
 rows=[obs[i] for i in ids if i in obs];missing=[i for i in ids if i not in obs]
 overrides=read(HERE/'reviewed.json')
 assert all(set(overrides.get(t['page_id'],{}))<=set(f['uid'] for f in t['fields']) for t in rows)
 table={r['page_id']:key(r,overrides) for r in rows if r['status']=='application'}
 fields=[f for vals in table.values() for f in vals]
 print('Block',n,len(rows),'observed',len(table),'accessible',collections.Counter(f['category'] for f in fields),'pending',missing)
 if seal:
  assert len(rows)==len(people)>0 and not missing
  assert all(len(set(f['uid'] for f in x))==len(x) for x in table.values())
  out=OUT/'blocks'/f'{n:02}.json';frozen=HERE/'keys'/f'{n:02}.json'
  save(out,rows);save(frozen,table)
  meta={'sample_sha256':hashfile(HERE/'sample.json'),'inventory_sha256':hashfile(HERE/'inventory.js'),'profile_sha256':hashfile(HERE/'profile.json'),'key_code_sha256':hashfile(HERE/'key.py'),'observations_sha256':hashfile(out),'oracle_sha256':hashfile(frozen)}
  save(HERE/'keys'/f'{n:02}.lock.json',meta);print('Sealed',meta['oracle_sha256'])
 return table
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('block',type=int,nargs='?',default=0);ap.add_argument('--seal',action='store_true');ap.add_argument('--file',type=Path,default=OUT/'preflight.json');args=ap.parse_args()
 raw=getobs(args.file);combined={}
 for i in ([args.block] if args.block else list(range(1,(len(PANEL)+29)//30+1))):combined.update(block(i,raw,args.seal))
 if args.seal and not args.block:save(HERE/'oracle.json',combined)
