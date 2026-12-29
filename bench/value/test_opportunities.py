"""Synthetic inventory checks. These never open a recorded application."""
import unittest
from .opportunities import aggregate, classify


def example(*prompts,missed=(),resume=None):
    row=dict(page_id='example',site='Example',cohort='primary',split='test',issues=[],
             requiredGaps=[],mandatoryBeyondProfile=[])
    for i,key in enumerate(missed):
        gap=dict(uid='k'+str(i),category='known',key=key,status='blank',required=True)
        row['issues'].append(gap)
        row['requiredGaps'].append(gap)
    for i,(category,topic) in enumerate(prompts):
        identity='p'+str(i)
        row['requiredGaps'].append(dict(uid=identity,category=category))
        row['mandatoryBeyondProfile'].append(dict(uid=identity,topic=topic,panel=topic,category=category))
    if resume:
        row['requiredGaps'].append(dict(uid='cv',category='file',fileKind='resume'))
    baseline=not (prompts or missed)
    row['totals']=dict(measured=1,required=1+len(row['requiredGaps']),needsResume=int(bool(resume)),
        requiredKnown=1+len(missed),requiredCorrect=1,postStable=int(resume in ('held','chooser')),
        productHeldRequired=int(resume in ('held','unstable')),assumingResume=int(baseline),
        endToEnd=int(baseline and resume in ('held',None)))
    return row


class Opportunities(unittest.TestCase):
    def test_no_file_and_proven_file(self):
        self.assertEqual(classify(example())['status'],'complete')
        self.assertEqual(classify(example(resume='held'))['status'],'complete')

    def test_unproven_pdf(self):
        for mode in ('chooser','offered','unstable'):
            with self.subTest(mode=mode):
                r=classify(example(resume=mode))
                self.assertEqual(r['status'],'visibleGaps')
                self.assertEqual(r['total'],1)
                self.assertEqual(aggregate([r])['inventorySensitivity']['resumeAlwaysWorks'],1)

    def test_two_identical_prompts(self):
        r=classify(example(('review','consent'),('review','consent')))
        self.assertEqual(r['total'],2)
        summary=aggregate([r])
        self.assertEqual(summary['topics'],[dict(key='consent',onlyBarrierForms=1,forms=1,fields=2)])
        self.assertEqual(summary['onlyUnansweredReview']['cumulative']['1'],0)
        self.assertEqual(summary['onlyUnansweredReview']['cumulative']['2'],1)

    def test_intersection(self):
        rows=[example(missed=('phone',)),example(resume='unstable'),
              example(missed=('school',),resume='offered'),example(('essay','writing')),
              example(('review','logistics')),example(('file','materials')),example()]
        d=aggregate([classify(r) for r in rows])
        self.assertEqual(d['inventorySensitivity'],dict(resumeAlwaysWorks=2,allBlankFactsResolved=2,
            both=4,onlyEssayDraftsAdded=2,otherQuestionsAnswered=2))
        self.assertEqual(d['cumulativeClearIncludingComplete']['1'],6)
        self.assertEqual(d['combinations']['known+resume'],1)
        self.assertEqual(d['fieldFamilies'][0]['key'],'phone')

    def test_nonrequired_alerts_block(self):
        for status in ('unstable','unexpected','unplanned_control','missing_control','incorrect_or_unverified'):
            row=example(missed=('school',))
            row['issues'].append(dict(status=status,required=False))
            self.assertEqual(classify(row)['status'],'checkForm')
        row=example(missed=('school',))
        row['totals']['reviewBlocked']=1
        self.assertEqual(classify(row)['status'],'checkForm')

    def test_failed_or_missing_stays_in_denominator(self):
        missing=example()
        del missing['totals']
        missing['status']='inaccessible'
        failed=example(missed=('location',))
        failed['totals']['measured']=0
        d=aggregate([classify(r) for r in [missing,failed,example()]])
        self.assertEqual((d['accessible'],d['draw']),(2,3))
        self.assertEqual(d['cumulativeClearIncludingComplete']['10'],1)

    def test_inconsistent_scores_detected(self):
        row=example(('review','authorization'))
        row['totals']['endToEnd']=1
        with self.assertRaises(ValueError):
            classify(row)
        row['totals']['endToEnd']=0
        row['mandatoryBeyondProfile']=[]
        with self.assertRaises(ValueError):
            classify(row)


if __name__=='__main__':
    unittest.main()
