"""Offline student strategy sensitivities. Preserve every original grade and cost."""
import argparse
from math import isclose
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parents[1]))
from bench.time_saved import model


SCOPES = ('allEligible', 'requiredOnly')
CASES = {
    'base': 'Original signed net. Required-only demand still pays for every observed output.',
    'contactChecks': 'Check each browser contact output, including residual manual contacts.',
    'groupChecks': 'Charge one check per browser suggestion on either path.',
    'shortcutChecks': 'Check browser contacts and individually copied or expanded text on either path.',
    'ordinaryBrowser': 'Allow ordinary entry to choose one contact suggestion without extra checks.',
    'ordinaryBrowserChecks': 'Allow the same choice with one check per suggested contact.',
    'cheaperEntry': 'Reduce manual non-file input costs on both paths by 25%.',
    'keyboardOpen': 'Replace one opening click with three keys. Retain preview and confirmation.',
    'twoExtraClicks': 'Two extra filter clicks per start. No change to fills.',
    'stopAtPreview': 'On contact-only eligible work, pay to open and inspect, then enter manually.',
}


def _plain(q):
    return not (q.get('combo') or q['type'] in model.TOGGLES or q['type'] == 'file'
                or q['type'].startswith('select'))


def _contact(q):
    return _plain(q) and q['key'] in model.CONTACT


def _shortcut(q, name):
    """Match the saved-source branch in _inputs. Prefer typing on ties."""
    if not _plain(q):
        return False
    value = str(q['expected'])
    n = sum(c.isdigit() for c in value) if q['key'] == 'phone' else len(value)
    if name == 'ordinary':
        r = model.SCENARIOS[name]
        return n * r.keyMs > model._cost(8, 1, r)
    return _contact(q) or n > (5 if name == 'fast' else 3)


def _path(fields, name):
    """Cost a complete manual path. The other path may still need the whole suggestion."""
    r = model.SCENARIOS[name]
    def entry(items):
        return model._cost(*model._inputs(items, False, name), r)
    basic = entry(fields)
    contacts = sum(map(_contact, fields))
    browser = contacts if name != 'ordinary' else 0
    costs = dict(base=basic, contactChecks=basic + browser * r.reviewMs,
                 groupChecks=basic + int(browser > 0) * r.reviewMs,
                 shortcutChecks=basic + sum(_shortcut(q, name) for q in fields) * r.reviewMs,
                 cheaperEntry=basic * 0.75)
    if name == 'ordinary':
        suggested = entry([q for q in fields if not _contact(q)]) + r.clickMs + 2 * r.keyMs
        costs['ordinaryBrowser'] = min(basic, suggested)
        costs['ordinaryBrowserChecks'] = min(basic, suggested + contacts * r.reviewMs)
    return costs


def score(graded, raw, questions, cost, bundled_pdf=False):
    """Verify the priced row before extracting its original eligible and retained sets."""
    replay = model.estimate(graded, raw, questions, cost['times']['scanMs'],
                            panel_clicks=cost['panelClicks'], panel_keys=cost['panelKeys'],
                            bundled_pdf=bundled_pdf)
    if any(cost[k] != v for k, v in replay.items()):
        raise ValueError('Cost model replay failed')
    fields, retained, counts = model._inspect(graded, raw, questions, bundled_pdf)
    has_resume = any(q.get('fileKind') == 'resume' and q['required'] for q in questions)
    result = {}
    for scope in SCOPES:
        wanted = [q for q in fields if scope == 'allEligible' or q['required']]
        remaining = [q for q in wanted if q['uid'] not in retained]
        # No outcome-dependent eligibility. Missing controls cannot establish a short form.
        stop = bool(cost['started'] and wanted and not has_resume and not counts['missingInputs']
                    and all(map(_contact, wanted)))
        block = result[scope] = dict(contactOnly=stop, foregone=len(retained) if stop else 0,
                                    strategy={})
        for name, r in model.SCENARIOS.items():
            s = cost['scenarios'][name]
            net = s['netMs'] if scope == 'allEligible' else s['sensitivity']['requiredOnly']
            full, rest = _path(wanted, name), _path(remaining, name)
            gross = full['base'] - rest['base']
            cases = {key: net + (full[key] - rest[key] - gross) for key in full}
            cases.update(
                keyboardOpen=net + (r.clickMs - 3 * r.keyMs) * int(cost['panelClicks'] > 0),
                twoExtraClicks=net - 2 * r.clickMs * cost['started'],
                stopAtPreview=-(s['scanMs'] + s['previewMs'] + cost['panelKeys'] * r.keyMs
                                + min(1, cost['panelClicks']) * r.clickMs) if stop else net)
            if not (0 <= cases['groupChecks'] - net <= cases['contactChecks'] - net
                    <= cases['shortcutChecks'] - net <= s['reviewMs']) or gross < 0:
                raise ValueError('Inconsistent manual bundle or check count')
            block['strategy'][name] = dict(grossMs=gross, netMs=cases)
    return result


