"""Offline, independent evidence check for the public-form benchmark.

No imports from the extension, collector, key builder, or either scorer.
Call verify(version, graded_rows) after release freeze. For incremental testing,
development_only=True checks exactly the supplied development rows. The split
is checked against the pinned sample before opening any per-posting trial.

A mismatch in input identity or integrity raises ValueError. A row-level scoring
or evidence discrepancy produces a finding and ok=False. Warnings identify
limits of the evidence. This module never changes a grade or writes to disk.
"""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
from urllib.parse import urlsplit
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'results/scale'
SAMPLE_HASH = '9eb1ddd2d5191b8759a1eb6d8d6f3110d5df954a1c277819200b99a6f3d82a46'
PDF_HASH = '1b81344c86d998138f5623397a8f93e7cba833e020ad8ba506a013593190705c'
PDF = 'Morgan_Testwell_Resume.pdf'
HOSTS = {'jobs.ashbyhq.com', 'jobs.lever.co', 'jobs.eu.lever.co', 'boards.greenhouse.io',
         'job-boards.greenhouse.io', 'job-boards.eu.greenhouse.io'}
PROTOCOL = ('run.py witness.js observe.js bridge.js gates.py inventory.js preflight.py sample.json '
            'sources.json preflight-rule.json fixture.py grade.py ../fresh/profile.json '
            '../fresh/geo_gate.py ../fresh/expanded_gate.py ../edu/edu_gate.py ../live/guard.js '
            '../fresh/score.py').split() + [PDF]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def index(entries, key):
    out = {entry[key]: entry for entry in entries}
    require(len(out) == len(entries), f'Duplicate {key}')
    return out


def split(entry):
    seed = ('fieldwork-develop-v1/' + entry['employer_id']).encode()
    return 'test' if int.from_bytes(sha256(seed).digest(), 'big') % 5 else 'dev'


def check_release(version, folder):
    lock = read(folder / 'lock.json')
    archive = ROOT / 'versions' / f'{version}.zip'
    require(lock['version'] == version and lock['archive'] == digest(archive), 'Release hash')
    with ZipFile(archive) as z:
        files = [f for f in z.namelist() if not f.endswith('/')]
        require(len(files) == len(set(files)), 'Repeated archive entry')
        source = {f.removeprefix('extension/'): sha256(z.read(f)).hexdigest() for f in files}
        require(source == lock['source'], 'Source hashes')
        manifest = json.loads(z.read('extension/manifest.json'))
        require(manifest['version'] == version and manifest['manifest_version'] == 3, 'Manifest')
    require(lock['protocol'] == {k: digest(HERE / k) for k in PROTOCOL}, 'Protocol hashes')
    require(digest(HERE / PDF) == PDF_HASH, 'PDF changed')
    require(lock['grants'] == sorted(f'https://{host}/*' for host in HOSTS), 'Grants')
    return lock['archive']


def cohort(number, members):
    key = f'{number:02}'
    path = HERE / 'cohorts' / (key + '.lock.json')
    lock = read(path)
    paths = dict(oracle=path.with_name(key + '.json'),
                 review=path.with_name(key + '.review.json'),
                 observations=OUT / 'cohorts' / (key + '.json'),
                 sample=HERE/'sample.json', sources=HERE/'sources.json', draw_code=HERE/'sample.py',
                 profile=HERE.parent/'fresh/profile.json', inventory=HERE/'inventory.js',
                 guard=HERE.parent/'live/guard.js', preflight=HERE/'preflight.py',
                 preflight_rule=HERE/'preflight-rule.json', key_code=HERE/'key.py',
                 prior_rules=HERE.parent/'fresh/key.py')
    for name, target in paths.items():
        require(lock[name + '_sha256'] == digest(target), f'{key} hash mismatch for {name}')
    questions = read(paths['oracle'])
    preflight = index(read(paths['observations']), 'page_id')
    require(list(preflight) == members, f'{key} membership')
    require(set(questions) == {k for k, v in preflight.items() if v['status'] == 'application'},
            f'{key} preflight membership')
    return preflight, questions, digest(path), datetime.fromisoformat(lock['sealedUTC'])


def clean(x):
    return ' '.join(str(x).lower().replace('’', "'").split())


def compact(x):
    return re.sub('[^a-z0-9]', '', clean(x))


def state(field):
    return field['value'], field.get('selected', ''), field.get('flag', '')


def empty(field):
    return not any(state(field)[:2])


