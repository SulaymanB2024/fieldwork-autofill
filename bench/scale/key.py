"""Freeze answers to blank inventories. Never opens an extension, prediction or result."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'results/scale'
PROFILE = HERE.parent / 'fresh/profile.json'
BASE = HERE.parent / 'fresh/key.py'
BLOCK = 30


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, values):
    data = (json.dumps(values, ensure_ascii=False, indent=1) + '\n').encode()
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        if p.read_bytes() != data:
            raise ValueError(f'Conflicting prior artifact {p}')
    else:
        tmp = p.with_suffix('.tmp')
        tmp.write_bytes(data)
        tmp.replace(p)


PANEL = [x for x in read(HERE / 'sample.json') if x['site'] != 'Workday']
BLOCKS = (len(PANEL) + BLOCK - 1) // BLOCK
# Reuse the prior synthetic profile and direct mapping rules only. Per-page
# adjudications are made from this study's blank controls, never prior overrides.
spec = importlib.util.spec_from_file_location('fresh_blank_key', BASE)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
PROFILE_DATA = read(PROFILE)
VALUES = {
    **prior.VALUES, 'academicYes': 'Yes', 'academicNo': 'No',
    'fullAddress': '{address}, {location} {postalCode}'.format(**PROFILE_DATA),
    'locationCountry': '{location}, {country}'.format(**PROFILE_DATA),
    'cityCountry': '{city}, {country}'.format(**PROFILE_DATA),
    'startMonth': PROFILE_DATA['experience'][0]['startDate'][5:7],
    'startYear': PROFILE_DATA['experience'][0]['startDate'][:4],
    'workStartDate': PROFILE_DATA['experience'][0]['startDate'],
    'currentRole': 'Yes',
    'description': PROFILE_DATA['experience'][0]['description'],
}
GH = {'first_name': 'firstName', 'last_name': 'lastName', 'preferred_name': 'preferredName',
      'email': 'email', 'phone': 'phone', 'candidate-location': 'city'}
STRUCTURED = {'_systemfield_name': 'fullName', '_systemfield_email': 'email',
              '_systemfield_phone': 'phone', '_systemfield_education_history-degree': 'degree',
              '_systemfield_education_history-major': 'major',
              '_systemfield_education_history-isCurrent': 'student'}
ADDITIONS = {
    'what is your preferred name': 'preferredName', 'what is your current location': 'location',
    'where are you currently based': 'location', 'current city and state': 'location',
    'what is your full legal name': 'fullName', 'what school do you attend': 'school',
    'what university do you attend': 'school', 'what is your cumulative gpa': 'gpa',
    'what year do you graduate': 'graduationYear', 'when do you graduate': 'expectedGraduation',
    'when do you expect to graduate': 'expectedGraduation', 'which school are you currently attending': 'school',
    'what degree are you pursuing': 'degreeLevel', 'what is your degree level': 'degreeLevel',
    'what is your field of study': 'major', 'current major': 'major', 'university school': 'school',
    'personal web site': 'website', 'your github profile': 'github', 'linkedin url optional': 'linkedin',
}


def guess(row, field):
    if field['value'] or field.get('selected'):
        return 'preserve'
    if field['type'] == 'file':
        return 'file'
    code = field['id']
    if row['site'] == 'Greenhouse' and code in GH:
        return GH[code]
    if row['site'] == 'Ashby' and code in STRUCTURED:
        return STRUCTURED[code]
    label = prior.norm(field['label'])
    if label in ADDITIONS:
        return ADDITIONS[label]
    if field['type'] == 'select-one' and label.startswith('what is your location select afghanistan'):
        return 'country'
    return prior.guess(row, field)


def key(row, reviewed):
    fields = []
    for f in row['fields']:
        k = reviewed.get(row['page_id'], {}).get(f['uid'], guess(row, f))
        if k == 'preserve':
            expected = f['value'] or f['selected']
        elif k in ('essay', 'file', 'review'):
            expected = None
        else:
            expected = VALUES[k]
        facts = {a: f[a] for a in ('uid', 'id', 'label', 'type', 'required', 'combo',
                                   'requiredEvidence', 'fileKind', 'manualAlternative') if a in f}
        fields.append(dict(**facts, key=k, category='known' if k in VALUES else k, expected=expected))
    return fields


def membership(n):
    if not 1 <= n <= BLOCKS:
        raise ValueError('Unknown block')
    return [t['page_id'] for t in PANEL[(n - 1) * BLOCK:n * BLOCK]]


def paths(n):
    stem = f'{n:02}'
    return {
        'sample': HERE / 'sample.json', 'sources': HERE / 'sources.json',
        'draw_code': HERE / 'sample.py', 'inventory': HERE / 'inventory.js',
        'preflight': HERE / 'preflight.py', 'preflight_rule': HERE / 'preflight-rule.json',
        'guard': HERE.parent / 'live/guard.js',
        'profile': PROFILE, 'key_code': HERE / 'key.py', 'prior_rules': BASE,
        'review': HERE / 'cohorts' / f'{stem}.review.json',
        'observations': OUT / 'cohorts' / f'{stem}.json',
        'oracle': HERE / 'cohorts' / f'{stem}.json'}


def table(rows, reviewed):
    assert set(reviewed) <= {r['page_id'] for r in rows if r['status'] == 'application'}
    out = {}
    for r in rows:
        if r['status'] != 'application':
            continue
        pid = r['page_id']
        uids = {f['uid'] for f in r['fields']}
        assert len(uids) == len(r['fields']) and set(reviewed.get(pid, {})) <= uids
        out[pid] = key(r, reviewed)
    return out


def public_rows(rows):
    # The number of options remains observable even on selectors listing people.
    for r in rows:
        for field in r['fields']:
            if re.search(r'mentor|referr|who(?:m)? (?:would|did|do|are) you|employee name|contact name',
                         field['label'], re.I):
                field['choices'] = []
    return rows


def freeze(n, rows, reviewed):
    public_rows(rows)
    assert [r['page_id'] for r in rows] == membership(n)
    answers = table(rows, reviewed)
    paths_by_name = paths(n)
    save(paths_by_name['observations'], rows)
    save(paths_by_name['review'], reviewed)
    save(paths_by_name['oracle'], answers)
    lock_path = HERE / 'cohorts' / f'{n:02}.lock.json'
    when = read(lock_path)['sealedUTC'] if lock_path.exists() else datetime.now(timezone.utc).isoformat()
    lock = {k + '_sha256': digest(v) for k, v in paths_by_name.items()}
    save(lock_path, {**lock, 'sealedUTC': when})
    print('Sealed', n, len(answers), Counter(f['category'] for page in answers.values() for f in page))
    return answers


def partial():
    import preflight
    temp = preflight.TEMP
    return preflight.resolved(preflight.observed(temp / 'initial.jsonl'),
                              preflight.observed(temp / 'retry.jsonl'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('block', type=int, nargs='?')
    parser.add_argument('--live-inventory', action='store_true')
    parser.add_argument('--review', type=Path)
    args = parser.parse_args()
    if args.live_inventory or args.review:
        assert args.block and args.live_inventory and args.review
    obs = partial() if args.live_inventory else read(OUT / 'preflight-resolved.json')
    by_id = {r['page_id']: r for r in obs}
    assert len(by_id) == len(obs)
    answers, edits = {}, {}
    for n in ([args.block] if args.block else range(1, BLOCKS + 1)):
        rows = [by_id[pid] for pid in membership(n)]
        review = read(args.review or paths(n)['review'])
        edits.update(review)
        answers.update(freeze(n, rows, review))
    if not args.block:
        save(HERE / 'key.json', answers)
        save(HERE / 'reviewed.json', edits)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    main()
