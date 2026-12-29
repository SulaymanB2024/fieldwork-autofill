"""Deterministic, outcome-blind internship draw. No ATS page is visited."""
import collections
import hashlib
import itertools
import json
from pathlib import Path
import re
import sys
import unicodedata
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
REPO = 'SimplifyJobs/Summer2027-Internships'
SHA = 'd46b89e4f17c057e2ae88a3600ce8d2804ddab9c'
SOURCE = f'https://raw.githubusercontent.com/{REPO}/{SHA}/.github/scripts/listings.json'
DIGEST = '17ab994d1e58c5d713374babba43759640ddd4439a624c362540c43264783689'
SEED = 'fieldwork-scale-2026-12-29-v1'
SITES = ('Greenhouse', 'Ashby', 'Lever', 'Workday')
MAX_LISTINGS = 4
ACCESS_ONLY = 60
HISTORY = ('live/panel.json', 'fresh/sample.json', 'workday/panel.json')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rank(label):
    return sha((SEED + '|' + label).encode())


def norm(s):
    s = re.sub('[^a-z0-9]+', '', unicodedata.normalize('NFKD', s).casefold())
    return re.sub(r'(incorporated|corporation|holdings|limited|inc|corp|ltd|llc)$', '', s)


def target(url):
    a = urllib.parse.urlsplit(url)
    host = a.hostname
    if a.scheme != 'https' or not host or a.netloc != host:
        return
    path = a.path.rstrip('/')
    parts = path.split('/')
    if re.fullmatch(r'[a-z0-9-]+\.wd[0-9]+\.myworkdayjobs\.com', host) and '/job/' in path:
        site, board = 'Workday', host.split('.')[0]
    elif host in ('boards.greenhouse.io', 'job-boards.greenhouse.io', 'job-boards.eu.greenhouse.io') and re.fullmatch(r'/[^/]+/jobs/[0-9]+', path):
        site, board = 'Greenhouse', parts[1]
    elif host in ('jobs.ashbyhq.com', 'jobs.lever.co', 'jobs.eu.lever.co') and re.fullmatch(r'/[^/]+/[0-9A-Fa-f-]{36}(/apply|/application)?', path):
        site, board = ('Ashby' if host == 'jobs.ashbyhq.com' else 'Lever'), parts[1]
        path = '/'.join(parts[:3]) + ('/application' if site == 'Ashby' else '/apply')
    else:
        return
    return site, norm(urllib.parse.unquote(board)), 'https://' + host + path


def history():
    # The original 24-page live benchmark is wholly included in live/panel.json.
    return [row for f in HISTORY for row in json.loads((HERE.parent / f).read_bytes())]


def keys(r, t):
    names = {norm(r.get('employer') or r.get('company_name', ''))}
    if t:
        names.add(t[1])
    a = urllib.parse.urlsplit(r.get('company_url') or '')
    if a.hostname == 'simplify.jobs' and a.path.startswith('/c/'):
        names.add(norm(urllib.parse.unquote(a.path[3:].strip('/'))))
    return names - {''}


def aliases(rows, prior):
    neighbors = collections.defaultdict(set)
    omitted = set()
    for r in itertools.chain(rows, prior):
        names = keys(r, target(r['url']))
        if 'employer' in r:
            omitted.update(names)
        for name in names:
            neighbors[name].update(names)
    component = {}
    for name in sorted(neighbors):
        if name in component:
            continue
        stack = [name]
        while stack:
            x = stack.pop()
            if x not in component:
                component[x] = name
                stack.extend(neighbors[x])
    excluded = {component[x] for x in omitted}
    return component, {x for x in component if component[x] in excluded}


def active(r):
    return bool(r['active'] and r.get('is_visible', True))


def encode(x):
    return (json.dumps(x, ensure_ascii=False, indent=2) + '\n').encode()


