"""Summarize only offline blank observations and keys, with separate sampling strata."""
from collections import Counter
import json

import key
from verify_sample import check_access, check_block, draw, summary, evidence


def summarize(ids, first, second, resolved, answers):
    subset = {p: answers[p] for p in ids if p in answers}
    applicable = [resolved[p] for p in subset]
    fields = [f for fs in subset.values() for f in fs]
    files = [f for f in fields if f['type'] == 'file']
    required = [f for f in files if f['required']]

    def count_any(test):
        return sum(any(test(f) for f in fs) for fs in subset.values())

    return {
        'drawn': len(ids),
        'first': Counter(first[p]['status'] for p in ids),
        'rechecks': Counter(second[p]['status'] for p in ids if p in second),
        'resolved': Counter(resolved[p]['status'] for p in ids),
        'submitLabels': Counter(r['submitLabel'] for r in applicable),
        'key': summary(subset),
        'requiredEvidence': Counter('+'.join(f['requiredEvidence']) for f in fields if f['required']),
        'fileEvidence': Counter('+'.join(f['requiredEvidence']) for f in required),
        'optionalFiles': Counter(f['fileKind'] for f in files if not f['required']),
        'requiredManualAlternatives': Counter(f['fileKind'] for f in required if f['manualAlternative']),
        'formsWithRequiredKnown': count_any(lambda f: f['required'] and f['category'] == 'known'),
        'formsWithRequiredResume': count_any(lambda f: f['required'] and f.get('fileKind') == 'resume'),
        'formsWithRequiredFileNoManualObserved': count_any(
            lambda f: f['required'] and f['type'] == 'file' and not f['manualAlternative']),
        'formsWithRequiredEssay': count_any(lambda f: f['required'] and f['category'] == 'essay'),
        'formsWithRequiredReview': count_any(lambda f: f['required'] and f['category'] == 'review'),
        'formsWithRequiredReviewOrEssay': count_any(
            lambda f: f['required'] and f['category'] in ('review', 'essay')),
        'formsWithOnlyKnownOrResumeRequired': sum(
            any(f['required'] for f in fs) and
            all(f['category'] == 'known' or f.get('fileKind') == 'resume'
                for f in fs if f['required']) for fs in subset.values()),
    }


def build(panel, first, second, resolved, answers):
    assert list(answers) == [p for p, r in resolved.items() if r['status'] == 'application']
    sites = sorted({r['site'] for r in panel.values()})
    out = {'firstLoadBlockedSignals': {p: r['submitAttempts'] for p, r in first.items()
                                      if r.get('submitAttempts')},
           'recheckBlockedSignals': {p: r['submitAttempts'] for p, r in second.items()
                                     if r.get('submitAttempts')},
           'resolvedExclusions': {p: r['status'] for p, r in resolved.items() if p not in answers}}
    first_draw = {r['employer_id']: p for p, r in panel.items() if r['cohort'] == 'primary'}
    pairs = [(first_draw[r['employer_id']], p) for p, r in panel.items() if r['cohort'] == 'repeat']
    out['repeatPairAccess'] = {
        'drawnPairs': len(pairs),
        'bothAccessible': sum(a in answers and b in answers for a, b in pairs),
        'primaryOnly': sum(a in answers and b not in answers for a, b in pairs),
        'repeatOnly': sum(a not in answers and b in answers for a, b in pairs),
        'neither': sum(a not in answers and b not in answers for a, b in pairs),
    }
    for cohort in ('primary', 'repeat', 'pooled'):
        group = {p: r for p, r in panel.items() if cohort == 'pooled' or r['cohort'] == cohort}
        out[cohort] = {'all': summarize(list(group), first, second, resolved, answers)}
        for site in sites:
            ids = [p for p, r in group.items() if r['site'] == site]
            out[cohort][site] = summarize(ids, first, second, resolved, answers)
    return out


def main():
    panel = draw()
    first, second, resolved = check_access(panel)
    answers, edits = {}, {}
    for n in range(1, key.BLOCKS + 1):
        block, review = check_block(n, panel, resolved)
        answers.update(block)
        edits.update(review)
    assert answers == key.read(key.HERE / 'key.json') and edits == key.read(key.HERE / 'reviewed.json')
    report = build(panel, first, second, resolved, answers)
    key.save(key.OUT / 'access-summary.json', report)
    key.save(key.HERE / 'freeze.json', evidence())
    print(json.dumps(report['pooled']['all'], indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    main()
