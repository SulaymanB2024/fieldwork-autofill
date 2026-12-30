"""Three observations can distinguish a recovery from a net gain."""
from copy import deepcopy
import unittest
from .trajectories import group, match, VERSIONS


def example(status='correct',extra=False,*,key='location',identifier='p'):
    measured=status!='unobserved'
    success=status=='correct'
    fields=[dict(key=key,status=status,required=True,uid='k')]
    if extra:
        fields.append(dict(key='city',required=False,uid='opt',status=status))
    totals=dict(known=len(fields),requiredKnown=1)
    if measured:
        totals['measured']=1
    if success:
        totals.update(correct=len(fields),requiredCorrect=1,endToEnd=1,assumingResume=1,requiredFacts=1,allKnown=1)
    return dict(page_id=identifier,site='test',employer_id='employer',cohort='primary',
                split='test',preflight='application',totals=totals,knownByField=fields,
                status='ran' if measured else 'guard_failure')


def summarize(*rows):
    return group(list(match([[r] for r in rows])),VERSIONS)


class Trajectories(unittest.TestCase):
    def test_recovery(self):
        x=summarize(example(extra=True),example('blank',True),example(extra=True))
        self.assertEqual(x['full']['forms']['endToEnd'],{'101':1})
        self.assertEqual(x['full']['facts'],{'101':2})
        self.assertEqual(x['full']['requiredFacts'],{'101':1})
        self.assertEqual(x['measuredEveryTime'],x['full'])
        a,b,c=x['changes'].values()
        self.assertEqual(a['completedTransitions']['lost'],{'oneChangedRequiredFact/location':1})
        self.assertEqual(b['completedTransitions'],{'gained':{},'lost':{}})
        self.assertEqual(c['facts']['bothMeasured'],dict(gained=2,lost=0))

    def test_unobserved(self):
        x=summarize(example('unobserved'),example(),example('blank'))
        self.assertEqual(x['measured'],{'011':1})
        self.assertEqual(x['measuredEveryTime']['openings'],0)
        self.assertEqual(x['full']['facts'],{'010':1})
        a,b,c=x['changes'].values()
        self.assertEqual(a['completedTransitions']['gained'],{'incompleteReadback':1})
        self.assertEqual(a['facts']['incompleteReadback']['gained'],1)
        self.assertEqual(c['facts']['bothMeasured']['lost'],1)

    def test_all_eight_histories_and_reordered_rows(self):
        data=[[] for _ in VERSIONS]
        words={format(i,'03b'):1 for i in range(8)}
        for key in words:
            for i,value in enumerate(key):
                data[i].append(example('correct' if value=='1' else 'blank',identifier=key))
        data[1].reverse()
        x=group(list(match(data)),VERSIONS)
        self.assertEqual(x['employers'],1)
        self.assertEqual(x['full']['facts'],words)
        self.assertEqual(x['full']['forms']['endToEnd'],words)
        for transition in x['changes'].values():
            self.assertEqual(transition['required'],dict(gained=2,lost=2))

    def test_denominators(self):
        r=example()
        del r['totals']
        r['status']='inaccessible'
        counts=summarize(r,r,r)
        self.assertEqual((counts['draw'],counts['accessible'],counts['accessFailures']),(1,0,1))
        with self.assertRaisesRegex(ValueError,'Changed access'):
            summarize(r,r,example())

    def test_tampering(self):
        for target,mutate in [
            ('metadata',lambda r:r.update(site='unexpected')),
            ('Question drift',lambda r:r['knownByField'][0].update(key='email')),
            ('Duplicated or missing',lambda r:r['knownByField'].append(deepcopy(r['knownByField'][0]))),
            ('fact total',lambda r:r['totals'].update(correct=0)),
            ('Unmeasured',lambda r:r['totals'].update(measured=0)),
        ]:
            row=example()
            mutate(row)
            with self.assertRaisesRegex(ValueError,target):
                summarize(example(),row,example())
        with self.assertRaisesRegex(ValueError,'Duplicated opening'):
            list(match([[example(),example()],[example()]]))
        with self.assertRaisesRegex(ValueError,'Inventory drift'):
            list(match([[example()],[example(identifier='elsewhere')]]))
