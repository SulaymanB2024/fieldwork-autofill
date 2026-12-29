"""Count application systems other than Ashby, Greenhouse, Lever and Workday in the pinned index.

python -B bench/ats/count.py                 fetch the pinned file, verify its digest, write results/ats/counts.json
python -B bench/ats/count.py listings.json   the same from a local copy, without the network

A system is named only when the URL itself says so: its hostname, a marker the index
adds (ats=..., icims=1) or a path that belongs to one product. Everything else stays
"unidentified", so every named count is a lower bound.
"""
from pathlib import Path
import collections, hashlib, json, re, sys, unicodedata, urllib.parse, urllib.request

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE.parent / 'fresh' / 'sources.json').read_text())
OUT = HERE.parent.parent / 'results' / 'ats' / 'counts.json'
COVERED = 'Ashby, Greenhouse, Lever, Workday'
HOSTS = {
    COVERED: ['myworkdayjobs.com', 'myworkdaysite.com', 'greenhouse.io', 'ashbyhq.com', 'lever.co'],
    'SAP SuccessFactors': ['successfactors.com', 'successfactors.eu', 'jobs2web.com', 'jobs.hr.cloud.sap'],
    'iCIMS': ['icims.com', 'jibeapply.com'],
    'Oracle Recruiting Cloud': ['oraclecloud.com'],
    'UKG Pro Recruiting': ['ultipro.com', 'ultipro.ca', 'ukg.net'],
    'ADP': ['adp.com'],
    'SmartRecruiters': ['smartrecruiters.com'],
    'Eightfold': ['eightfold.ai'],
    'Workable': ['workable.com'],
    'Paylocity': ['paylocity.com'],
    'BambooHR': ['bamboohr.com'],
    'Cornerstone': ['csod.com'],
    'Avature': ['avature.net'],
    'Dayforce': ['dayforcehcm.com'],
    'JazzHR': ['applytojob.com'],
    'ClearCompany': ['clearcompany.com'],
    'Recruitee': ['recruitee.com'],
    'BrassRing': ['brassring.com'],
    'Rippling': ['rippling.com'],
    'Jobvite': ['jobvite.com'],
    'Paycor': ['recruitingbypaycor.com'],
    'Oracle Taleo': ['taleo.net'],
    'Paycom': ['paycomonline.net'],
    'Pinpoint': ['pinpointhq.com'],
    'Teamtailor': ['teamtailor.com'],
}
MARKERS = {'successfactors': 'SAP SuccessFactors', 'pinpointhq': 'Pinpoint', 'teamtailor': 'Teamtailor'}


def norm(name):
    """Same employer normalisation as bench/fresh/sample.py."""
    s = re.sub('[^a-z0-9]+', '', unicodedata.normalize('NFKD', name).casefold())
    return re.sub(r'(incorporated|corporation|holdings|limited|inc|corp|ltd|llc)$', '', s)


def system(url):
    parts = urllib.parse.urlparse(url)
    host = (parts.hostname or '').lower()
    query = dict(urllib.parse.parse_qsl(parts.query))
    for name, suffixes in HOSTS.items():
        if any(host == s or host.endswith('.' + s) for s in suffixes):
            return name
    if 'gh_jid' in query or 'ashby_jid' in query or 'lever-source' in query:
        return COVERED
    if query.get('ats') in MARKERS:
        return MARKERS[query['ats']]
    if query.get('icims') == '1':
        return 'iCIMS'
    if '/hcmUI/CandidateExperience' in parts.path:
        return 'Oracle Recruiting Cloud'
    return 'unidentified'


def count(raw):
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SOURCES['sha256']:
        sys.exit('This is not the pinned index: sha256 ' + digest)
    rows = [r for r in json.loads(raw) if r.get('active') and r.get('is_visible', True)]
    listings = collections.Counter()
    employers = collections.defaultdict(set)
    for row in rows:
        name = system(row['url'])
        listings[name] += 1
        employers[name].add(norm(row['company_name']))
    order = sorted(listings, key=lambda n: (-len(employers[n]), -listings[n], n))
    return dict(
        commit=SOURCES['commit'], sha256=digest, activeVisible=len(rows),
        ranking='Distinct employers, then listings. Named only from the URL, so named counts are lower bounds.',
        systems=[dict(system=n, employers=len(employers[n]), listings=listings[n])
                 for n in order if n not in (COVERED, 'unidentified')],
        alreadyCovered=dict(employers=len(employers[COVERED]), listings=listings[COVERED]),
        unidentified=dict(employers=len(employers['unidentified']), listings=listings['unidentified']))


if __name__ == '__main__':
    data = (Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1
            else urllib.request.urlopen(SOURCES['url'], timeout=60).read())
    result = count(data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + '\n')
    for row in result['systems'][:12]:
        print('%-26s %4d employers %5d listings' % (row['system'], row['employers'], row['listings']))
    print('already covered', result['alreadyCovered'], '| unidentified', result['unidentified'])
