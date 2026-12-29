"""Freeze a source-pinned stratified sample independent of form access or eventual scores."""
from pathlib import Path
import json, re, sys, hashlib, urllib.parse, urllib.request, collections, itertools, unicodedata
HERE=Path(__file__).resolve().parent
SHA="617d10d9fffb121c0c819d170a6b33b1dbe91dc0"
SOURCE=f'https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/{SHA}/.github/scripts/listings.json'
SEED="fieldwork-fresh-2026-12-29-v1"
QUOTAS={'Greenhouse':(30,14),'Ashby':(30,14),'Lever':(25,15),'Workday':(20,20)}
def h(x):return hashlib.sha256(x).hexdigest()
def rank(label):return h((SEED+'|'+label).encode())
def norm(s):
 s=re.sub('[^a-z0-9]+','',unicodedata.normalize('NFKD',s).casefold())
 return re.sub(r'(incorporated|corporation|holdings|limited|inc|corp|ltd|llc)$','',s)
def target(url):
 a=urllib.parse.urlparse(url);host=a.hostname
 if a.scheme!='https' or not host or a.netloc!=host:return
 path=a.path.rstrip('/');parts=path.split('/')
 if host.endswith('.myworkdayjobs.com') and '/job/' in path:
  site='Workday';board=host.split('.')[0]
 elif host in ['boards.greenhouse.io','job-boards.greenhouse.io','job-boards.eu.greenhouse.io'] and re.fullmatch('/[^/]+/jobs/[0-9]+',path):
  site='Greenhouse'; board=parts[1]
 elif host in ['jobs.ashbyhq.com','jobs.lever.co','jobs.eu.lever.co'] and re.fullmatch('/[^/]+/[0-9A-Fa-f-]{36}(/apply|/application)?',path):
  site='Ashby' if host=='jobs.ashbyhq.com' else 'Lever'; board=parts[1]
  path='/'.join(parts[:3])+('/application' if site=='Ashby' else '/apply')
 else:return
 return site,norm(board),'https://'+host+path
def build(raw):
 rows=json.loads(raw);past=json.load(open(HERE.parent/'live'/'panel.json'))
 omit={norm(r['employer']) for r in past}
 omit.update(t[1] for r in past if (t:=target(r['url'])))
 groups={site:collections.defaultdict(list) for site in QUOTAS}
 for r in rows:
  if not r.get('active') or not r.get('is_visible',True):continue
  if not (t:=target(r['url'])):continue
  site,board,url=t; company=norm(r['company_name'])
  if not company or not board or board in omit or company in omit:continue
  groups[site][company].append(dict(site=site,employer=r['company_name'],url=url,title=r['title'],listing_id=r['id'],board=board))
 used=set(omit);d={}
 for site,items in groups.items():
  d[site]=[]
  count,extra=QUOTAS[site]
  for company in sorted(items,key=lambda name:rank(site+'|'+name)):
   ok=[r for r in items[company] if r['board'] not in used]
   if not ok or company in used: continue
   selected=min(ok,key=lambda r:rank('opening|'+r['listing_id']))
   used.update([company,selected['board']]); n=len(d[site])+1
   d[site].append(dict(page_id='F'+site[0]+str(n).zfill(3),**selected,reserve=n>count))
   if n>=count+extra:break
 out=[r for reserve in [False,True] for vals in itertools.zip_longest(*[[e for e in d[k] if e['reserve']==reserve] for k in d]) for r in vals if r]
 assert len({norm(r['employer']) for r in out})==len(out)
 assert len({r['board'] for r in out})==len(out)
 assert all(len(d[s])>=n for s,(n,_) in QUOTAS.items())
 payload=json.dumps(out,indent=2,ensure_ascii=False)+'\n'
 sources=dict(repository='SimplifyJobs/Summer2027-Internships',commit=SHA,url=SOURCE,sha256=h(raw),seed=SEED,
   sampling='Active, visible listings on recognized board URLs only. Exclude earlier employers by normalized names and tenant slugs. Stratify by platform, sort distinct employers by seeded SHA-256 rank. Choose a listing per employer by a second independent ranking. Deduplicate names and slugs across platforms. Preserve fixed reserve order.',
   primaryAndReserve=QUOTAS,listingCount=len(rows),activeVisible=sum(1 for r in rows if r.get('active') and r.get('is_visible',True)),
   availableByPlatform={k:{'listings':sum(len(v) for v in groups[k].values()),'distinctNormalizedCompanies':len(groups[k]),'drawn':len(d[k])} for k in groups},
   excludedKeys=sorted(omit),sample_sha256=h(payload.encode()))
 for name,contents in [('sample.json',payload),('sources.json',json.dumps(sources,ensure_ascii=False,indent=2)+'\n')]:
  f=HERE/name
  if f.exists():assert f.read_text()==contents,'Sampling changed. Use a separate study directory'
  else:f.write_text(contents)
 print(json.dumps(sources,indent=2))
if __name__=='__main__':
 build(Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen(SOURCE,timeout=40).read())
