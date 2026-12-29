"""Keep the time study tied to complete pairs and independently retained answers."""
from copy import deepcopy
import unittest

from student_time import (OLD, NEW, bind, check_costs, cold_row, grade, pair, panel_row,
                          rollup, study_pairs)
from bench.time_saved.test_model import document, question, trial


def specimen(pid='p', size=1, mode=None):
    if mode:
        qs, r = document(mode)
        r['page_id'] = pid
    else:
        qs = [question('a'+str(i)) for i in range(size)]
        r = trial(qs, {x['uid']: x['expected'] for x in qs}, pid=pid)
    r.update(site='Lever', split='test')
    g = grade(r, qs) | dict(cohort='primary', employer_id=pid)
    return g, r, qs


class TimeStudy(unittest.TestCase):
    def test_direct_elapsed_is_not_driver_time_and_source_stays_intact(self):
        g, r, qs = specimen()
        r.update(scanMs=100, panelActionMs=185, machineMs=285, clickToResultMs=9000)
        r.pop('workerMs')
        original = deepcopy(r)
        timed = panel_row(g, r, qs)
        self.assertEqual(r, original)
        self.assertEqual(timed['times']['observedWorkerMs'], 185)
        self.assertEqual(timed['scenarios']['ordinary']['netMs'], -2535)
        for d in ({'machineMs': 0}, {'status': 'error'}, {'pdf': {}}, {'started': False}):
            with self.assertRaises(ValueError):
                panel_row(g, r | d, qs)

    def test_full_draw_keeps_missed_starts_and_inaccessible(self):
        g, r, qs = specimen('a')
        success = cold_row(g, r, qs, 200, OLD)
        r.update(status='blocked', started=False)
        g = g | grade(r, qs)
        blocked = cold_row(g, r, qs, 200, NEW)
        gone = dict(page_id='b', site='Lever', preflight='closed', cohort='primary',
                    employer_id='b', split='test')
        x = cold_row(gone, None, None, 450, NEW)
        s = rollup([pair(success, blocked), pair(x, x)])
        self.assertEqual((s['draw'], s['accessible']), (2, 1))
        self.assertEqual(s['applications'][NEW]['started'], 0)
        self.assertEqual(s['fullDraw'][NEW]['scenarios']['ordinary']['neutral'], 2)
        self.assertEqual(s['applications'][OLD]['scenarios']['ordinary']['negative'], 1)
        self.assertEqual(s['bySite']['Lever']['additional']['scenarios']['ordinary']['positive'], 1)
        with self.assertRaises(ValueError):
            cold_row(g, None, None, 200, OLD)
        with self.assertRaises(ValueError):
            rollup([pair(x, x), pair(x, x)])

    def test_bands_are_based_on_known_count(self):
        bins = []
        for n in (4,5,8,9,12,13):
            g, r, qs = specimen(str(n), n)
            row = cold_row(g, r, qs, 100, OLD)
            bins.append(row['factBand'])
        self.assertEqual(bins, ['0-4','5-8','5-8','9-12','9-12','13+'])

    def test_combined_click_is_an_upside_scenario_only(self):
        g, r, qs = specimen(mode='extension')
        a, b = (cold_row(g, r, qs, 200, v) for v in (OLD, NEW))
        self.assertEqual((a['counts']['combinedEligible'], b['counts']['combinedEligible']), (0, 1))
        self.assertEqual(b['scenarios']['ordinary']['netMs'], a['scenarios']['ordinary']['netMs'])
        optimistic = b['scenarios']['ordinary']['sensitivity']['combinedIfAvailable']
        self.assertEqual(optimistic - a['scenarios']['ordinary']['netMs'], 1300)
        g, r, qs = specimen(mode='browser')
        x = cold_row(g, r, qs, 200, NEW)
        self.assertEqual((x['counts']['fileCredit'], x['counts']['combinedEligible']), (0, 0))

    def test_mismatched_and_unbalanced_work_refused(self):
        g, r, qs = specimen()
        x = cold_row(g, r, qs, 200, NEW)
        with self.assertRaises(ValueError):
            cold_row(g, r | dict(version=OLD), qs, 200, NEW)
        with self.assertRaises(ValueError):
            pair(x, x | dict(split='dev'))
        with self.assertRaises(ValueError):
            bind(x, g | dict(page_id='other'))
        with self.assertRaises(ValueError):
            list(study_pairs({OLD: dict(version=OLD, inputs={'archive':'a'})}, {},
                 {'provenance':{'archives':{OLD:'b'}}}))
        x['scenarios']['fast']['netMs'] += 1
        with self.assertRaises(ValueError):
            check_costs(x)


if __name__ == '__main__':
    unittest.main()
