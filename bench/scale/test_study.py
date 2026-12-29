"""Adversarial examples for the reporting layer. No measured openings."""
import copy
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/'tests')]
import contrast
from grade import grade,gold
from scale_scoring import sample,Q
from study import aggregate, further_work, document_outcome


def example(pid,kind='good',worker=350):
    q=copy.deepcopy(Q)
    q[0]['label']='First name';q[1]['label']='Resume';q[2]['label']='Visa sponsorship'
    r=sample()
    r.update(site='Ashby',page_id=pid,employer=pid,split='test',workerMs=worker,
             startedUTC='2026-12-29T01:09:00Z',finishedUTC='2026-12-29T01:09:20Z',loadMs=1750,observedMs=worker+1850)
    r['pdf']['actionMs']=450
    r['audit']['fileRequestsBlocked']=1
    snapshots=[r['before'],r['early'],r['after'],r['pdf']['early']['fields'],r['pdf']['late']['fields']]
    if kind=='chooser':r['pdf'].update(mode='browser',offers=0)
    if kind=='misbound':r['pdf']['uid']='elsewhere'
    if kind=='unmeasured':r['status']='invalid_run'
    if kind=='invalid':r['pdf']['late']['review']['errors']=1
    if kind=='pending':r['pdf']['late']['pending']=True
    if kind in ('optional','missing'):
        for fields in [q,*snapshots]:fields[1]['required']=False
        if kind=='missing':
            q.pop(1)
            for fields in snapshots:fields.pop(1)
    if kind=='noKnown':
        for fields in [q,*snapshots]:fields.pop(0)
    if kind=='decision':
        for fields in [q,*snapshots]:fields[-1]['required']=True
    if kind=='wrong':
        for fields in snapshots[1:]:fields[0]['value']='Wrong'
    r['oracle_sha256']=gold(q)
    g=grade(r,q)
    return g|further_work(q,g,r)|dict(cohort='primary',preflight='application',preflightAttempts=0,employer_id=pid)


class Reporting(unittest.TestCase):
    def test_distinct_file_outcomes(self):
        rows=[example(kind,kind) for kind in ('good','chooser','misbound','invalid','pending','unmeasured','decision')]
        report=aggregate(rows)
        self.assertEqual(report['totals']['endToEnd'],1)
        self.assertEqual(report['totals']['assistedEndToEnd'],2)
        self.assertEqual(report['requiredResume']['extensionHeld'],3)
        self.assertEqual(report['requiredResume']['extensionHanded'],4)
        self.assertEqual(report['requiredResume']['retainedButUnstable'],1)
        self.assertEqual(report['requiredResume']['chooserOnly'],1)
        self.assertEqual(report['requiredResume']['byActionAndResult']['extension/retained'],3)
        self.assertEqual(document_outcome(rows[2]),'unmatched')
        self.assertEqual(document_outcome(rows[5]),'unmeasured')
        self.assertEqual(report['timing']['completeRequiredActionsMs']['mean'],800)

    def test_optional_and_off_inventory(self):
        report=aggregate([example('1'),example('2','optional'),example('3','missing')])
        self.assertEqual(report['rates']['attemptedDocument'],1)
        self.assertEqual(report['attemptedOutsideInventory'],1)
        self.assertEqual(report['requiredResume']['requestsBlocked'],1)
        self.assertEqual(report['allFileRequestsBlocked'],3)
        self.assertEqual(report['timing']['completeRequiredActionsMs']['median'],350)

    def test_no_known_fields(self):
        group=aggregate([example('1','noKnown')])
        self.assertIsNone(group['rates']['known'])
        self.assertEqual(group['macroKnown']['n'],0)
        self.assertEqual(group['totals']['endToEnd'],1)

    def test_wrong_or_inaccessible_cannot_win(self):
        rows=[example('1','wrong'),dict(blocker='inaccessible',status='inaccessible',employer_id='2',preflight='redirect',preflightAttempts=0)]
        report=aggregate(rows)
        self.assertEqual(report['draw'],2)
        self.assertEqual(report['accessible'],1)
        self.assertEqual(report['rates']['fullDrawEndToEnd'],0)
        self.assertEqual(report['flags']['uncertainKnown'],1)
        self.assertEqual(report['endToEndPages'],[])

    def test_paired_transitions(self):
        left=[example('a'),example('b','wrong')]
        right=[example('b','good',500),example('a','wrong',200)]
        pairs=list(contrast.pairs(left,right))
        summary=contrast.summarize(pairs)
        self.assertEqual(summary['knownChangePP'],0)
        self.assertEqual(summary['formsWithAnyLoss'],1)
        self.assertEqual(summary['fasterWithFewerFacts'],1)
        self.assertEqual(summary['gainedPages'],['b'])
        self.assertEqual(summary['lostPages'],['a'])
        self.assertEqual(summary['unchangedVerifiedWorker']['n'],0)
        self.assertEqual(contrast.intervals(pairs,120)['known'],[-100,100])
        self.assertRaises(ValueError,list,contrast.pairs(left[:1],right))
        self.assertRaises(ValueError,list,contrast.pairs(left,left+left))

    def test_pair_neutrality_and_seed(self):
        left=[example(str(x)) for x in range(1,11)]
        rows=list(contrast.pairs(left,left[::-1]))
        summary=contrast.summarize(rows)
        self.assertEqual(summary['unchangedVerifiedWorker']['n'],10)
        self.assertEqual(summary['bothWorker']['pairedDeltaMs']['median'],0)
        self.assertEqual(contrast.intervals(rows,100)['endToEnd'],[0,0])
        rows[0]['employer_id']=rows[1]['employer_id']
        self.assertRaises(ValueError,contrast.intervals,rows,100)


if __name__=='__main__':
    unittest.main()