CITY = re.compile(r'boston,? (?:ma|massachusetts)(?:,? (?:us|usa|united states(?: of america)?))?')


def match(question, field, events):
    """Reconstruct accepted renderings from the frozen persona and DOM only."""
    if empty(field) or field['valid'] is not True:
        return False
    raw, selection, flag = state(field)
    if isinstance(raw, list):
        if len(raw) != 1:
            return False
        raw = raw[0]
    k = question['key']
    expected = str(question['expected'])
    s = clean(selection)
    answer = s or clean(raw)
    if k in {'email', 'schoolEmail', 'firstName', 'lastName', 'preferredName', 'preferredFullName', 'fullName'}:
        return str(raw).strip() == expected
    if k in {'linkedin', 'website', 'portfolio', 'github'}:
        return not selection and str(raw).rstrip('/') == expected.rstrip('/')
    if k == 'phone':
        digits = ''.join(ch for ch in str(raw) if ch.isdigit())
        return digits in {'6175550138', '16175550138'} and not re.search('[a-z]', clean(raw))
    if k == 'countryPhone':
        us = 'iti__us' in flag.split() or 'united states' in s or '🇺🇸' in s
        return us and bool(re.search(r'\+1\b', s))
    if k in {'location', 'city', 'cityCountry', 'locationCountry'}:
        with_country = k in {'cityCountry', 'locationCountry'}
        if field.get('combo'):
            witnessed = any(name in {'click', 'mousedown'} and CITY.fullmatch(clean(label))
                            for name, label in events)
            region = CITY.fullmatch(s) or CITY.fullmatch(clean(raw))
            named = re.search(r'united states|, (?:us|usa)$', answer)
            return bool(witnessed and region and (not with_country or named))
        if with_country:
            cities = ({compact(expected), 'bostonus', 'bostonusa'} if k == 'cityCountry' else
                      {'bostonmausa', 'bostonmaunitedstates', 'bostonmassachusettsunitedstates'})
            return compact(answer) in cities
        return clean(raw) == clean(expected) or bool(CITY.fullmatch(clean(raw)))
    if k in {'studyStartDate', 'workStartDate', 'expectedGraduation'}:
        y, m = expected.split('-')
        accepted = {y+m, m+y, str(int(m))+y}
        if k == 'expectedGraduation':
            accepted.update({'may'+y, y+'may'})
        return compact(answer) in accepted
    if k in {'studyStartMonth', 'startMonth', 'endMonth', 'graduationMonth'}:
        months = [{'05','5','may'}, {'09','9','sep','sept','september'}, {'6','06','jun','june'}]
        return answer in next((v for v in months if clean(expected) in v), {clean(expected)})
    if k in {'gpa', 'yearsExperience'}:
        try:
            bounds = re.fullmatch(r'([0-4](?:\.\d+)?)\s*[-–—]\s*([0-4](?:\.\d+)?)', answer)
            if k == 'gpa' and bounds:
                return Decimal(bounds[1]) <= Decimal(expected) <= Decimal(bounds[2])
            return Decimal(answer) == Decimal(expected)
        except InvalidOperation:
            return False
    if k in {'degree', 'degreeLevel'}:
        specific = {'bachelorofscience', 'bs', 'bsc'}
        if k == 'degreeLevel':
            specific.update({'bachelor', 'bachelors', 'bachelordegree', 'bachelorsdegree'})
        return compact(answer) in specific
    alternatives = {'student': {'yes', 'true'}, 'enrolled': {'yes', 'true'},
                    'currentRole': {'yes', 'true', 'current role', 'current position', 'i currently work here'},
                    'state': {'ma', 'massachusetts'}}
    if k in {'country','phoneCountry'}:
        return compact(answer) in {'us','usa','unitedstates','unitedstatesofamerica'}
    return answer in alternatives.get(k, {clean(expected)})


def clean_review(v):
    return all(v.get(k) == 0 for k in ('invalid', 'errors', 'submitEvents'))


def classify(question, series, audit):
    if None in series:
        return 'missing_control'
    if any(x['type'] != question['type'] or x['required'] != question['required'] for x in series):
        return 'changed_requirement'
    b, early, after = series
    if question['category'] == 'known':
        if not empty(b):
            return 'prepopulated'
        if empty(after) and empty(early):
            return 'blank'
        if state(early) != state(after):
            return 'unstable'
        return ('correct' if all(match(question, x, audit.get('cityEvents', [])) for x in (early, after))
                else 'incorrect_or_unverified')
    if not state(b) == state(early) == state(after):
        return 'unexpected'
    if question['category'] == 'preserve':
        if (empty(after) or not all(x['valid'] for x in (early, after)) or
                (b['value'] or b.get('selected')) != question['expected']):
            return 'invalid_prior'
    elif not empty(b):
        return 'ungraded_prior'
    return 'untouched'


