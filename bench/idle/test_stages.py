"""Guard counters bracket observations even with missing or reset data."""
import unittest
from bench.idle.stages import project, summarize


def example(status='ran', started=True, **audit):
    base=dict(sealed=True,initialSubmitEvents=0)
    return dict(page_id='test',site='fixture',status=status,started=started,audit=base|audit)


class Stages(unittest.TestCase):
    def test_missing(self):
        sample=project(example('guard_failure',False))
        self.assertEqual(sample['classification'],'guardOrPageChangeBeforeStart')
        self.assertIsNone(sample['readings']['final'])
        self.assertEqual(summarize([sample])['missingFinal'],1)
        unloaded=project(example('http_error',False,sealed=False))
        self.assertIsNone(unloaded['readings']['beforeWorker'])
        self.assertEqual(unloaded['classification'],'noFinalReading')

    def test_startup(self):
        sample=project(example('guard_failure',False,initialSubmitEvents=1))
        self.assertEqual(sample['firstPositive'],'beforeWorker')
        self.assertEqual(sample['classification'],'positiveBeforeStart')
        with self.assertRaises(ValueError):
            project(example(initialSubmitEvents=1))

    def test_cumulative(self):
        row=example('invalid_run',attempts=1,eventTypes=['submit'])
        row['earlyReview']=row['afterReview']=dict(submitEvents=1)
        sample=project(row)
        self.assertEqual(sample['firstPositive'],'firstReview')
        self.assertEqual(summarize([sample])['totalFromKnownFinalCounters'],1)
        self.assertTrue(sample['kindCountMatches'])
        self.assertFalse(sample['filePhase'])

    def test_document(self):
        row=example('invalid_run',attempts=2,eventTypes=['click','requestSubmit'])
        row['pdf']=dict(early=dict(review=dict(submitEvents=0)),
                        late=dict(review=dict(submitEvents=2)))
        sample=project(row)
        self.assertEqual(sample['firstPositive'],'fileSecondReview')
        self.assertTrue(sample['filePhase'])

    def test_reset(self):
        row=example('invalid_run',attempts=0,eventTypes=['submit'])
        row['afterReview']=dict(submitEvents=1)
        sample=project(row)
        self.assertFalse(sample['ordered'])
        self.assertFalse(sample['kindCountMatches'])
        self.assertEqual(sample['firstPositive'],'secondReview')

    def test_no_extraneous_text_or_bad_counts(self):
        for attempt in (True,-1,1.4,'0'):
            with self.assertRaises(ValueError):
                project(example(attempts=attempt))
        with self.assertRaises(ValueError):
            project(example(eventTypes=['unrecognized event text']))


if __name__=='__main__':
    unittest.main()