def build(raw):
    if sha(raw) != DIGEST:
        raise ValueError('Expected the pinned SimplifyJobs source digest')
    rows = json.loads(raw)
    components, omitted = aliases(rows, history())
    pool = {site: collections.defaultdict(list) for site in SITES}
    seen_urls = set()
    for r in sorted(rows, key=lambda r: rank('opening|' + r['id'])):
        t = target(r['url'])
        if not t or not active(r):
            continue
        site, board, url = t
        company = norm(r['company_name'])
        if not board or not company or keys(r, t) & omitted or url in seen_urls:
            continue
        seen_urls.add(url)
        family = components[company]
        assert family == components[board]
        pool[site][family].append(dict(
            site=site, employer=r['company_name'], url=url, title=r['title'],
            listing_id=r['id'], board=board, employer_id='E' + rank('family|' + family)[:12]))
    # Take every new employer group on public forms. Keep every repeated opening
    # distinct, capping volume per group. Workday cannot displace a public draw.
    groups = collections.defaultdict(list)
    for site in SITES[:-1]:
        for family, offerings in pool[site].items():
            groups[family].extend(offerings)
    waves = [{s: [] for s in SITES} for _ in range(MAX_LISTINGS + 1)]
    for family, offerings in groups.items():
        offerings.sort(key=lambda x: rank('opening|' + x['listing_id']))
        for w, item in enumerate(offerings[:MAX_LISTINGS]):
            waves[w][item['site']].append((family, item))
    wd = pool['Workday']
    available = sorted(wd.keys() - groups.keys(), key=lambda k: rank('Workday|' + k))
    for family in available[:ACCESS_ONLY]:
        waves[-1]['Workday'].append((family, wd[family][0]))
    output = []
    counts = collections.Counter()
    for w, wave in enumerate(waves):
        strata = []
        for site in SITES:
            ranked = sorted(wave[site], key=lambda pair: rank(f'{site}|{pair[0]}'))
            strata.append([item for _, item in ranked])
        for batch in itertools.zip_longest(*strata):
            for item in filter(None, batch):
                site = item['site']
                counts[site] += 1
                wd_row = site == 'Workday'
                output.append(dict(page_id=f'S{site[0]}{counts[site]:03}', **item, reserve=False,
                                   cohort='access' if wd_row else ('repeat' if w else 'primary'),
                                   wave=1 if wd_row else w + 1))
    assert len({x['listing_id'] for x in output}) == len({x['url'] for x in output}) == len(output)
    assert counts['Workday'] == ACCESS_ONLY
    sources = dict(
        repository=REPO, commit=SHA, url=SOURCE, sha256=DIGEST, seed=SEED,
        listingCount=len(rows), activeVisible=sum(map(active, rows)),
        previous_sha256={p: sha((HERE.parent / p).read_bytes()) for p in HISTORY},
        excludedKeys=sorted(omitted), maxListingsPerPublicEmployer=MAX_LISTINGS,
        accessiblePlatformDraw='One listing per unseen employer, plus up to three additional '
                               'distinct openings per group. No substitutions for failures.',
        workdayDraw='60 disjoint unseen employer groups for access only.',
        availableByPlatform={s: dict(listings=sum(map(len, pool[s].values())),
                                     distinctEmployerGroups=len(pool[s]), drawn=counts[s],
                                     cohorts=dict(collections.Counter(x['cohort'] for x in output
                                                                      if x['site'] == s)))
                             for s in SITES},
        selectedSourceCounts=dict(collections.Counter(r['source'] for r in rows if
                                  r['id'] in {o['listing_id'] for o in output})),
        sample_sha256=sha(encode(output)))
    return output, sources


def main():
    raw = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else urllib.request.urlopen(SOURCE, timeout=60).read()
    draw, sources = build(raw)
    for name, content in [('sample.json', draw), ('sources.json', sources)]:
        path = HERE / name
        if path.exists():
            if path.read_bytes() != encode(content):
                raise ValueError(f'Frozen artifact mismatch in {name}')
        else:
            path.write_bytes(encode(content))
    print(json.dumps(sources['availableByPlatform'], indent=2), sources['sample_sha256'])


if __name__ == '__main__':
    main()