def clean_after(phase, baseline, target):
    snap = index(phase['fields'], 'uid')
    if not clean_review(phase['review']) or not phase['submitVisible']:
        return False
    if set(snap) - {target} != set(baseline) - {target}:
        return False
    for uid in set(snap) - {target}:
        prev, curr = baseline[uid], snap[uid]
        if state(prev) != state(curr) or prev['required'] != curr['required']:
            return False
        if not curr['valid'] and (curr['required'] or not empty(curr)):
            return False
    return True


def pdf_results(raw, keys, baseline, measured, report):
    p, audit = raw.get('pdf', {}), raw.get('audit', {})
    target = p.get('uid')
    candidates = {k for k, q in keys.items() if q.get('fileKind') == 'resume'}
    required = {k for k in candidates if keys[k]['required']}
    mode = p.get('mode')
    action = mode in ('browser', 'extension')
    product = mode == 'extension'
    observed = [p.get(k, {}) for k in ('early', 'late')]
    held = handed = stable = False
    if action:
        if p.get('targets') != 1 or p.get('offers') != int(product) or not target:
            report('ambiguous_pdf_dispatch')
        if not audit.get('offline') or audit.get('fileResponses') != 0:
            report('unverified_pdf_isolation')
        if all(observed):
            if not all(x.get('offline') and x['review'].get('online') is False for x in observed):
                report('online_pdf_readback')
            if p.get('observedMs', 0) < p.get('actionMs', 0) + 1700:
                report('short_pdf_readback')
        else:
            report('incomplete_pdf_observation', warning=True)
    if action and measured and candidates == {target} and all(observed):
        valid_action = (not any(p.get(k) for k in ('error','errors','cancelled','blockedSubmission'))
                        and audit.get('offline') and audit.get('fileResponses') == 0)
        handed = bool(valid_action and all(
            x.get('events') == [dict(target=True, exact=True)] and not x['otherFile'] and x['offline']
            and x['review']['online'] is False for x in observed))
        held = handed and all(x['submitVisible'] and (x['targetExact'] or x['fileNamed'])
                              and not x['pending'] and not x['invalid'] for x in observed)
        if held:
            stable = all(clean_after(x, baseline, target) for x in observed)
            if any(x['targetExact'] and not x['connected'] for x in observed):
                report('detached_pdf_bytes')
            for x in observed:
                field = next((f for f in x['fields'] if f['uid'] == target), None)
                if field and (field['type'] != 'file' or field.get('fileKind') != 'resume' or
                              not field['valid'] or (x['targetExact'] and field['value'] != '<attached>')):
                    report('conflicting_pdf_control')
            if target not in baseline or baseline[target].get('fileKind') != 'resume' or not empty(baseline[target]):
                report('unconfirmed_original_target', warning=True)
    return Counter(hasResume=int(bool(candidates)), needsResume=int(bool(required)),
                   offered=int(bool(measured and candidates == {target} and p.get('offers') == 1)),
                   attemptedFile=int(action), productHanded=int(product and handed),
                   browserHanded=int(mode == 'browser' and handed), productHeld=int(held and product),
                   browserHeld=int(held and mode == 'browser'), heldRequired=int(held and bool(required)),
                   productHeldRequired=int(held and product and bool(required)), postStable=int(stable))


