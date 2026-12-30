"""Synthetic design and clock checks only."""
from collections import Counter
from itertools import product
import unittest

from .browser import ARMS,TYPES,SIZES,REPEATS,schedule,markup,stats,summary,check


class Design(unittest.TestCase):
    def test_paired_permutation(self):
        tasks=list(schedule(REPEATS))
        self.assertEqual(len(tasks),144)
        keys=Counter((r['kind'],r['size'],r['position'],r['exposure'],r['order'][0]) for r in tasks)
        factors=product(TYPES,SIZES,('first','last'),('hidden','visible'),ARMS)
        self.assertEqual(keys,dict.fromkeys(factors,1))
        for row in tasks:
            self.assertEqual('[data-value^=alt]' in markup(row),row['exposure']=='hidden')
            self.assertEqual(sorted(row['order']),ARMS)

    def test_negative_savings_and_missing_trials(self):
        costs=stats([{'base':100,'filtered':t} for t in (90,100,102,103,104)])
        self.assertEqual(costs['medianPairedSavedMs'],-2)
        self.assertEqual((costs['faster'],costs['ties'],costs['slower']),(1,1,3))
        with self.assertRaises(ValueError):
            summary([],REPEATS)

    def test_wrong_identity_or_clock_invalidates_comparison(self):
        row=next(schedule(1))
        first=dict(value='',label='Dove Technical College',selected='approved',
                   invalid=False,open=False,visible=True,connected=True,optionCount=8,masked=0,
                   first='approved',last='alt6',kept=['','keep@example.invalid',False],
                   chosen=[['school--0','approved']],offline=True,queries=[],changes=[])
        obs=dict(arm='base',ms=104,initialURL='about:blank',samePage=True,first=first,late=first,
                 valid=True,committed=True)
        check(row,obs)
        for mutate in (dict(ms=0),dict(ms=float('nan')),dict(valid=False),dict(samePage=False),
                       dict(first=first|dict(offline=False)),dict(late=first|dict(selected='stale')),
                       dict(late=first|dict(changes=['submit'])),dict(late=first|dict(masked=7))):
            with self.assertRaises(ValueError):
                check(row,obs|mutate)
