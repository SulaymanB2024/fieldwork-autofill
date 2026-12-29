"""Synthetic costs with no study imports, site access or answer keys."""
import json
import unittest
from copy import deepcopy
from itertools import product

from bench.time_saved import model
from .strategy_costs import _share, score, summarize


def field(key, n, required=True, kind='text', combo=False):
    return dict(key=key, type=kind, category='known', required=required,
                expected=('1' if key == 'phone' else 'x') * n, combo=combo)


CONTACTS = [field('firstName', 6), field('lastName', 8), field('email', 24), field('phone', 10)]


def sample(spec, filled=None, *, worker=200, scan=100, started=True, measured=True, wrong=False):
    qs = [q | dict(uid=str(i)) for i, q in enumerate(spec)]
    if filled is None:
        filled = len(qs) if measured else 0
    facts = [dict(uid=q['uid'], key=q['key'], status='correct' if i < filled else 'blank')
             for i, q in enumerate(qs)]
    before = [dict(uid=q['uid'], required=q['required'], type=q['type'], valid=True,
                   combo=q['combo'], value='') for q in qs]
    after = [b | dict(value=q['expected'] if i < filled else '',
                      selected=q['expected'] if i < filled and q['combo'] else '')
             for i, (b, q) in enumerate(zip(before, qs, strict=True))]
    if wrong:
        after.append(dict(uid='surprise', value='unwanted', type='text'))
    meta = dict(page_id='fake', site='fake', status='ran' if measured else 'error', workerMs=worker)
    totals = dict(started=started, measured=measured, correct=filled)
    graded = dict(**meta, totals=totals, knownByField=facts)
    raw = dict(**meta, started=started, before=before, early=after, after=after)
    return graded, raw, qs, model.estimate(graded, raw, qs, scan)


def row(*args, **kwargs):
    inputs = sample(*args, **kwargs)
    cost = inputs[-1]
    return dict(accessible=True, started=cost['started'], measured=cost['measured'],
                **score(*inputs))


def cases(r, name='fast', scope='allEligible'):
    return r[scope]['strategy'][name]['netMs']


