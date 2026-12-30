"""Only authored fixtures. No company names, applicant answers or labels should reach the viewer."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import study_report as report
from bench.time_saved.model import assumptions


def trial():
    r=dict(page_id='EXAMPLE1',preflight='application',status='ran',employer='redacted_employer',
           url='https://redacted.invalid',site='Greenhouse',blocker='locallyComplete',workerMs=950,
           knownByField=[dict(key='firstName',status='correct',required=True,uid='redacted_label')],
           flags={},issues=[],mandatoryBeyondProfile=[],requiredGaps=[],fileMode=None,fileMs=None,fileResult='absent')
    r['totals']=dict.fromkeys(report.COUNTS,0)|dict(forms=1,started=1,measured=1,known=1,correct=1,
        required=1,requiredKnown=1,requiredCorrect=1,allKnown=1,requiredFacts=1,endToEnd=1,assumingResume=1,
        profileOnlyCeiling=1,wholeBeforeFile=1)
    audit=dict(totals=dict(baseCorrect=1,baseEndToEnd=1,known=1,requiredKnown=1,correct=1,
        requiredCorrect=1,matchedForm=1,stableEndToEnd=1,auditedEndToEnd=1),exclusions={})
    return r,audit


def closed():
    return dict(page_id='EXAMPLE2',site='Lever',preflight='expired',status='inaccessible',blocker='inaccessible')


def reference(rows):
    active=[r for r in rows if r['reachable']]
    n=len(active)
    fields=dict(firstName=dict(n=n,correct=n)) if n else {}
    t=dict(n=n,median=950 if n else None,p95=950 if n else None)
    return dict(draw=len(rows),employers=len(rows),accessible=n,totals=sum((Counter(r['counts']) for r in active),Counter()),
                status=dict(Counter(r['outcome'] for r in rows)),preflight=dict(Counter(r['access'] for r in rows)),
                issues={},flags={},firstBlocker=dict(Counter(r['obstacle'] for r in rows)),mandatoryTopics={},
                knownByKey=fields,requiredResume=dict(required=0),rates={},
                timing=dict(workerMs=t,workerAtMostMs={'2000':n},completeRequiredActionsMs=t),
                endToEndPages=[r['id'] for r in active if r['counts']['endToEnd']])


def fixture():
    a,b=report.OLD,report.FIX
    data=[report.footprint(*trial()),report.footprint(closed(),None)]
    ref=reference(data)|dict(bySite={r['board']:reference([r]) for r in data})
    delta=dict(n=1,positive=1,negative=0,neutral=0,meanMs=2000,normal95Ms=None)
    gains={a:delta|dict(meanMs=-900,positive=0,negative=1),b:delta|dict(meanMs=1100),'additional':delta}
    workflows=dict(allEligible=dict.fromkeys(report.WORKFLOWS,gains))
    changes=dict(starts={'11':1},measured={'11':1},moreCredited=0,fewerCredited=0,
                 manualDemandChanged=dict(ordinary=0,fast=0,power=0),cleanup={a:{},b:{}})
    costs={b:dict(accessible=1,cold=dict(workflows=workflows,bySite={'Greenhouse':workflows},
        cleanupSensitivity=workflows,bySiteCleanup={'Greenhouse':workflows},
        transitions=changes,bySiteTransitions={'Greenhouse':changes}))}
    block=report.strata('pooled',{a:data,b:data},{a:ref,b:ref},costs,{})
    wd=dict(draw=3,name='Test survey',access=dict(login_required=3),versions={})
    return dict(schema='test',cohorts=[block],costModel=assumptions(),workday=[wd],archives={},
                latestColdDateUTC='2000-01-01')


class Tests(unittest.TestCase):
    def test_one_more_control_or_an_alert(self):
        r,_=trial()
        r['totals'].update(endToEnd=0,required=2,needsResume=1)
        r['requiredGaps']=[dict(uid='cv',required=True,fileKind='resume')]
        self.assertEqual(report.remaining(r),1)
        r['totals'].update(browserHeld=1,postStable=1)
        self.assertEqual(report.remaining(r),1)
        r['totals'].update(productHeldRequired=1,endToEnd=1)
        self.assertEqual(report.remaining(r),0)
        r['totals'].update(endToEnd=0)
        r['issues']=[dict(status='unexpected',required=False)]
        self.assertIsNone(report.remaining(r))
        r['issues']=[]
        r['requiredGaps']*=2
        with self.assertRaises(ValueError):
            report.remaining(r)

    def test_handoff_split(self):
        view=fixture()['cohorts'][0]
        def project(group):
            return dict(versions={v:dict(draw=grade['draw'],accessible=grade['accessible'],**deepcopy(grade['handoff']))
                         for v,grade in group['grades'].items()})
        sites=view['sites']
        ref=project(sites['all'])|dict(bySite={k:project(v) for k,v in sites.items() if k!='all'})
        report.check_handoff(view,ref)
        ref['bySite']['Greenhouse']['versions'][report.FIX]['clear']['exact']={'1':1}
        with self.assertRaises(ValueError):
            report.check_handoff(view,ref)

    def test_guard_diagnostics_keep_both_sides_and_reject_unrecognized_content(self):
        group=dict(unmatchedStatus={report.OLD:dict(ran=1,guard_failure=1),
                                    report.NEW:dict(changed_page=1,no_fill_action=1)},
                   preFillStops={report.OLD:{'panel.pre_fill/suffix_changed':1},
                                 report.NEW:{'panel.identity/extra_pages':1}})
        data=report.panel_stops(group,2)
        self.assertEqual(data['unmatched'][report.NEW]['no_fill_action'],1)
        for invalid in [{},{'panel.pre_fill/suffix_changed':2},{'panel.identity/other':1},
                        {'https://fixture.invalid/personal':1},{'unresolved':True}]:
            bad=deepcopy(group)
            bad['preFillStops'][report.OLD]=invalid
            with self.assertRaises(ValueError):
                report.panel_stops(bad,2)
        group['unmatchedStatus'][report.NEW]['error']=1
        with self.assertRaises(ValueError):
            report.panel_stops(group,2)

    def test_identifiers_and_raw_text_removed(self):
        r,a=trial()
        record=report.footprint(r,a)
        self.assertNotIn('redacted',report.dump(record))
        self.assertNotIn('redacted',report.dump(fixture()))
        self.assertEqual(record['counts']['correct'],1)
        r['knownByField'][0]['key']='redacted@example.com'
        with self.assertRaises(ValueError):
            report.footprint(r,a)

    def test_denominators_and_inaccessible_site(self):
        sites=fixture()['cohorts'][0]['sites']
        self.assertEqual((sites['all']['draw'],sites['all']['accessible']),(2,1))
        self.assertEqual(sites['Lever']['accessible'],0)
        self.assertEqual(sites['Lever']['effort'],{})
        self.assertEqual(sites['Greenhouse']['grades'][report.FIX]['strict']['auditedEndToEnd'],1)

    def test_reject_duplicate_or_mismatched_records(self):
        r=report.footprint(*trial())
        for batch in ([r,r],[],[r|dict(board='Lever')]):
            with self.assertRaises(ValueError):
                report.validate_versions({report.OLD:[r],report.NEW:batch})

    def test_mixed_builds_or_unobserved_cleanups(self):
        entry=fixture()['cohorts'][0]['sites']['all']['effort'][report.FIX]
        def source():
            return dict(workflows=dict(allEligible=deepcopy(entry['base'])),
                        cleanupSensitivity=dict(allEligible=deepcopy(entry['adjusted'])),
                        transitions=deepcopy(entry['transitions']))
        for k in ['workflows','cleanupSensitivity']:
            for v in [report.OLD,'additional',report.FIX]:
                data=source()
                stats=data[k]['allEligible']['ordinary']
                stats['other']=stats.pop(v)
                with self.assertRaises(ValueError):
                    report.model_view(data,'all',1,report.FIX)
        data=source()
        data['transitions']['measured']['00']=1
        with self.assertRaises(ValueError):
            report.model_view(data,'all',1,report.FIX)

    def test_reference_must_agree_with_openings(self):
        r=report.footprint(*trial())
        ref=reference([r])
        for update in (dict(accessible=0),dict(knownByKey={}),dict(endToEndPages=[]),dict(status={})):
            with self.assertRaises(ValueError):
                report.summarize([r],ref|update)

    def test_invalid_credits_or_missing_evidence(self):
        r,a=trial()
        for key,value in [('known',2),('fileResponses',1),('started',0),('needsResume',1),
                          ('requiredCorrect',0),('assumingResume',0)]:
            broken=deepcopy(r)
            broken['totals'][key]=value
            with self.assertRaises(ValueError):
                report.footprint(broken,a)
        a['totals']['auditedEndToEnd']=2
        with self.assertRaises(ValueError):
            report.footprint(r,a)

    def test_local_completion_can_be_stricter(self):
        r,a=trial()
        a['totals'].update(auditedEndToEnd=0,stableEndToEnd=0,matchedForm=0)
        a['exclusions']['uncertainMenu']=1
        rec=report.footprint(r,a)
        self.assertEqual(rec['counts']['endToEnd'],1)
        self.assertEqual(rec['checks']['auditedEndToEnd'],0)
        self.assertEqual(rec['reasons']['uncertainMenu'],1)

    def test_no_impossible_speedups(self):
        t=dict(n=2,singletonStrata=0,machineMs=dict(baselineMs=dict(n=2),candidateMs=dict(n=2),faster=1,tied=1,slower=0),
               scanMs={},panelActionMs={})
        self.assertEqual(report.effect(t)['n'],2)
        self.assertEqual(report.effect(None),{'n':0})
        t['machineMs']['faster']=2
        with self.assertRaises(ValueError):
            report.effect(t)

    def test_suppress_degenerate_or_sparse_timing_intervals(self):
        for n in (3,22):
            t=dict(n=n,singletonStrata=1,scanMs={},panelActionMs={},
                   machineMs=dict(baselineMs=dict(n=n),candidateMs=dict(n=n),faster=n,tied=0,slower=0,
                                  ci95=dict(reductionPct=[15,15],meanDeltaMs=[-200,-100])))
            result=report.effect(t)
            self.assertEqual(result['singletonStrata'],1)
            self.assertIsNone(result['machineMs']['ci95']['reductionPct'])
            self.assertEqual(result['machineMs']['ci95']['meanDeltaMs'],None if n<20 else [-200,-100])
            self.assertEqual(t['machineMs']['ci95']['reductionPct'],[15,15])

    def test_offline_integrity_and_payload_escaping(self):
        data=fixture()|dict(odd='</script>@@DATA@@<script>unlikely()')
        files=report.package(data,[dict(id='EXAMPLE1')])
        article=files['index.html'].decode()
        self.assertNotIn(data['odd'],article)
        payload=article.split('<script id="data" type="application/json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(payload),data)
        self.assertNotIn('src="http',article)
        self.assertNotIn('@@SCRIPT_HASH@@',article)
        self.assertEqual(json.loads(files['manifest.json'])['assignments'],1)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            report.emit(files,root,False)
            report.emit(files,root,True)
            (root/'study.json').write_text('{}')
            for verify in (True,False):
                with self.assertRaises(ValueError):
                    report.emit(files,root,verify)


if __name__=='__main__':
    unittest.main()