def check_run(raw, report):
    """Check the physical timing envelope and isolation before checking answers."""
    a, p = raw.get('audit', {}), raw.get('pdf', {})
    measured = raw['status'] == 'ran'
    if a.get('attempts') or a.get('eventTypes') or a.get('initialSubmitEvents'):
        report('blocked_submission_signal', warning=not measured)
    if a.get('fileResponses'):
        report('response_in_offline_window')
    if raw.get('started'):
        if not a.get('sealed') or a.get('initialSubmitEvents') != 0:
            report('unsealed_start')
        if 'attempts' not in a:
            report('missing_final_submission_counter', warning=not measured)
    if not measured:
        return False
    d = raw['diagnostic']
    admissible = (raw.get('started') and raw.get('submitVisible') and 200 <= raw.get('http', 0) < 400
                  and a.get('samePage') and a.get('attempts') == 0 and a.get('eventTypes') == []
                  and raw['expectedUrl'] == raw['resolved'] and not d['errors'] and not d['cancelled']
                  and not d['blockedSubmission'])
    if not admissible:
        report('invalid_measured_run')
    for moment in ('earlyReview','afterReview'):
        if raw[moment]['submitEvents'] or raw[moment]['online'] is not True:
            report('invalid_fact_window', moment)
    if not 0 <= raw['domMs'] <= raw['loadMs'] or not 0 <= d['engineMs'] <= raw['workerMs'] + 5:
        report('impossible_stage_time')
    if raw['observedMs'] < raw['workerMs'] + 1700:
        report('short_fact_readback')
    if 'actionMs' in p and p['actionMs'] < 0:
        report('negative_pdf_time')
    elapsed = datetime.fromisoformat(raw['finishedUTC']) - datetime.fromisoformat(raw['startedUTC'])
    phases = raw['loadMs'] + raw['observedMs'] + p.get('observedMs', 0)
    if elapsed.total_seconds()*1000 + 10 < phases:
        report('wall_clock_shorter_than_phases')
    host = urlsplit(raw['resolved']).netloc
    city = 'api-geocode-earth-proxy.greenhouse.io' if host.endswith('.greenhouse.io') else host
    edu = host.replace('job-boards.', 'boards.') if host.startswith('job-boards.') else None
    for category, allowed, origin, maximum in [('city','allowedCities',city,6), ('education','allowedEducation',edu,8)]:
        if not 0 <= len(a[category]) <= a[allowed] <= maximum or any(x['host'] != origin for x in a[category]):
            report('unexpected_lookup', category)
    return bool(admissible and a.get('sealed') and a.get('initialSubmitEvents') == 0)


