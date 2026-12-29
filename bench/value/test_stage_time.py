"""Synthetic clocks. Never open a real form or study row."""
import unittest

from .stage_time import describe, detail, inventory, summary


def measured(worker=610, engine=605, frames=1, **audit):
    grade = dict(page_id='a', site='Example', cohort='test', split='dev',
                 status='ran', totals=dict(started=1, measured=1))
    stage = dict(discoveryMs=10, writeMs=120, geoMs=300, readbackMs=170)
    raw = dict(page_id='a', site='Example', status='ran', started=True,
               workerMs=worker, audit=audit, diagnostic=dict(engineMs=engine, stages=[stage]*frames))
    return grade,raw


class ClockTests(unittest.TestCase):
    def test_nearest_rank_and_empty(self):
        self.assertEqual(describe([]), {'n':0})
        self.assertEqual(describe(reversed(range(1,21))),
                         dict(n=20,sum=210,mean=10.5,median=10.5,p90=18,p95=19,max=20))

    def test_signed_clocks(self):
        low=inventory(*measured(598,599))
        self.assertEqual((low['driverAndTabMs'],low['otherEngineMs']),(-1,-1))
        s=summary([low,inventory(*measured())])
        self.assertEqual(s['singleFrame']['otherEngineMs']['sum'],4)
        self.assertEqual(s['singleFrame']['driverAndTabMs']['sum'],4)
        self.assertEqual(s['singleFrame']['workerMs']['sum'],1208)
        self.assertEqual(s['inconsistentClocks'],0)

    def test_missing_phases_never_remove_worker_clocks(self):
        series=[measured(610,605,n) for n in (0,2)]+[measured(500,606),measured(1000,200)]
        s=summary([inventory(*pair) for pair in series])
        self.assertEqual((s['measured'],s['unavailablePhases'],s['inconsistentClocks']),(4,2,2))
        self.assertEqual(s['measuredWorkerMs']['n'],4)
        self.assertEqual(s['atMostMs']['500'],1)
        self.assertEqual(s['atMostMs']['1000'],4)
        self.assertEqual(s['singleFrame']['engineMs'],{'n':0})

    def test_accessible_and_all_starts(self):
        g,r=measured()
        g['totals']['measured']=0
        g['status']=r['status']='guard_failure'
        timed=inventory(g,r)
        r.pop('workerMs')
        failed=inventory(g,r)
        g['totals']['started']=0
        r['started']=False
        missed=inventory(g,r)
        g.pop('totals')
        g['status']='closed'
        s=summary([timed,failed,missed,inventory(g,None)])
        self.assertEqual((s['draw'],s['accessible'],s['started'],s['measured']),(4,3,2,0))
        self.assertEqual(s['startedMissingClock'],1)
        self.assertEqual(s['allObservedStartsMs']['n'],1)
        self.assertEqual(s['measuredWorkerMs'],{'n':0})

    def test_request_strata(self):
        rows=[inventory(*measured(allowedCities=c,allowedEducation=e)) for c in (0,2) for e in (0,1)]
        d=detail(rows)
        self.assertEqual({k:v['measured'] for k,v in d['byRequests'].items()},
                         {'city':1,'education':1,'city+education':1,'neither':1})

    def test_identity_and_clock_types(self):
        g,r=measured()
        for patch in (dict(page_id='other'),dict(status='other'),dict(site='other'),
                      dict(started=False),dict(workerMs=-1),dict(workerMs=True)):
            with self.assertRaises(ValueError):
                inventory(g,r|patch)
        with self.assertRaises(ValueError):
            inventory(g,None)
        r['diagnostic']['stages'][0]['writeMs']=-1
        with self.assertRaises(ValueError):
            inventory(g,r)