def _ratio(n, d):
    return round(n / d, 6) if d else None


def _stats(values):
    return dict(totalMs=sum(values), meanMs=_ratio(sum(values), len(values)),
                medianMs=median(values) if values else None,
                positive=sum(x > 0 for x in values), neutral=values.count(0),
                negative=sum(x < 0 for x in values))


def _share(ordinary, other):
    """Ordinary share interval giving nonnegative mean, assuming identical opening mix."""
    if min(ordinary, other) >= 0:
        return [0, 1]
    if max(ordinary, other) < 0:
        return None
    crossing = _ratio(-other, ordinary - other)
    return [crossing, 1] if ordinary > other else [0, crossing]


def summarize(batch):
    rows = [row for row in batch if row['accessible']]
    out = dict(draw=len(batch), accessible=len(rows), started=sum(r['started'] for r in rows),
               measured=sum(r['measured'] for r in rows))
    for scope in SCOPES:
        series = [row[scope] for row in rows]
        contacts = [s for s in series if s['contactOnly']]
        block = out[scope] = dict(contactOnlyStarts=len(contacts),
                                  retainedFactsForegone=sum(s['foregone'] for s in contacts),
                                  strategy={})
        for name in model.SCENARIOS:
            cases = [s['strategy'][name] for s in series]
            models = {k: _stats([c['netMs'][k] for c in cases]) for k in CASES
                      if name == 'ordinary' or not k.startswith('ordinary')}
            group = {k: _stats([s['strategy'][name]['netMs'][k] for s in contacts])
                     for k in ('base', 'contactChecks', 'stopAtPreview')}
            gross = sum(c['grossMs'] for c in cases)
            net = models['base']['totalMs']
            block['strategy'][name] = dict(
                models=models, contactOnly=group, avoidedEntryMs=gross,
                breakEvenEntryFactor=_ratio(gross - net, gross),
                netMsPerStart=_ratio(net, out['started']))
        totals = {k: v['models']['base']['totalMs'] for k, v in block['strategy'].items()}
        block['ordinaryShareForNonloss'] = {
            name: _share(totals['ordinary'], totals[name]) if rows else None
            for name in ('fast', 'power')}
    return out


def run(version, verify):
    # Keep study loading out of the pure calculation and synthetic tests.
    sys.path.insert(0, str(HERE))
    from levers import (DEST, OLD, OUT, ROOT, STUDIES, TIME, by_site, digest_file, emit,
                        frozen, groups, read, require)
    study = STUDIES / (version + '.json')
    timed = TIME[version]
    data, costs = read(study), read(timed)
    require(__debug__ and data['version'] == version and not data['developmentOnly']
            and costs['inputs'][study.relative_to(ROOT).as_posix()] == digest_file(study),
            'Full matching study required with assertions enabled')
    _, questions = frozen(False)
    rows = []
    for graded, pair in zip(data['rows'], costs['pairs'], strict=True):
        pid, cost = graded['page_id'], pair[version]
        require(pid == cost['page_id'] and cost['accessible'] == ('totals' in graded),
                'Mismatched opening')
        row = {k: graded[k] for k in ('page_id', 'site', 'cohort', 'split')}
        row['accessible'] = cost['accessible']
        if cost['accessible']:
            raw = read(OUT / ('v' + version) / (pid + '.json'))
            row.update(started=cost['started'], measured=cost['measured'],
                       **score(graded, raw, questions[pid], cost, bundled_pdf=version != OLD))
        else:
            require(pid not in questions, 'Missing performance evidence')
        rows.append(row)
    require(len(rows) == len({r['page_id'] for r in rows}) == 584
            and sum(r['accessible'] for r in rows) == 573, 'Incomplete drawing')
    cohorts = {}
    for name, batch in groups(rows):
        block = cohorts[name] = summarize(batch)
        block['bySite'] = {site: summarize(part) for site, part in by_site(batch)}
        expected = costs['cohorts'][name]['applications'][version]
        for strategy, result in block['allEligible']['strategy'].items():
            base = result['models']['base']
            source = expected['scenarios'][strategy]
            require(block['accessible'] == expected['forms']
                    and all(base[k] == source[k] for k in ('positive', 'neutral', 'negative'))
                    and isclose(base['totalMs'], source['totals']['netMs'], rel_tol=0, abs_tol=1e-6),
                    'Original costs changed')
    files = (study, timed, Path(__file__).resolve(), HERE / 'levers.py', HERE / 'opportunities.py',
             Path(model.__file__))
    payload = dict(version=version, archive=data['inputs']['archive'], cases=CASES,
                   units='Signed modeled milliseconds per accessible opening. Each case stands alone.',
                   inputs={p.relative_to(ROOT).as_posix(): digest_file(p) for p in files},
                   cohorts=cohorts)
    emit(DEST / ('strategy-costs-' + version + '.json'), payload, verify)


if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
    from levers import VERSIONS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=VERSIONS)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    run(args.version, args.verify)
