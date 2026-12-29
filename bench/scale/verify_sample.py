"""Offline verification of the public draw, preflight and blank keys only."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path

import key
import sample

HERE, OUT = key.HERE, key.OUT
SAMPLE = '9eb1ddd2d5191b8759a1eb6d8d6f3110d5df954a1c277819200b99a6f3d82a46'
SOURCES = '4ea257347691fab6732ead802b6a387336f1b52bf6b9629fbf7656f1fad0738d'
FREEZE = '667036fed12402f251f5eddb12435496034dee64718ee6bd1cfb653c77174c3c'
read = key.read


def index(items):
    out = {x['page_id']: x for x in items}
    assert len(out) == len(items), 'Duplicate IDs'
    return out


def draw(source=None):
    data = read(HERE / 'sample.json')
    src = read(HERE / 'sources.json')
    if source:
        assert sample.build(source.read_bytes()) == (data, src)
    assert key.digest(HERE / 'sources.json') == SOURCES
    assert key.digest(HERE / 'sample.json') == SAMPLE == src['sample_sha256']
    assert src['sha256'] == sample.DIGEST and src['commit'] == sample.SHA
    assert src['previous_sha256'] == {p: key.digest(HERE.parent / p) for p in sample.HISTORY}
    omitted = set(src['excludedKeys'])
    prior = sample.history()
    assert all(sample.keys(r, sample.target(r['url'])) <= omitted for r in prior)
    ids = index(data)
    assert len(ids) == len({r['url'] for r in data}) == len({r['listing_id'] for r in data}) == 644
    assert not {r['listing_id'] for r in data}.intersection(r.get('listing_id') for r in prior)
    used, families, sites = {}, defaultdict(list), Counter()
    for r in data:
        site = r['site']
        sites[site] += 1
        assert r['page_id'] == f'S{site[0]}{sites[site]:03}'
        assert sample.target(r['url']) == (site, r['board'], r['url'])
        assert not r['reserve']
        family = r['employer_id']
        for alias in (sample.norm(r['employer']), r['board']):
            assert alias and alias not in omitted and used.setdefault(alias, family) == family
        assert r['wave'] == len(families[family]) + 1 <= sample.MAX_LISTINGS
        assert r['cohort'] == ('access' if site == 'Workday' else 'repeat' if families[family] else 'primary')
        if site == 'Workday':
            assert not families[family]
        families[family].append(r['page_id'])
    assert len(families) == 378
    assert [r['cohort'] for r in data] == ['primary'] * 318 + ['repeat'] * 266 + ['access'] * 60
    for site, stats in src['availableByPlatform'].items():
        assert stats['drawn'] == sites[site]
        assert stats['cohorts'] == Counter(r['cohort'] for r in data if r['site'] == site)
    return index(key.PANEL)


def rows_ok(rows, panel):
    for r in rows:
        pid = r['page_id']
        assert panel[pid].items() <= r.items()
        assert r['attempt'] in (1, 2)
        fields = r['fields']
        assert len({f['uid'] for f in fields}) == len(fields)
        if r['status'] == 'application':
            assert r['submitVisible'] and r['submitLabel'] and len(fields) >= 3
            assert 200 <= r['http'] < 400 and r['submitAttempts'] == 0
        for f in fields:
            assert f['required'] is bool(f['requiredEvidence'])
            if f['type'] == 'file':
                assert not f['value'] and f['fileKind'] in {
                    'resume', 'coverLetter', 'combined', 'transcript', 'portfolio', 'other'}
                assert isinstance(f['manualAlternative'], bool)
        # Public person selectors retain counts without exporting lists of names.
        assert key.public_rows([json.loads(json.dumps(r))])[0] == r


def check_access(panel):
    first = index(read(OUT / 'preflight.json'))
    second = index(read(OUT / 'preflight-rechecks.json'))
    resolved = index(read(OUT / 'preflight-resolved.json'))
    assert list(first) == list(resolved) == list(panel)
    assert set(second) == {p for p, r in first.items() if r['status'] in ('unconfirmed', 'error')
                           and not r.get('fields') and r.get('http', 200) < 400}
    rows_ok(list(first.values()) + list(second.values()), panel)
    for pid, r in first.items():
        assert r['attempt'] == 1
        extra = second.get(pid)
        if extra:
            assert extra['attempt'] == 2 and extra['startedUTC'] > r['startedUTC']
        assert resolved[pid] == (extra if extra and extra['status'] == 'application' else r)
    return first, second, resolved


def check_block(n, panel, resolved=None):
    paths = key.paths(n)
    lock = read(HERE / 'cohorts' / f'{n:02}.lock.json')
    stamp = datetime.fromisoformat(lock.pop('sealedUTC'))
    assert lock == {k + '_sha256': key.digest(v) for k, v in paths.items()}
    rows, edits, answers = [read(paths[k]) for k in ('observations', 'review', 'oracle')]
    assert list(index(rows)) == key.membership(n)
    rows_ok(rows, panel)
    for r in rows:
        if resolved:
            assert resolved[r['page_id']] == r
        if r.get('startedUTC'):
            assert datetime.fromisoformat(r['startedUTC']) <= stamp
    assert answers == key.table(rows, edits)
    for r in rows:
        if r['status'] == 'application':
            assert [f['uid'] for f in answers[r['page_id']]] == [f['uid'] for f in r['fields']]
    return answers, edits


def summary(answers):
    fields = [q for page in answers.values() for q in page]
    files = [q for q in fields if q['category'] == 'file']
    return {
        'forms': len(answers), 'controls': len(fields),
        'categories': Counter(q['category'] for q in fields),
        'required': Counter(q['category'] for q in fields if q['required']),
        'files': Counter(q['fileKind'] for q in files),
        'requiredFiles': Counter(q['fileKind'] for q in files if q['required']),
        'requiredFilesWithManualOption': sum(q['manualAlternative'] for q in files if q['required']),
        'formsWithRequiredFile': sum(any(q['required'] and q['category'] == 'file' for q in page)
                                     for page in answers.values()),
        'formsWithOnlyKnownRequired': sum(
            any(q['required'] for q in page) and all(q['category'] == 'known' for q in page if q['required'])
            for page in answers.values())}


def evidence():
    paths = [HERE / p for p in ('sample.json', 'sources.json', 'preflight-rule.json', 'access.py',
                                'key.json', 'reviewed.json', 'access_summary.py')]
    paths.extend(OUT / p for p in ('preflight.json', 'preflight-rechecks.json', 'preflight-resolved.json', 'access-summary.json'))
    paths.extend(HERE / 'cohorts' / f'{n:02}.lock.json' for n in range(1, key.BLOCKS + 1))
    return {str(p.relative_to(key.ROOT)): key.digest(p) for p in paths}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', type=Path, help='Optional pinned source file to replay the complete draw')
    ap.add_argument('--rolling', action='store_true', help='Check only consecutive blocks already locked')
    args = ap.parse_args()
    panel = draw(args.source)
    first, second, resolved = ({}, {}, {}) if args.rolling else check_access(panel)
    answers, edits = {}, {}
    for n in range(1, key.BLOCKS + 1):
        if args.rolling and not (HERE / 'cohorts' / f'{n:02}.lock.json').exists():
            break
        block, reviewed = check_block(n, panel, resolved)
        answers.update(block)
        edits.update(reviewed)
    if not args.rolling:
        assert answers == read(HERE / 'key.json')
        assert edits == read(HERE / 'reviewed.json')
        assert key.digest(HERE / 'freeze.json') == FREEZE
        assert evidence() == read(HERE / 'freeze.json')
        from access_summary import build
        assert build(panel, first, second, resolved, answers) == read(OUT / 'access-summary.json')
    print(json.dumps({'mode': 'rolling' if args.rolling else 'complete',
                      'public_draw': len(panel), 'rechecks': len(second),
                      'first': Counter(r['status'] for r in first.values()),
                      'resolved': Counter(r['status'] for r in resolved.values()),
                      'answers': summary(answers)}, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    main()