class StrategyCosts(unittest.TestCase):
    def test_four_contacts(self):
        r = row(CONTACTS)
        self.assertEqual(r['allEligible']['foregone'], 4)
        for name, base, contact, group, stop, chord, filters in [
                ('ordinary', 2150, 2150, 2150, -2750, 2850, -450),
                ('fast', -4400, -2000, -3800, -2100, -3850, -6400),
                ('power', -3950, -2150, -3500, -1550, -3550, -5350)]:
            d = cases(r, name)
            self.assertEqual((d['base'], d['contactChecks'], d['groupChecks'], d['stopAtPreview'],
                              d['keyboardOpen'], d['twoExtraClicks']),
                             (base, contact, group, stop, chord, filters))
        ordinary = cases(r, 'ordinary')
        self.assertEqual(ordinary['ordinaryBrowser'], 1700 - 7450)
        self.assertEqual(ordinary['ordinaryBrowserChecks'], 4900 - 7450)
        self.assertEqual(ordinary['shortcutChecks'], 2150 + 800)  # One long copied email.

    def test_partial_suggestion_and_required_only(self):
        r = row(CONTACTS[:3] + [field('phone', 10, required=False)], 3)
        d = cases(r)
        self.assertEqual(d['base'], -5100)
        self.assertEqual(d['contactChecks'], -3300)
        self.assertEqual(d['groupChecks'], d['base'])
        self.assertEqual(d['cheaperEntry'], d['base'])
        # One optional residual keeps the browser action on the full-demand path only.
        required = cases(r, scope='requiredOnly')
        self.assertEqual(required['base'], -3800)
        self.assertEqual(required['contactChecks'], -2000)
        self.assertEqual(required['groupChecks'], -3200)
        optional = row(CONTACTS + [field('major', 20, required=False)])
        self.assertFalse(optional['allEligible']['contactOnly'])
        self.assertTrue(optional['requiredOnly']['contactOnly'])
        self.assertEqual(cases(optional, scope='requiredOnly')['base'], -5000)

    def test_actual_shortcuts_only_and_review_of_unexpected_outputs(self):
        spec = [field('short', 3), field('medium', 5), field('long', 6),
                field('city', 12, combo=True), field('country', 12, kind='select-one'),
                field('phone', 10, kind='checkbox')]
        r = row(spec, wrong=True)
        self.assertFalse(r['allEligible']['contactOnly'])
        for name, extra in [('ordinary', 0), ('fast', 600), ('power', 900)]:
            d = cases(r, name)
            self.assertEqual(d['shortcutChecks'] - d['base'], extra)
            self.assertEqual(d['contactChecks'], d['base'])
            self.assertEqual(d['stopAtPreview'], d['base'])
        self.assertLess(cases(r)['shortcutChecks'], cases(row(spec))['shortcutChecks'])

    def test_failure_unstarted_and_no_demand(self):
        failure = row([field('major', 8)], worker=None, measured=False)
        self.assertEqual(cases(failure)['base'], -37100)
        self.assertEqual(cases(failure)['contactChecks'], -37100)
        self.assertEqual(cases(failure)['stopAtPreview'], -37100)
        unstarted = row(CONTACTS, started=False, measured=False, worker=None)
        self.assertTrue(all(x == 0 for x in cases(unstarted).values()))
        empty = row([field('phone', 10, required=False)])
        self.assertFalse(empty['requiredOnly']['contactOnly'])
        self.assertEqual(cases(empty, scope='requiredOnly')['contactChecks'], -3900)

    def test_no_stopping_for_unknown_or_resume(self):
        for question in (field('major', 10),
                         dict(category='file', type='file', fileKind='resume', required=True)):
            graded, raw, qs, _ = sample(CONTACTS)
            qs.append(dict(question, uid='extra'))
            if question['category'] == 'known':
                graded['knownByField'].append(dict(uid='extra', key='major', status='blank'))
            cost = model.estimate(graded, raw, qs, 100)
            self.assertFalse(score(graded, raw, qs, cost)['allEligible']['contactOnly'])

    def test_bad_replay_and_no_mutation(self):
        inputs = sample(CONTACTS)
        copy = deepcopy(inputs)
        score(*inputs)
        self.assertEqual(inputs, copy)
        inputs[-1]['scenarios']['power']['netMs'] += 1
        with self.assertRaises(ValueError):
            score(*inputs)

    def test_distribution_and_thresholds(self):
        r = row(CONTACTS)
        s = summarize([r, row([], started=False, measured=False), dict(accessible=False)])
        self.assertEqual((s['draw'], s['accessible'], s['started'], s['measured']), (3, 2, 1, 1))
        all_work = s['allEligible']
        self.assertEqual(all_work['retainedFactsForegone'], 4)
        ordinary = all_work['strategy']['ordinary']
        self.assertEqual(ordinary['models']['base']['meanMs'], 1075)
        self.assertEqual(ordinary['netMsPerStart'], 2150)
        self.assertEqual(ordinary['breakEvenEntryFactor'], round(7450 / 9600, 6))
        self.assertEqual(all_work['ordinaryShareForNonloss']['fast'], [round(4400 / 6550, 6), 1])
        self.assertEqual(_share(0, -1), [1, 1])
        self.assertEqual(_share(-1, 0), [0, 0])
        self.assertEqual(_share(-2, 8), [0, 0.8])
        self.assertEqual(_share(0, 0), [0, 1])
        self.assertIsNone(_share(-2, -1))
        empty = summarize([])
        self.assertIsNone(empty['allEligible']['strategy']['power']['breakEvenEntryFactor'])
        self.assertIsNone(empty['requiredOnly']['ordinaryShareForNonloss']['fast'])
        json.dumps([s, empty], allow_nan=False)

    def test_power_bound_without_latency(self):
        for n, m in product(range(5), range(9)):
            for filled in range(n + m + 1):
                d = cases(row(CONTACTS[:n] + [field('major', 20)] * m,
                              filled, worker=0, scan=0), 'power')
                self.assertLessEqual(d['base'], -2150 - 50 * filled)
                self.assertLessEqual(d['contactChecks'], -2150 + 300 * (0 < n <= filled))


if __name__ == '__main__':
    unittest.main()
