"""Synthetic signed costs with repeated employers, failed steps and changed assignments."""
import json
import math
from pathlib import Path
from statistics import stdev
from tempfile import TemporaryDirectory
import unittest

from . import handoff as h
from bench.panel_time.test_analysis import _fixture,QUESTIONS
from bench.time_saved import model

VERSIONS=h.OLD,h.LATEST


def row(pid,employer,old,new):
    sym={v:{scope:dict.fromkeys(h.OPTIONS,cost) for scope in h.strategy.SCOPES}
         for v,cost in zip(VERSIONS,(old,new))}
    return dict(page_id=str(pid),employer_id=str(employer),site='fixture',savings=sym)


class Uncertainty(unittest.TestCase):
    def test_unclustered_limit(self):
        x=list(range(-20,20))
        d=h.cluster_summary(list(map(str,x)),x)
        self.assertAlmostEqual(d['clusterSEMs'],stdev(x)/math.sqrt(len(x)),places=4)
        self.assertEqual((d['positive'],d['neutral'],d['negative']),(19,1,20))

    def test_repeated_jobs_cannot_create_independent_evidence(self):
        x=list(range(34))
        g=list(map(str,x))
        single=h.cluster_summary(g,x)
        repeated=h.cluster_summary(g*10,x*10)
        self.assertEqual(single['normal95Ms'],repeated['normal95Ms'])
        self.assertEqual(repeated['employers'],len(x))
        self.assertIsNone(h.cluster_summary(['one']*34,x)['normal95Ms'])

    def test_unequal_sizes_keep_opening_weights(self):
        x=[1]*2+[2]*6+[3]*12
        g=['a']*2+['b']*6+['c']*12
        self.assertEqual(h.cluster_summary(g,x)['meanMs'],2.5)
        self.assertIsNone(h.cluster_summary(list(map(str,range(35))),[0]*35)['normal95Ms'])
        self.assertIsNone(h.cluster_summary([],[])['meanMs'])

    def test_invalid_series(self):
        for groups,values in [([''],[1]),([],[-1]),(['a'],[False]),(['a'],[float('inf')])]:
            with self.assertRaises(ValueError):
                h.cluster_summary(groups,values)

    def test_paired_changes_and_exclusions(self):
        data=[row(i,i,(-1)**i*550,i-9) for i in range(40)]
        out=h.block(data,VERSIONS,43)
        self.assertEqual(out['excluded'],3)
        additional=out['workflows']['allEligible']['ordinaryBrowserChecks']['additional']
        self.assertEqual((additional['meanMs'],additional['positive'],additional['negative']),(10.5,20,20))
        self.assertEqual(out['bySite']['fixture'],out['workflows'])
        with self.assertRaises(ValueError):
            h.block(data+data[:1],VERSIONS)
        with self.assertRaises(ValueError):
            h.block(data,VERSIONS,39)

    def test_observed_click_costs_and_cold_failures(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            for panel in (True,False):
                pair=dict(page_id='fake',site='Ashby',cohort='primary',split='test',employer_id='1',accessible=True)
                for v in VERSIONS:
                    raw=_fixture(v)
                    if not panel:
                        raw=dict(page_id='fake',site='Ashby',split='test',employer='Sample',
                                 version=v,audit={},status='guard_failure',oracle_sha256=raw['oracle_sha256'])
                    p=base/('v'+v)/'fake.json'
                    p.parent.mkdir(exist_ok=True)
                    p.write_text(json.dumps(raw))
                    if panel:
                        raw['workerMs']=raw['panelActionMs']
                    rec=model.estimate(h.grade(raw,QUESTIONS),raw,QUESTIONS,raw.get('scanMs',0),
                                       bundled_pdf=not panel and v==h.LATEST)
                    pair[v]=rec|dict(cohort='primary',employer_id='1')
                r=h.score(pair,VERSIONS,{'fake':QUESTIONS},base,panel)
                expected=140 if panel else 0
                for scope in h.strategy.SCOPES:
                    for name in h.OPTIONS:
                        old,new=[r['savings'][v][scope][name] for v in VERSIONS]
                        self.assertEqual(new-old,expected)
                pair[h.OLD]['scenarios']['ordinary']['netMs']+=1
                with self.assertRaises(ValueError):
                    h.score(pair,VERSIONS,{'fake':QUESTIONS},base,panel)
