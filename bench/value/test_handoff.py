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
    ops={v:dict(credited=1,started=True,measured=True,manualMs=dict.fromkeys(model.SCENARIOS,5000),
                duplicateFile=0,clear=dict.fromkeys(h.strategy.SCOPES,0)) for v in VERSIONS}
    return dict(page_id=str(pid),employer_id=str(employer),site='fixture',savings=sym,operations=ops)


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

    def test_avoidable_cleanup_and_changed_demand_are_separate(self):
        data=[row(1,1,0,0),row(2,1,0,0)]
        a,b=VERSIONS
        data[1]['operations'][b]['clear']['requiredOnly']=1
        data[0]['operations'][b].update(credited=0,started=False,measured=False)
        data[1]['operations'][a]['duplicateFile']=1
        data[1]['operations'][a]['manualMs']['fast']=5100
        group=h.block(data,VERSIONS)
        self.assertEqual(group['transitions']['starts'],{'11':1,'10':1})
        self.assertEqual(group['transitions']['fewerCredited'],1)
        self.assertEqual(group['transitions']['manualDemandChanged']['fast'],1)
        tests=group['cleanupSensitivity']
        self.assertEqual(tests['requiredOnly']['ordinary'][b]['meanMs'],-750)
        self.assertEqual(tests['allEligible']['ordinary'][b]['meanMs'],0)
        self.assertEqual(tests['allEligible']['ordinary'][a]['meanMs'],1725)
        self.assertEqual(group['workflows']['requiredOnly']['ordinary'][b]['meanMs'],0)

    def test_wrong_text_that_will_not_be_replaced(self):
        def cleanup(raw):
            grade=h.grade(raw,QUESTIONS)
            given=model.estimate(grade,raw,QUESTIONS,raw['scanMs'])
            return h.operations(given,grade,raw,QUESTIONS,False)['clear']
        raw=_fixture(h.OLD)
        raw.update(workerMs=900)
        for step in ('early','after'):
            raw[step][1]['value']='unrelated'
        self.assertEqual(cleanup(raw),dict(allEligible=0,requiredOnly=1))
        raw['before'][1]['required']=True
        self.assertEqual(cleanup(raw),dict(allEligible=1,requiredOnly=1))
        raw['after'][1]['value']=''
        self.assertEqual(cleanup(raw),dict(allEligible=0,requiredOnly=0))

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

    def test_only_one_stable_wrong_attachment_is_double_charged(self):
        qs=[dict(uid='a',category='file',type='file',fileKind='resume',required=True),
            dict(uid='b',category='file',type='file',fileKind='other',required=False)]
        before=[q|dict(value='') for q in qs]
        post=[before[0],before[1]|dict(value='x')]
        pdf=dict(mode='extension',uid='b',actionMs=100,early=dict(fields=post),late=dict(fields=post))
        raw=dict(started=True,before=before,early=before,after=before,pdf=pdf,status='ran',workerMs=200)
        grade=dict(totals=dict(correct=0,measured=True,started=True),knownByField=[],status='ran',
                   workerMs=200,fileMs=100,fileMode='extension')
        def discount(data):
            cost=model.estimate(grade,data,qs,100)
            self.assertFalse(cost['counts']['fileCredit'])
            return h.operations(cost,grade,data,qs,False)['duplicateFile']
        self.assertEqual(discount(raw),1)
        for change in [dict(before=post),dict(early=post),dict(after=post),dict(early=[]),
                       dict(pdf=pdf|dict(late=dict(fields=before))),
                       dict(pdf=pdf|dict(late=dict(fields=[]))),
                       dict(pdf=pdf|dict(uid='missing')),
                       dict(pdf=pdf|dict(early=dict(fields=[before[0],post[1]|dict(type='text')])))]:
            self.assertEqual(discount(raw|change),0)
