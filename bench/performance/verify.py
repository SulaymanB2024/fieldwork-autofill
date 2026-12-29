"""Replay the paired reports without a browser. Preserve failed rows and raw observations."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import tempfile

import paired
from paired import BASELINE, CANDIDATE, ROOT, ev
import actions
import directory
import scenarios

PAIRS = [BASELINE, CANDIDATE]
MODULES = {'dynamic': scenarios, 'directory': directory, 'actions': actions}


def check_oracles():
    """Confirm that fabricated claims, stale IDs and incomplete bytes cannot win."""
    ev.checks()
    case = next(c for c in scenarios.cases() if c['case'] == 'generic-ready')
    slot = 'http://localhost/example'
    sample = dict(
        url=slot, kept=['', 'keep@example.invalid', False],
        values={'region': dict(value='Massachusetts', label='', selected='state-a',
                               open=False, invalid=False, visible=True, connected=True)},
        audit=dict(actions=[], edits=[], commits=[['region', 'state-a', 70]]),
    )
    claim = {'fields': [{'label': 'State', 'status': 'filled'}]}

    def evaluate(early, late):
        return scenarios.score(case, slot, sample, early, late, claim)

    assert not evaluate(sample, sample)
    fake = deepcopy(sample)
    fake['audit']['commits'].clear()
    assert evaluate(fake, fake)
    fake = deepcopy(sample)
    fake['values']['region']['selected'] = 'obsolete'
    fake['audit']['commits'][0][1] = 'obsolete'
    assert evaluate(fake, fake) and evaluate(sample, fake)
    fake = deepcopy(sample)
    fake['audit']['edits'].append(['referrer', 'input'])
    assert evaluate(fake, fake)

    upload = next(c for c in actions.cases() if c['case'] == 'upload-small')
    check = dict(url=slot, protected=['', '', False, ''], actions=[],
                 fields=['', '', '', None, None, None],
                 events=[['resume', 'input', False], ['resume', 'change', False]],
                 pdf=dict(name='sample.pdf', type='application/pdf', size=upload['size'], exact=True))
    assert not actions.score(upload, slot, check, check, {'fields': []}, False)
    check['pdf']['exact'] = False
    assert actions.score(upload, slot, check, check, {'fields': []}, False)
    focus = next(c for c in actions.cases() if c['case'] == 'target-focus')
    live = dict(check, focus='given', events=[], pdf=None)
    receipt = dict(fields=[dict(status='focused', label=None, reason=None)])
    assert not actions.score(focus, slot, live, live, receipt, False)
    wrong = dict(live, focus='ref')
    assert 'wrong focus target' in actions.score(focus, slot, wrong, wrong, receipt, False)
    assert actions.score(focus, slot, live, wrong, receipt, False)


def controlled(case, row, slot):
    before, first, last, *undo = row['snapshots']
    assert before['url'] == slot
    assert [r['value'] for r in before['readings']] == [spec['before'] for spec in case['items']]
    fields = json.loads(json.dumps(ev.score(case, before, first, last)))
    assert fields == row['fields'] and len(fields) == len(case['items'])
    assert row['actions'] == row['snapshots'][-1]['actions']
    if case['undo']:
        assert len(undo) == 1 and undo[0]['url'] == slot
        assert row['undo_after'] == [r and r['value'] for r in undo[0]['readings']]
        passed = (all(f['outcome'] == 'correct' for f in fields if f['bucket'] == 'core')
                  and row['undo_after'] == ['User-corrected', '', '', 'Preserved applicant text'])
        assert row['undo'] is passed
    else:
        assert not undo and row['undo'] is None
    return (row['undo'] is not False and
            all(f['outcome'] in ('correct', 'preserved') for f in fields))


def replay(suite, case, row, slot):
    assert row['case'] == case['case'] and row['family'] == case['family']
    if row.get('failure'):
        assert not row['complete']
        return
    assert isinstance(row['elapsed_ms'], int) and row['elapsed_ms'] >= 0
    if suite == 'controlled':
        valid = controlled(case, row, slot)
    else:
        first, last = row['early'], row['late']
        if suite == 'actions':
            errors = actions.score(case, slot, first, last, row, bool(row.get('refusal')))
            if case['kind'] == 'dependent' and row['after_explicit_rescan'][4] != 'ma':
                errors.append('state missing after explicit rescan')
            assert row['actions'] == last['actions']
        else:
            assert case['outcome'] == row['outcome']
            errors = scenarios.score(case, slot, row['before'], first, last, row)
            assert row['actions'] == last['audit']['actions']
        assert row['errors'] == errors, (row['case'], errors)
        valid = not errors
    assert row['complete'] == (
        valid and not row['actions'] and not row['egress'] and not row.get('worker_errors')
    ), row['case']


def menu_diagnostics(pairs):
    stages = {}
    for k in PAIRS:
        focus_to_option, option_to_commit, focus_to_commit, last_to_observed = [], [], [], []
        for pair in pairs:
            if not all(r['complete'] and r['outcome'] == 'selected' for r in pair.values()):
                continue
            row = pair[k]
            audit = row['early']['audit']
            menus = audit['menus']
            for name, key, end in audit['commits']:
                start = next(t for field, event, _, t in menus if field == name and event == 'focus')
                option = next(t for field, event, keys, t in menus if field == name and event == 'options' and key in keys)
                assert start <= option <= end
                focus_to_option.append(option - start)
                option_to_commit.append(end - option)
                focus_to_commit.append(end - start)
            last_to_observed.append(row['early']['stamp'] - audit['commits'][-1][-1])
        stages[k] = {
            'focusToCorrectOptionMs': paired.distribution(focus_to_option),
            'correctOptionToCommitMs': paired.distribution(option_to_commit),
            'focusToCommitMs': paired.distribution(focus_to_commit),
            'lastCommitToFirstReadMs': paired.distribution(last_to_observed),
        }
    return stages


def check(path, candidate=None):
    data = json.loads(path.read_text())
    assert data['runner'] == ev.digest(Path(paired.__file__))
    assert data['versions'][BASELINE] == json.loads(
        (ROOT / 'results' / 'speed' / 'release.json').read_text()
    )['versions'][BASELINE]
    assert data['archive_sha256'][BASELINE] == ev.digest(ROOT / 'versions' / (BASELINE + '.zip'))
    assert data['manifestVersions'][BASELINE] == BASELINE
    if candidate:
        with tempfile.TemporaryDirectory() as work:
            ext = paired.stage(candidate, work)
            assert paired.hashes(ext) == data['versions'][CANDIDATE]
            assert json.loads((ext / 'manifest.json').read_text())['version'] == data['manifestVersions'][CANDIDATE]
        if candidate.is_file() and CANDIDATE in data['archive_sha256']:
            assert ev.digest(candidate) == data['archive_sha256'][CANDIDATE]
    suite = data['suite']
    if suite == 'controlled':
        lock = json.loads(ev.POLICY.read_text())
        assert ev.fingerprint() == lock['locked'] and lock == data['fixtures']
        cases = ev.suite('dev') + ev.suite('holdout')
    else:
        assert data['fixtures'] == MODULES[suite].fingerprint()
        cases = MODULES[suite].cases()
    assert not data['filter'] and data['repeat'] > 0
    assert len(data['pairs']) == len(cases) * data['repeat']
    for n, pair in enumerate(data['pairs']):
        rep, i = divmod(n, len(cases))
        assert list(pair) == PAIRS[::(-1 if (i + rep) % 2 else 1)]
        for row in pair.values():
            replay(suite, cases[i], row, ev.URL + str(i))
    recomputed = paired.report(data['pairs'], PAIRS, suite)
    assert all(data[key] == value for key, value in recomputed.items())
    if suite in ('dynamic', 'directory'):
        recomputed['menuTiming'] = menu_diagnostics(data['pairs'])
        selected = [p for p in data['pairs'] if p[BASELINE]['outcome'] == 'selected']
        recomputed['expectedSelections'] = {
            'trials': len(selected),
            'passes': {k: sum(p[k]['complete'] for p in selected) for k in PAIRS},
            'timing': paired.comparison(selected),
        }
    return data, recomputed


def main():
    check_oracles()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--candidate', type=Path, help='Also require this exact extension source or release ZIP')
    parser.add_argument('--out', type=Path, help='New output file for condensed statistics')
    args = parser.parse_args()
    results = {}
    versions = None
    for path in args.files:
        data, stats = check(path, args.candidate)
        assert versions is None or versions == data['versions']
        versions = data['versions']
        assert data['suite'] not in results
        results[data['suite']] = dict(source=ev.digest(path), **stats)
        print(path.name, stats['matched'], 'lost', stats['lost'], 'recovered', stats['recovered'])
    if args.out:
        with args.out.open('x') as stream:
            json.dump(results, stream, indent=1)


if __name__ == '__main__':
    main()
