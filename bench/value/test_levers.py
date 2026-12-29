"""Signed cost sensitivities built solely from authored inputs."""
import unittest

from .levers import added_facts, changes, open_facts, summarize, MECHANICS


class TestLevers(unittest.TestCase):
    def clock(self,worker=1200,shared=300,file=400):
        return dict(times=dict(observedWorkerMs=worker,observedFileMs=file,
                               scanMs=360,workerMs=worker if worker is not None else 33000,
                               fileMs=file if file is not None else 13000),
                    panelClicks=2,counts=dict(outputs=2),
                    scenarios=dict(fast=dict(reviewMs=1200,repairMs=3500,
                        panelInputMs=3000,sharedMenuMs=shared,netMs=225,
                        sensitivity=dict(combinedIfAvailable=1225))))

    def test_clocks(self):
        self.assertEqual(changes(self.clock(),'fast'),dict(workerQuarter=300,workerHalf=600,
            workerLimit=900,scanHalf=180,fileHalf=200,review100=200,oneClick=1000,combineFile=1000,
            removeRepair=3500))

    def test_shared_picker_lower_bound(self):
        for key in ('workerQuarter','workerHalf','workerLimit'):
            self.assertEqual(changes(self.clock(worker=380),'fast')[key],80)
        with self.assertRaises(ValueError):
            changes(self.clock(worker=100),'fast')

    def test_no_bonus_for_missing_clocks(self):
        d=changes(self.clock(worker=None,shared=0,file=None),'fast')
        self.assertTrue(all(d[k]==0 for k in ('workerLimit','fileHalf','workerHalf','workerQuarter')))

    def test_shared_contact_and_additional_review(self):
        fields=[dict(uid=k,key=k,type='text',expected='Example') for k in ('firstName','lastName')]
        c=dict(chooser=0)
        one=added_facts(fields,set(),{'firstName'},c,'fast')
        both=added_facts(fields,set(),{'firstName','lastName'},c,'fast')
        # Remaining contact still needs the grouped browser suggestion.
        self.assertEqual(one,-600)
        self.assertEqual(both,(2*150+1000)-1200)
        self.assertNotEqual(one*2,both)
        self.assertEqual(added_facts(fields,set(),{'firstName','lastName'},c,'power'),-600)
        with self.assertRaises(ValueError):
            added_facts(fields,{'lastName'},{'lastName'},c,'fast')

    def test_blank_at_every_read(self):
        f=dict(uid='a',type='text',key='firstName',expected='Example',required=True)
        field=dict(uid='a',type='text',required=True,value='',selected='')
        graded=dict(totals=dict(measured=True),knownByField=[dict(uid='a',status='blank',required=True)])
        observation=dict(early=[field],after=[field])
        def eligible(r,file=True):
            return open_facts(r,graded,[f],dict(fileAttempt=file))
        self.assertEqual(eligible(observation,False),[f])
        self.assertEqual(eligible(observation),[])
        pdf=dict(early=dict(fields=[field]),late=dict(fields=[field]))
        self.assertEqual(eligible(observation|dict(pdf=pdf)),[f])
        for change in [dict(value='Other'),dict(selected='Other'),dict(combo=True),
                       dict(locked=True),dict(required=False),dict(type='email')]:
            altered=pdf|dict(late=dict(fields=[field|change]))
            self.assertEqual(eligible(observation|dict(pdf=altered)),[])
        graded['totals']['measured']=False
        self.assertEqual(eligible(observation,False),[])

    def test_full_denominator_and_signs(self):
        def case(net,extra):
            sample=dict(netMs=net,gainMs=dict.fromkeys(MECHANICS,extra),byMissingFact={})
            return dict(accessible=True,started=True,measured=True,eligible={},
                        strategy=dict.fromkeys(('ordinary','fast','power'),sample))
        out=summarize([dict(accessible=False),case(10,-15),case(-15,15),case(-10,40)])
        self.assertEqual((out['draw'],out['accessible']),(4,3))
        s=out['strategy']['power']['models']['blankRequired']
        self.assertEqual((s['afterPositive'],s['afterLoss']),(1,1))
        self.assertEqual((s['increased'],s['decreased']),(2,1))
        self.assertEqual(s['totalAdditionalMs'],40)


if __name__=='__main__':
    unittest.main()
