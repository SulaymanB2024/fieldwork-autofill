"""Counterexamples for the independent scale audit, using synthetic inputs only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench' / 'scale'))
import crosscheck as audit


def complete():
    """An authored score, not a snapshot from the production grader."""
    questions = [
        dict(uid='name', label='First name', key='firstName', expected='Morgan',
             category='known', required=True, type='text'),
        dict(uid='cv', label='Resume', key='file', category='file', fileKind='resume',
             required=True, type='file'),
        dict(uid='opt', label='Agree', key='review', category='review', required=False, type='checkbox'),
    ]
    before = [dict(q, value='', valid=True, selected='') for q in questions]
    after = deepcopy(before)
    after[0]['value'] = 'Morgan'
    attached = deepcopy(after)
    attached[1]['value'] = '<attached>'
    review = dict(invalid=0, errors=0, submitEvents=0, online=True)
    proof = dict(fields=attached, targetExact=True, fileNamed=True, connected=True, pending=False,
                 invalid=False, otherFile=False, events=[dict(target=True, exact=True)],
                 offline=True, review=dict(review, online=False), submitVisible=True)
    pdf = dict(mode='extension', targets=1, offers=1, uid='cv', actionMs=310,
               observedMs=2070, early=deepcopy(proof), late=proof)
    check = dict(attempts=0, sealed=True, samePage=True, initialSubmitEvents=0, eventTypes=[],
                 offline=True, fileResponses=0, city=[], education=[], allowedCities=0, allowedEducation=0)
    metadata = dict(page_id='synthetic', site='Ashby', employer='Example', split='dev',
                    status='ran', workerMs=620, observedMs=2380, loadMs=2000)
    url='https://jobs.ashbyhq.com/example/id/application'
    raw = dict(**metadata, before=before, early=deepcopy(after), after=after,
               earlyReview=deepcopy(review), afterReview=review, pdf=pdf, audit=check, domMs=1000,
               expectedUrl=url, resolved=url, started=True, http=200, submitVisible=True,
               finalSubmitVisible=True, startedUTC='2026-11-20T10:00:00+00:00', finishedUTC='2026-11-20T10:00:08+00:00',
               diagnostic=dict(engineMs=618, errors=0, blockedSubmission=False, cancelled=False))
    totals = dict(forms=1, known=1, review=1, file=1, required=2, requiredKnown=1,
                  correct=1, requiredCorrect=1, started=1, measured=1, allKnown=1,
                  requiredFacts=1, hasResume=1, needsResume=1, hasRequiredFile=1,
                  profileOnlyCeiling=1, assumingResume=1, offered=1, attemptedFile=1,
                  productHanded=1, productHeld=1, heldRequired=1, productHeldRequired=1,
                  postStable=1, endToEnd=1, assistedEndToEnd=1)
    scored = dict(**metadata, totals=totals, fileMode='extension', fileMs=310,
                  knownByField=[dict(uid='name', key='firstName', status='correct', required=True)],
                  requiredGaps=[dict(uid='cv', key='file', status='untouched', category='file',
                                     fileKind='resume', required=True)], issues=[])
    return raw, questions, scored


class IndependentChecks(unittest.TestCase):
    def test_positive_despite_worker_claims(self):
        trial, key, result = complete()
        trial['diagnostic']['claims'] = [['first name','firstName','review','blank']]
        counts, failures, alerts = audit.inspect_trial(trial, key, result)
        self.assertEqual((failures, alerts), ([], []))
        self.assertEqual(counts['strictBytesAndPickerEndToEnd'], 1)

    def test_inconsistent_snapshots_and_guards(self):
        changes = [
            lambda r:r['before'][0].update(value='Already answered'),
            lambda r:r['early'][0].update(value='Someone else'),
            lambda r:r['after'][0].update(value=''),
            lambda r:r['after'][0].update(valid=False),
            lambda r:r['after'][0].update(required=False),
            lambda r:r['after'][2].update(value=['Agreed']),
            lambda r:r['early'][2].update(value=['Agreed']),
            lambda r:r['after'].pop(1),
            lambda r:r['after'].append(dict(uid='extra',required=False,value='')),
            lambda r:r['earlyReview'].update(errors=1),
            lambda r:r.update(finalSubmitVisible=False),
            lambda r:r['audit'].update(eventTypes=['submit']),
            lambda r:r['audit'].update(samePage=False),
            lambda r:r['audit'].update(sealed=False),
            lambda r:r['audit'].update(attempts=1),
            lambda r:r['audit'].update(fileResponses=1),
            lambda r:r['audit'].update(offline=False),
            lambda r:r['pdf'].update(uid='opt'),
            lambda r:r['pdf'].update(error='TimeoutError'),
            lambda r:r['pdf']['early']['events'][0].update(target=False),
            lambda r:r['pdf']['late']['events'][0].update(exact=False),
            lambda r:r['pdf']['early'].update(pending=True),
            lambda r:r['pdf']['late'].update(invalid=True),
            lambda r:r['pdf']['early'].update(otherFile=True),
            lambda r:r['pdf']['late'].update(offline=False),
            lambda r:r['pdf']['early'].update(targetExact=False,fileNamed=False),
            lambda r:r['pdf']['late']['review'].update(submitEvents=1),
            lambda r:r['pdf']['late']['fields'][0].update(value='Wrong'),
            lambda r:r['pdf']['late']['fields'][2].update(value=['yes']),
            lambda r:r['pdf']['late']['fields'].pop(2),
            lambda r:r['pdf']['late']['fields'].append(dict(uid='new',required=True,value='')),
        ]
        for i, change in enumerate(changes):
            with self.subTest(change=i):
                trial, key, result = complete()
                change(trial)
                counts, failures, _ = audit.inspect_trial(trial, key, result)
                self.assertTrue(failures)
                self.assertEqual(counts['endToEnd'], 0)

    def test_forged_metadata(self):
        alterations=[
            lambda r,s:r.update(workerMs=3),
            lambda r,s:r.update(observedMs=2100),
            lambda r,s:r.update(finishedUTC='2026-11-20T10:00:05+00:00'),
            lambda r,s:r['pdf'].update(observedMs=600),
            lambda r,s:r['pdf'].update(offers=0),
            lambda r,s:r['pdf'].update(targets=2),
            lambda r,s:r['pdf']['early'].update(connected=False),
            lambda r,s:r['pdf']['late']['fields'][1].update(fileKind='other'),
            lambda r,s:r['audit'].update(allowedCities=9),
            lambda r,s:r['audit'].update(allowedCities=1,city=[dict(host='other.invalid',status=200)]),
            lambda r,s:s.update(knownByField=[]),
            lambda r,s:s.update(requiredGaps=[]),
            lambda r,s:s['knownByField'][0].update(status='blank'),
            lambda r,s:s['totals'].update(known=3),
            lambda r,s:s['totals'].update(endToEnd=0),
            lambda r,s:s.update(workerMs=300),
        ]
        for i, alter in enumerate(alterations):
            with self.subTest(index=i):
                trial, key, result = complete()
                alter(trial,result)
                self.assertTrue(audit.inspect_trial(trial,key,result)[1])

    def test_filename_replacement(self):
        trial, key, result = complete()
        for phase in ('early','late'):
            trial['pdf'][phase].update(targetExact=False,connected=False)
            trial['pdf'][phase]['fields'].pop(1)
        counts, failures, _ = audit.inspect_trial(trial,key,result)
        self.assertFalse(failures)
        self.assertEqual((counts['endToEnd'], counts['strictBytesEndToEnd']), (1, 0))
        self.assertEqual(counts['filenameEvidenceNeeded'], 1)

    def test_browser_has_no_product_credit(self):
        trial, key, result = complete()
        trial['pdf'].update(mode='browser',offers=0)
        counts, failures, _ = audit.inspect_trial(trial,key,result)
        self.assertTrue(failures)
        self.assertEqual((counts['assistedEndToEnd'], counts['endToEnd']), (1, 0))

    def test_picker_evidence(self):
        trial, key, result = complete()
        key[0].update(key='school',expected='Boston University',label='School',combo=True)
        for where in ('before','early','after'):
            trial[where][0].update(combo=True, label='School',
                                    value='' if where=='before' else 'Boston University')
        for phase in ('early','late'):
            trial['pdf'][phase]['fields'][0]=deepcopy(trial['after'][0])
        result['knownByField'][0]['key']='school'
        counts, failures, warnings = audit.inspect_trial(trial,key,result)
        self.assertFalse(failures)
        self.assertEqual(warnings[0]['check'],'text_only_picker_credit')
        self.assertEqual((counts['endToEnd'],counts['strictBytesAndPickerEndToEnd']),(1,0))
        key[0].update(key='city',expected='Boston')
        for snap in ('early','after'):
            trial[snap][0].update(value='Boston, MA',selected='Boston, UK')
        trial['audit']['cityEvents']=[['click','Boston, MA']]
        _, problems, _=audit.inspect_trial(trial,key,result)
        self.assertIn('conflicting_selected_city',{x['check'] for x in problems})

    def test_value_checks(self):
        field = dict(valid=True, value='Boston, Massachusetts', combo=True)
        city = dict(key='city',expected='Boston')
        self.assertFalse(audit.match(city,field,[]))
        self.assertTrue(audit.match(city,field,[('click','Boston, MA, USA')]))
        self.assertFalse(audit.match(city,field,[('click','Boston, UK')]))
        self.assertFalse(audit.match(dict(key='state',expected='Massachusetts'),
                                     dict(valid=True,value=['ma','ca']),[]))
        self.assertTrue(audit.match(dict(key='gpa',expected='3.8'),dict(valid=True,value='3.5–4.0'),[]))
        self.assertFalse(audit.match(dict(key='expectedGraduation',expected='2028-05'),
                                     dict(valid=True,value='Bachelor of Science'),[]))

    def test_cohort_boundaries(self):
        draw = audit.read(audit.HERE/'sample.json')
        primary = [r for r in draw if r['cohort']=='primary']
        self.assertEqual(sum(audit.split(t)=='dev' for t in primary),64)
        held_out = next(t['page_id'] for t in primary if audit.split(t)=='test')
        with patch.object(audit,'check_release',side_effect=AssertionError('results opened')):
            with self.assertRaisesRegex(ValueError,'Held-out'):
                audit.verify('0.2.4',[dict(page_id=held_out)],development_only=True)
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            audit.verify('0.2.4',[dict(page_id='x')]*2,development_only=True)
        with self.assertRaisesRegex(ValueError,'Bad version'):
            audit.verify('../x',[])

    def test_timing(self):
        self.assertEqual(audit.distribution([]),dict(n=0,median=None,p95=None))
        self.assertEqual(audit.distribution(range(1,21)),dict(n=20,median=10.5,p95=19))


if __name__=='__main__':
    unittest.main(verbosity=2)
