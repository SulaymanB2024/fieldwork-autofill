"""Net repetitive work per screened opening. Recompute from locked worker and panel trials."""
import argparse
from pathlib import Path

from study import (ROOT, OLD, NEW, OUT, STUDIES, analyze, by_site, digest_file, emit,
                   frozen, grade, groups, read, require)
from bench.panel_time import analyze as ui
from bench.time_saved import model

DEST = ROOT / 'results/time_saved/scale.json'
PANEL_DIR = ROOT / 'results/panel_time'
VERSIONS = (OLD, NEW)
BANDS = ('0-4', '5-8', '9-12', '13+')
COSTS = ('remainingInputMs', 'panelInputMs', 'previewMs', 'reviewMs', 'repairMs', 'failureMs',
         'scanMs', 'workerMs', 'fileMs')


def check_costs(row):
    """Reconcile published operator totals without relying on the model's net figure."""
    counts = row['counts']
    require(counts['credited'] <= counts['correct'] <= counts['known'], 'Invalid credited fields')
    require(counts['credited'] <= counts['eligible'], 'More credit than work available')
    for s in row['scenarios'].values():
        assisted = sum(s[k] for k in COSTS) + s['manualMenuMs'] - s['sharedMenuMs']
        require(s['manualInputMs'] + s['manualMenuMs'] == s['manualMs'] and
                0 <= assisted == s['assistedMs'] and s['manualMs'] - assisted == s['netMs'],
                'Operator costs do not balance')
        require(row['started'] or (s['netMs'] == 0 and counts['outputs'] == 0), 'Unstarted savings')
    return row


def bind(record, graded):
    """Only group on the prespecified inventory and the employer partition."""
    require(record['page_id'] == graded['page_id'] and record['site'] == graded['site'], 'Page mismatch')
    n = record['counts']['known']
    return check_costs(record | {k: graded[k] for k in ('cohort', 'split', 'employer_id')} |
                       dict(factBand=BANDS[(n >= 5) + (n >= 9) + (n >= 13)]))


def cold_row(graded, raw, questions, scan, version):
    """Estimate scan overhead from the matching platform. Keep unsuccessful starts."""
    # Cold observations are versioned by the verified enclosing lock.
    require(version in VERSIONS and (raw is None or raw.get('version', version) == version), 'Version mismatch')
    if raw is None:
        require(questions is None and 'totals' not in graded, 'Missing keyed observation')
        record = model.inaccessible(graded | dict(status=graded['preflight']))
    else:
        require(questions is not None and 'totals' in graded, 'Extraneous trial')
        record = model.estimate(graded, raw, questions, scan, bundled_pdf=version == NEW)
    return bind(record, graded)


def panel_row(graded, raw, questions):
    """Separate file-free scenario with simultaneous, directly observed UI timings."""
    require('pdf' not in raw and raw['status'] == 'ran' and raw['started'] and
            raw['machineMs'] == raw['scanMs'] + raw['panelActionMs'], 'Incomplete panel clock')
    # The time model calls its action duration workerMs. Work only on a copy.
    timed = raw | dict(workerMs=raw['panelActionMs'])
    answer = grade(timed, questions)
    require(answer['totals']['measured'] and answer['totals']['known'] == graded['totals']['known'],
            'Incompatible panel grade')
    row = bind(model.estimate(answer, timed, questions, raw['scanMs']), graded)
    require(row['times']['workerMs'] + row['times']['scanMs'] == raw['machineMs'], 'Lost panel time')
    return row


def pair(a, b):
    require(all(a[k] == b[k] for k in ('page_id', 'site', 'cohort', 'split', 'employer_id',
                                        'accessible', 'factBand')), 'Different openings')
    require(a['counts']['known'] == b['counts']['known'], 'Different frozen inventory')
    return {k: a[k] for k in ('page_id', 'site', 'cohort', 'split', 'employer_id', 'accessible',
                              'factBand')} | {OLD: a, NEW: b}


def summary(pairs):
    a, b = ([r[v] for r in pairs] for v in VERSIONS)
    block = {OLD: model.summarize(a), NEW: model.summarize(b), 'additional': model.compare(a, b)}
    for name in model.SCENARIOS:
        for result in block.values():
            s = result['scenarios'][name]
            require(len(pairs) == sum(s[k] for k in ('positive', 'neutral', 'negative')), 'Missing loss')
    return block


