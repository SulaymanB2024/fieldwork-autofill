"""Conservative, additive sensitivity for already graded applications (cold or panel).

assess() consumes one resolved blank, its sealed question list, one raw trial,
and grade(raw, questions). approvals maps required default UIDs for this page
to independently approved displayed answers. Never derive it from a trial.
The optional CLI aggregates one such argument object per input line.
"""
from collections import Counter, defaultdict
import json
import re
import sys

GROUP = {'radio', 'checkbox', 'toggle'}
STATIC = GROUP | {'select-one', 'select-multiple'}
COUNTS = ('forms', 'known', 'requiredKnown', 'baseCorrect', 'baseEndToEnd', 'requiredDefaults',
          'comparableKnown', 'correct', 'requiredCorrect', 'matchedForm', 'auditedDefaults',
          'stableEndToEnd', 'auditedEndToEnd')


def _index(rows):
    """Reject ambiguous ordinals even when the observer assigned unique UIDs."""
    seen, ambiguous, prompts, required = {}, set(), defaultdict(set), set()
    for x in rows:
        uid = x['uid']
        if not isinstance(uid, str) or not uid:
            raise ValueError('Missing observer identity')
        if uid in seen:
            ambiguous.add(uid)
        seen[uid] = x
        if x.get('required') is True:
            required.add(uid)
        label = re.sub('[✱*]', '', x.get('label') or '').strip()
        if label:
            prompts[x.get('type'), label[:190]].add(uid)
    for group in prompts.values():
        if len(group) > 1:
            ambiguous.update(group)
    for uid in seen:
        # Also catch collisions where JS sliced a label at 190 UTF-16 units.
        stem, _, suffix = uid.rpartition('#')
        if stem in seen and suffix.isdecimal() and int(suffix) >= 2:
            ambiguous.update((uid, stem))
    return seen, ambiguous, required


def _state(x):
    return x['value'], x.get('selected', ''), x.get('flag', '')


def _filled(x):
    return bool(x['value'] or x.get('selected'))


def _metadata(q, rows):
    if any(x is None for x in rows):
        return 'missingControl'
    for x in rows:
        if (not isinstance(x.get('value'), (list, str)) or type(x.get('valid')) is not bool
                or type(x.get('required')) is not bool or type(x.get('combo')) is not bool
                or type(x.get('locked', False)) is not bool or not isinstance(x.get('selected'), str)):
            return 'malformedControl'
        if any(x.get(k) != q.get(k) for k in ('type', 'required', 'combo', 'fileKind', 'manualAlternative')):
            return 'changedMetadata'
        if (not x.get('label') or x['label'] != q.get('label')
                or x.get('subLabel') != rows[0].get('subLabel')):
            return 'changedOrMissingLabel'
        if x.get('locked', False) != rows[0].get('locked', False):
            return 'changedLock'
        if x['type'] in STATIC:
            if 'options' in x and x['options'] != rows[0].get('options'):
                return 'changedMenu'
            if 'choices' in x and Counter(x['choices']) != Counter(rows[0].get('choices', [])):
                return 'changedMenu'
    return None


def _option(blank, final):
    """Only a selected answer can be checked. LIVE strips menu options."""
    if not _filled(final):
        return None
    kind = blank['type']
    if kind not in STATIC and not blank['combo']:
        return None
    selected = final.get('selected', '').strip()
    if not selected:
        return 'unwitnessedSelection'
    if kind in STATIC:
        options = blank.get('choices') or []
        if (kind == 'select-multiple' or not options or len(options) != blank.get('options')
                or any(len(s.encode('utf-16-le', 'surrogatepass')) >= 220 for s in options)
                or (kind in GROUP and len(final['value']) != 1)):
            return 'incompleteMenu'
        if options.count(selected) != 1:
            return 'unmatchedSelection'
    return None


def _initial(blank, before):
    # Blank INV stores checked group values. LIVE also records the checked label.
    if blank['type'] in GROUP and blank['value'] and not blank.get('selected'):
        blank = dict(blank, selected=before['selected'])
    return _state(blank) == _state(before)


