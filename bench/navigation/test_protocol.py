from collections import Counter
import unittest

if __package__:
    from . import protocol as p
else:
    import protocol as p


class NavigationTests(unittest.TestCase):
    def test_balance(self):
        events=list(p.schedule())
        self.assertEqual(len(events),72)
        self.assertEqual(len({(i,slug) for i,slug,order in events}),72)
        starts=Counter((slug,order[0]) for i,slug,order in events)
        self.assertEqual(len(starts),24)
        self.assertEqual(set(starts.values()),{3})

    def test_reject_partial_evidence(self):
        value=dict(case='six',message='focused',text='Project detail 6',active='q6',focused=['q6'],valuesStable=True,
                   writes=0,submitSignals=0,offline=True,required=9,prefix=6,invocations=1,ms=850)
        self.assertTrue(p.check(value))
        for key,wrong in (('message','other'),('text','Project detail 1'),('active','q2'),('focused',['q1','q6']),('valuesStable',False),
                          ('writes',1),('submitSignals',1),('offline',False),('invocations',2),
                          ('required',8),('prefix',0),('ms',float('nan'))):
            with self.subTest(key=key):
                self.assertFalse(p.check(value|{key:wrong}))

    def test_notification_must_match(self):
        base=dict(case='removed',message='changed',active='',focused=[],valuesStable=True,
                  writes=0,submitSignals=0,offline=True,required=9,prefix=5,invocations=1,ms=200)
        complete=base|dict(case='finished',message='empty',prefix=12,required=12)
        self.assertTrue(p.check(base))
        self.assertTrue(p.check(complete))
        self.assertFalse(p.check(base|dict(message='empty')))
        self.assertFalse(p.check(complete|dict(message='changed')))


if __name__=='__main__':
    unittest.main()