def rollup(pairs):
    available = [r for r in pairs if r['accessible']]
    return dict(draw=len(pairs), accessible=len(available), fullDraw=summary(pairs),
                applications=summary(available) if available else None,
                bySite={s: summary(rows) for s, rows in by_site(available)},
                byKnownCount={band: summary(part) for band in BANDS
                              if (part := [r for r in available if r['factBand'] == band])})


def study_pairs(studies, questions, panels):
    for v in VERSIONS:
        require(studies[v]['version'] == v and
                studies[v]['inputs']['archive'] == panels['provenance']['archives'][v],
                'Different panel and cold builds')
    for a, b in zip(*(studies[v]['rows'] for v in VERSIONS), strict=True):
        pid = a['page_id']
        require(pid == b['page_id'], 'Study order')
        rows = []
        for v, g in ((OLD, a), (NEW, b)):
            raw = read(OUT / ('v' + v) / (pid + '.json')) if pid in questions else None
            scan = ui.scan_ms(panels, g['site'], v)
            rows.append(cold_row(g, raw, questions.get(pid), scan, v))
        yield pair(*rows)


def observed_pairs(studies, questions, panels):
    indexes = {v: {r['page_id']: r for r in studies[v]['rows']} for v in VERSIONS}
    for info in panels['pairs']:
        if not info['matched']:
            continue
        pid = info['page_id']
        rows = []
        for v in VERSIONS:
            path = PANEL_DIR / ('v' + v) / (pid + '.json')
            require(digest_file(path) == info['versions'][v]['sha256'], 'Panel trial changed')
            row = panel_row(indexes[v][pid], read(path), questions[pid])
            require(row['counts']['correct'] == info['versions'][v]['correct'], 'Panel credit changed')
            rows.append(row)
        yield pair(*rows)


def run(check):
    studies = {}
    for v in VERSIONS:
        result, audit = analyze(v)
        emit(STUDIES / (v + '.json'), result, True)
        emit(STUDIES / ('audit-' + v + '.json'), audit, True)
        studies[v] = result
    _, questions = frozen(False)
    panels = ui.analyze()
    require(panels == read(PANEL_DIR / 'summary.json'), 'Panel summary is out of date')
    full = list(study_pairs(studies, questions, panels))
    direct = list(observed_pairs(studies, questions, panels))
    require(len(full) == 584 and sum(r['accessible'] for r in full) == 573 and
            len(direct) == sum(p['matched'] for p in panels['pairs']), 'Lost openings')
    paths = [STUDIES / (v + '.json') for v in VERSIONS] + [
        Path(__file__).resolve(), Path(model.__file__), PANEL_DIR / 'summary.json']
    report = dict(
        method=dict(baseline=OLD, candidate=NEW, assumptions=model.assumptions(),
                    additional='Net saving for candidate minus net saving for baseline. Negative means slower.',
                    primary='All preflight applications, including missed starts, one opening per employer.',
                    fullDraw='Also include inaccessible public listings at zero time saved.',
                    scan='Median panel preview from matched starts by platform and version, plus cold action time.',
                    directPanel='Secondary matched panel clocks, no PDF action. Corrections and checking are modeled.',
                    factBands='Counts from the independent key, fixed before inspecting the held-out trials.',
                    costBasis='Synthetic observations and assumed input rates. No human participants.'),
        inputs={str(path.relative_to(ROOT)): digest_file(path) for path in paths},
        scanMs=panels['scanMs'], cohorts={k: rollup(batch) for k, batch in groups(full)},
        pairs=full, directPanel=dict(scheduled=len(panels['pairs']), matched=len(direct),
            excluded=[r['page_id'] for r in panels['pairs'] if not r['matched']],
            report=rollup(direct) if direct else None, pairs=direct))
    emit(DEST, report, check)
    for name in ('primary', 'primary_test', 'repeat'):
        block = report['cohorts'][name]['applications']
        print(name, block[NEW]['forms'], 'applications, modeled net milliseconds per application')
        for strategy in model.SCENARIOS:
            print(strategy, {v: s['scenarios'][strategy]['netMs']['mean'] for v, s in block.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--verify', action='store_true')
    run(parser.parse_args().verify)