def assess(blank, questions, raw, graded, *, approvals=None):
    """Return counts only. The original grade, denominator and inputs stay unchanged."""
    if not blank['page_id'] == raw['page_id'] == graded['page_id'] or blank['status'] != 'application':
        raise ValueError('Expected one preflight application')
    key = {q['uid']: q for q in questions}
    known = {u for u, q in key.items() if q['category'] == 'known'}
    facts = {f['uid']: f for f in graded['knownByField']}
    correct = {u for u, f in facts.items() if f['status'] == 'correct'}
    c = graded['totals']
    if (len(key) != len(questions) or len(facts) != len(graded['knownByField']) or set(facts) != known
            or len(known) != c.get('known', 0) or len(correct) != c.get('correct', 0)
            or any(facts[u]['key'] != key[u]['key'] for u in known)):
        raise ValueError('Inconsistent frozen inventory or grade')
    required = {u for u, q in key.items() if q['required']}
    defaults = {u for u in required if key[u]['category'] == 'preserve'}
    totals = dict.fromkeys(COUNTS, 0)
    totals.update(forms=1, known=len(known), requiredKnown=len(known & required), baseCorrect=len(correct),
                  baseEndToEnd=c['endToEnd'], requiredDefaults=len(defaults))
    flags = Counter()
    if not c['measured'] or not raw.get('started') or raw['status'] != 'ran':
        return dict(totals=totals, exclusions={'unmeasured': 1})
    reads = [blank['fields'], raw.get('before'), raw.get('early'), raw.get('after')]
    # A required résumé must retain its identity through both offline checks.
    resume = {u for u in required if key[u].get('fileKind') == 'resume'}
    post = []
    pdf = raw.get('pdf', {})
    if resume and (c['endToEnd'] or pdf.get('mode') == 'extension'):
        post = [pdf.get(k, {}).get('fields') for k in ('early', 'late')]
        if (pdf.get('mode') != 'extension' or {pdf.get('uid')} != resume
                or not c.get('productHeldRequired') or not c.get('postStable')):
            flags['unconfirmedAttachment'] += 1
    if any(not isinstance(r, list) for r in reads):
        return dict(totals=totals, exclusions={'missingRead': 1})
    if any(not isinstance(r, list) for r in post):
        flags['missingAttachmentRead'] += 1
        post = [r for r in post if isinstance(r, list)]
    snapshots = [_index(r) for r in reads + post]
    if set(snapshots[0][0]) != set(key):
        raise ValueError('Blank and frozen key disagree')
    extras = set().union(*(set(s) for s, _, _ in snapshots)) - set(key)
    newly_required = set().union(*(req for _, _, req in snapshots)) - required
    if extras:
        flags['extraControl'] += len(extras)
    if newly_required:
        flags['newlyRequired'] += len(newly_required)
    if c['endToEnd'] and (not required or required - correct - defaults - resume):
        flags['unresolvedRequired'] += 1
    for uid, q in key.items():
        b, initial, early, final, *attached = [s.get(uid) for s, _, _ in snapshots]
        issue = ('ambiguousControl' if any(uid in dup for _, dup, _ in snapshots[:4])
                 else _metadata(q, [b, initial, early, final]))
        if not issue and not _initial(b, initial):
            issue = 'changedInitial'
        if not issue and uid in known and (_filled(b) or b.get('locked')):
            issue = 'prefilledOrLocked'
        if issue:
            flags[issue] += 1
            continue
        totals['comparableKnown'] += int(uid in known)
        if _state(early) != _state(final):
            flags['unstableAnswer'] += 1
            continue
        if uid in correct and (not _filled(final) or not early['valid'] or not final['valid']):
            flags['unverifiedAnswer'] += 1
            continue
        issue = _option(b, final)
        if issue:
            flags[issue] += 1
            continue
        if uid in defaults:
            display = final['selected'] or final['value']
            if not _filled(final) or _state(initial) != _state(final) or not early['valid'] or not final['valid']:
                flags['changedDefault'] += 1
            elif (approvals or {}).get(uid) == display:
                totals['auditedDefaults'] += 1
        if uid in correct:
            totals['correct'] += 1
            totals['requiredCorrect'] += int(uid in required)
        if attached and (any(uid in dup for _, dup, _ in snapshots[4:])
                         or _metadata(q, [b, *attached])
                         or (uid in required and not all(x['valid'] for x in attached))
                         or (uid not in resume and any(_state(x) != _state(final) for x in attached))):
            flags['attachmentDrift'] += 1
    totals['matchedForm'] = int(not flags)
    totals['stableEndToEnd'] = int(bool(c['endToEnd']) and not flags)
    if totals['auditedDefaults'] < len(defaults):
        flags['unapprovedDefault'] += len(defaults) - totals['auditedDefaults']
    totals['auditedEndToEnd'] = int(totals['stableEndToEnd'] and not flags)
    return dict(totals=totals, exclusions=dict(flags))


def summarize(records):
    """Aggregate once per application within one market, build and phase."""
    totals, exclusions = Counter(dict.fromkeys(COUNTS, 0)), Counter()
    for row in records:
        totals.update(row['totals'])
        exclusions.update(row['exclusions'])
    return dict(totals=dict(totals), exclusions=dict(exclusions))


if __name__ == '__main__':
    print(json.dumps(summarize(assess(**json.loads(line)) for line in sys.stdin if line.strip()), sort_keys=True))
