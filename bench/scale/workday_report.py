"""Preserve literal scoring and a supplemental id-and-label audit of first screens."""
import argparse
from pathlib import Path

from study import OLD, NEW, ROOT, STUDIES, digest_file, dist, emit, read, require
import workday_check as access
import workday_fields as alias
import workday_followup as followup


def summarize(rows, kind):
    data = [r[kind] for r in rows]
    require(all(not x['wholeFormComplete'] for x in data), 'Unexpected Workday completion')
    return dict(expected=sum(x['expected'] for x in data),
                correct=sum(x['correct'] for x in data),
                allKnown=sum(x['correct'] == x['expected'] and not x['unplannedChanges'] for x in data),
                unplannedChanges=sum(len(x['unplannedChanges']) for x in data))


def evidence(folder, filenames):
    probes = alias.summary(folder)
    require(len(filenames) == len(probes) and set(filenames) == {x['page_id'] for x in probes},
            'Unexpected guest page')
    times = []
    for p in probes:
        current = read(filenames[p['page_id']])
        require(current['first_step_only'] and not current['issued_next'] and
                not current['contacted_employer_with_data'], 'Guest scope changed')
        if current['applicant_data_entered']:
            require(current['sameDocument'] and current['offline'] and not current['newResponses']
                    and not current['advanceAttempts'] and not current['submitAttempts'], 'Guard signal')
        if current['status'] == 'ran':
            times.append(current['workerMs'])
        for kind in ('literal', 'mapped'):
            s = p[kind]
            require(s['correct'] == sum(v == 'correct' for v in s['byField'].values()), 'Incorrect field count')
            s['unplannedChanges'].sort()
        changed = {f['id'] for f in p['aliases']}
        if not changed:
            require(p['literal'] == p['mapped'], 'Mapping changed a field without a matching alias')
        p.update(workerMs=current.get('workerMs'), raw=digest_file(filenames[p['page_id']]))
    return dict(attempts=len(probes), observed=len(times), literal=summarize(probes, 'literal'),
                mapped=summarize(probes, 'mapped'), workerMs=dist(times), rows=probes)


def run(check):
    require(__debug__, 'Run with Python assertions enabled')
    original = access.score()
    require(original == read(access.OUT / 'summary.json'), 'Workday access result changed')
    paths = {r['page_id']: access.OUT / ('fill-' + r['page_id'] + '.json') for r in original['firstSteps']}
    first = evidence(access.OUT, paths)
    require(first['literal']['correct'] == original['correct'], 'Primary scoring changed')
    longer = {}
    for v in (OLD, NEW):
        observed = followup.verify(v)
        folder = access.OUT / ('followup-' + v)
        paths = {r['page_id']: folder / (r['page_id'] + '.json') for r in observed}
        longer[v] = evidence(folder, paths) | dict(lock=digest_file(folder / 'lock.json'),
                                               archive=digest_file(followup.archive(v)))
    require([x['page_id'] for x in longer[OLD]['rows']] ==
            [x['page_id'] for x in longer[NEW]['rows']], 'Guest sample changed')
    report = dict(
        draw=original['draw'], access=original['access'], accessRetries=original['accessRetries'],
        original={OLD: first}, longerWaitSeconds=85, longerWait=longer,
        scope='Public access and first guest screen only. No sign-in, navigation past step one or submission.',
        labels='Literal scorer is primary. Supplemental alias requires matching id, wrapper and label at every read.',
        caveat='The supplement followed a missed label in the initial sample. These timings are descriptive.',
        advanced=0, submitted=0, finalReviewRate=None,
        inputs={str(f.relative_to(ROOT)): digest_file(f) for f in
                [Path(__file__).resolve(), Path(alias.__file__), access.OUT / 'summary.json']})
    emit(STUDIES / 'workday.json', report, check)
    for v, d in longer.items():
        print(v, d['attempts'], 'guest screens', d['literal']['correct'], 'literal matches',
              d['mapped']['correct'], 'after alias audit', d['mapped']['expected'], 'expected')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--verify', action='store_true')
    run(ap.parse_args().verify)