def inspect_trial(raw, questions, scored):
    """Audit one observation, returning counters and discrepancies without modifying inputs."""
    pid = raw['page_id']
    alerts, warnings = [], []

    def report(problem, detail='', warning=False):
        message = {'page_id':pid, 'check':problem}
        if detail:
            message['detail'] = detail
        (warnings if warning else alerts).append(message)

    keys = index(questions, 'uid')
    measured = check_run(raw, report)
    a, pdf = raw.get('audit', {}), raw.get('pdf', {})
    before, early, after = [index(raw.get(k, []), 'uid') for k in ('before','early','after')]
    known = {uid for uid, q in keys.items() if q['category'] == 'known'}
    required = {uid for uid, q in keys.items() if q['required']}
    resumes = {uid for uid, q in keys.items() if q.get('fileKind') == 'resume'}
    files = {uid for uid, q in keys.items() if q['category'] == 'file'}
    preserved = {uid for uid, q in keys.items() if q['category'] == 'preserve'}
    locations = {uid for uid in known if keys[uid]['key'] in {'city','location'}}
    statuses = {}
    raw_picker = set()
    for uid, q in keys.items():
        observations = [snap.get(uid) for snap in (before, early, after)]
        value = classify(q, observations, a) if measured else 'unobserved'
        statuses[uid] = value
        if value != 'correct':
            continue
        # Guard against a plausible typed value hiding an inconsistent committed selection.
        end = after[uid]
        if end.get('combo') and not end.get('selected') and q['key'] not in {
                'location', 'city', 'cityCountry', 'locationCountry'}:
            raw_picker.add(uid)
            report('text_only_picker_credit', uid, warning=True)
        if end.get('combo') and uid in locations and end.get('selected'):
            label = end['selected']
            if label.startswith('{'):
                try:
                    label = json.loads(label).get('name','')
                except ValueError:
                    label = ''
            if not CITY.fullmatch(clean(label)):
                report('conflicting_selected_city', uid)
        if q.get('combo') and not end.get('combo'):
            report('picker_became_plain_text', uid, warning=True)
        if any(x['label'] != q['label'] for x in observations):
            report('label_changed_with_same_identity', uid, warning=True)
    good = {uid for uid, value in statuses.items() if value == 'correct'}
    stable = {uid for uid, value in statuses.items() if value == 'untouched'}
    extra = (before.keys() | early.keys() | after.keys()) - keys.keys()
    gaps = required - good - (stable & preserved)
    extra_edits = 0
    for uid in extra:
        b, e, f = before.get(uid), early.get(uid), after.get(uid)
        base = state(b) if b else None
        if any(x and not empty(x) and state(x) != base for x in (e, f)) or (
                b and not empty(b) and (not f or state(f) != base)):
            extra_edits += 1
        if (f or e or b)['required']:
            gaps.add(uid)
    safe = measured and not extra and set(statuses.values()) <= {'correct', 'untouched', 'blank'}
    review = safe and bool(required) and raw['finalSubmitVisible'] and all(
        clean_review(raw[stage]) for stage in ('earlyReview','afterReview'))
    no_file = review and not gaps
    only_resume = review and len(gaps) == 1 and gaps <= resumes
    c = Counter(q['category'] for q in questions)
    c.update(forms=1, required=len(required), requiredKnown=len(required & known),
             started=int(bool(raw.get('started'))), measured=int(measured),
             correct=len(good), requiredCorrect=len(required & good),
             locations=len(locations), locationCorrect=len(locations & good),
             allKnown=int(safe and bool(known) and good == known),
             requiredFacts=int(safe and bool(required & known) and (required & known) <= good),
             wholeBeforeFile=int(no_file), assumingResume=int(no_file or only_resume),
             hasRequiredFile=int(bool(required & files)),
             profileOnlyCeiling=int(bool(required) and required <= (known | preserved | resumes)),
             reviewBlocked=int(safe and not review), new=len(extra),
             attempts=a.get('attempts', 0), fileResponses=a.get('fileResponses', 0),
             cityRequests=a.get('allowedCities', 0), eduRequests=a.get('allowedEducation', 0),
             cityResponsesOK=sum(200 <= x['status'] < 300 for x in a.get('city', [])),
             eduResponsesOK=sum(200 <= x['status'] < 300 for x in a.get('education', [])))
    c.update('failure_' + status for status in statuses.values() if status not in ('correct','untouched'))
    c['failure_unexpected'] += extra_edits
    c.update(pdf_results(raw, keys, after, measured, report))
    with_pdf = only_resume and c['postStable'] == 1
    c.update(endToEnd=int(no_file or (with_pdf and c['productHeld'] == 1)),
             assistedEndToEnd=int(no_file or with_pdf))
    for key in ('page_id','site','employer','split','status','workerMs','observedMs','loadMs'):
        if scored.get(key) != raw.get(key):
            report('reported_metadata', key)
    if scored.get('fileMode') != pdf.get('mode') or scored.get('fileMs') != pdf.get('actionMs'):
        report('reported_file_action')
    declared = scored['totals']
    for k in sorted(set(c) | set(declared)):
        if c[k] != declared.get(k,0):
            report('reported_total', k)
    labels = index(scored['knownByField'], 'uid')
    if set(labels) != known:
        report('reported_fact_inventory')
    for uid in sorted(known.intersection(labels)):
        item = labels[uid]
        if (item['status'],item['key'],item['required']) != (statuses[uid], keys[uid]['key'], keys[uid]['required']):
            report('reported_fact', uid)
    if set(index(scored['requiredGaps'], 'uid')) != gaps:
        report('reported_mandatory_gaps')
    expected_issues = {k:v for k,v in statuses.items() if v not in ('correct','untouched')}
    reported = index(scored['issues'], 'uid')
    if set(reported) != set(expected_issues) | extra or any(reported[k]['status'] != v for k,v in expected_issues.items()):
        report('reported_issues')
    if c['productHeld'] or c['browserHeld']:
        exact = all(pdf[t]['targetExact'] and pdf[t]['connected'] for t in ('early','late'))
        c.update(bytesRetainedTwice=int(exact), filenameEvidenceNeeded=int(not exact))
        c['productBytesRetainedTwice'] = int(bool(c['productHeld']) and exact)
    c['strictBytesEndToEnd'] = int(no_file or (with_pdf and c['productBytesRetainedTwice'] == 1))
    c['rawOnlyPickerCredit'] = len(raw_picker)
    c['requiredRawOnlyPickerCredit'] = len(required & raw_picker)
    c['strictBytesAndPickerEndToEnd'] = int(c['strictBytesEndToEnd'] and not required & raw_picker)
    c['controls'] = len(questions)
    c['extraRequired'] = len(gaps & extra)
    c['missingGuardReadbacks'] = int(bool(raw.get('started')) and 'attempts' not in a)
    c['initialSubmitEvents'] = a.get('initialSubmitEvents', 0)
    c['fileRequestsBlocked'] = a.get('fileRequestsBlocked',0)
    return c, alerts, warnings


