"""Check balance, gesture accounting and rejection of ineffective actions."""
from collections import Counter
from copy import deepcopy
import unittest
from .interactions import schedule,ARMS,REPEATS,PATTERNS,summary,gestures


def synthetic():
    for i,p,a in schedule(REPEATS):
        before=dict(trace=[],submits=0,offline=True,selection='',radio='',toggles=[],touchedOther=False)
        end=before|dict(trace=['auth','s'+p[1],'t'+p[2]],selection=p[0],radio='s'+p[1],toggles=['t'+p[2]])
        started=0 if a=='native' else 3
        use=dict(ok=True,stored=False,gestures=gestures(p,a),trusted=True,wait=[300]*started,started=started)
        yield dict(early=end,late=deepcopy(end),action=use,before=before,condition=[i,p,a])


class Tests(unittest.TestCase):
    def test_design(self):
        steps=list(schedule(REPEATS))
        self.assertEqual(len(set(steps)),100)
        for p in PATTERNS:
            orders=[[arm for n,pat,arm in steps if n==rep and pat==p] for rep in range(REPEATS)]
            cross=Counter((a,b) for order in orders for a,b in zip(order,order[1:]))
            self.assertEqual(cross,{(a,b):2 for a in ARMS for b in ARMS if a!=b})
            self.assertTrue(all(Counter(row)==dict.fromkeys(ARMS,2) for row in zip(*orders)))

    def test_clock_and_keyboard_cost(self):
        measures=summary(list(synthetic()),REPEATS)
        for mode in ('keyboard','previous','mixed','pointer'):
            self.assertEqual(measures[mode]['medianPanelWaitMs'],900)
        self.assertEqual(measures['native']['keys'],[6,7])
        self.assertEqual(measures['mixed']['keys'],[4])
        self.assertEqual(measures['mixed']['clicks'],[1])
        self.assertEqual(measures['keyboard']['modeledMs']['power']['medianPairedSavedVs']['native'],-850)
        self.assertEqual(measures['mixed']['modeledMs']['ordinary']['medianPairedSavedVs']['previous'],1800)

    def test_failed_run_invalidates_speed_report(self):
        for group,change in [('action',dict(started=0)),('action',dict(stored=True)),
                             ('before',dict(selection='n')),('late',dict(touchedOther=True)),
                             ('early',dict(submits=1)),('late',dict(offline=False)),
                             ('action',dict(trusted=False)),('action',dict(gestures=[]))]:
            rows=list(synthetic())
            rows[0][group].update(change)
            with self.assertRaises(ValueError):
                summary(rows,REPEATS)