def distribution(values):
    values = sorted(values)
    return {'n':len(values), 'median':median(values) if values else None,
            'p95':values[ceil(.95*len(values))-1] if values else None}


def verify(version, rows, *, development_only=False):
    """Reconcile all eligible postings, or only the supplied development subset."""
    require(re.fullmatch(r'\d+\.\d+\.\d+', version), 'Bad version')
    rows = index(rows, 'page_id')
    require(rows, 'No rows')
    panel = read(HERE/'sample.json')
    require(digest(HERE/'sample.json') == SAMPLE_HASH, 'Different draw')
    public = {t['page_id']: t for t in panel if t['site'] != 'Workday'}
    require(rows.keys() <= public.keys(), 'Unexpected page')
    if development_only:
        require(all(split(public[k]) == 'dev' for k in rows), 'Held-out row in development check')
    folder = OUT / ('v' + version)
    release = check_release(version, folder)
    sample_ids = list(public)
    totals = defaultdict(Counter)
    times = defaultdict(lambda:defaultdict(list))
    findings, warnings, digests, complete = [], [], {}, []
    active = set()
    for start in range(0, len(public), 30):
        members = sample_ids[start:start+30]
        if development_only and rows.keys().isdisjoint(members):
            continue
        blank, answers, lock_hash, sealed = cohort(start // 30 + 1, members)
        for pid in members:
            if development_only and pid not in rows:
                continue
            candidate, observed = public[pid], blank[pid]
            require(candidate.items() <= observed.items(), f'{pid} opening')
            groups = ['counts', candidate['cohort'], candidate['site'], split(candidate)]
            if candidate['cohort'] == 'primary':
                groups.append('primary_' + split(candidate))
            for name in groups:
                totals[name]['draw'] += 1
                totals[name]['preflightSignals'] += observed.get('submitAttempts', 0)
            if pid not in answers:
                continue
            require(pid in rows, f'{pid} missing trial score')
            active.add(pid)
            require(observed['submitAttempts'] == 0 and observed['submitVisible'], f'{pid} preflight guard')
            questions = answers[pid]
            inventory = index(observed['fields'], 'uid')
            require(set(index(questions, 'uid')) == set(inventory), f'{pid} question inventory')
            for q in questions:
                attrs = {k:v for k,v in q.items() if k not in ('category','key','expected')}
                require(attrs.items() <= inventory[q['uid']].items(), f'{pid} field identity')
            path = folder / (pid + '.json')
            data = path.read_bytes()
            raw = json.loads(data)
            digests[pid] = sha256(data).hexdigest()
            require(raw['page_id'] == pid and raw['site'] == candidate['site'] and
                    raw['employer'] == candidate['employer'] and raw['split'] == split(candidate),
                    f'{pid} trial identity')
            require(raw['expectedUrl'] == observed['resolved'], f'{pid} trial URL')
            require(raw['cohort_sha256'] == lock_hash, f'{pid} cohort digest')
            key_hash = sha256(json.dumps(questions,sort_keys=True).encode()).hexdigest()
            require(raw['oracle_sha256'] == key_hash, f'{pid} answer digest')
            require(sealed <= datetime.fromisoformat(raw['startedUTC']) <= datetime.fromisoformat(raw['finishedUTC']),
                    f'{pid} chronology')
            c, issues, notes = inspect_trial(raw, questions, rows[pid])
            findings.extend(issues)
            warnings.extend(notes)
            for group in groups:
                totals[group].update(c)
                if c['measured']:
                    for k in ('workerMs','observedMs','loadMs'):
                        times[group][k].append(raw[k])
                    if c['productHanded']:
                        times[group]['documentActionMs'].append(raw['pdf']['actionMs'])
            if c['endToEnd']:
                complete.append(pid)
    require(active == set(rows), 'Ineligible scored rows')
    if not development_only:
        require({p.stem for p in folder.glob('S*.json')} == active, 'Trial file inventory')
        require(totals['primary']['draw'] == 318 and totals['repeat']['draw'] == 266, 'Draw counts')
    return {'ok':not findings, 'version':version, 'developmentOnly':development_only,
            'archiveSha256':release, 'trialDigestSha256':sha256(json.dumps(digests, sort_keys=True).encode()).hexdigest(),
            **{k:dict(sorted(v.items())) for k,v in sorted(totals.items())},
            'timing':{g:{k:distribution(v) for k,v in values.items()} for g,values in times.items()},
            'endToEndPages':complete, 'findings':findings, 'warnings':warnings}
