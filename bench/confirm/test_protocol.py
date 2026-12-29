"""Run the confirmation pipeline with synthetic openings and traces, without a browser."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import precheck as p
import pairs
import results
import ui
import adjudicate
import attempts
from bench.panel_time.test_analysis import _fixture,QUESTIONS

OLD,NEW=VERSIONS='0.2.4','0.9.9'
QUESTIONS=[q|dict(label=q['key'],combo=False,id=q['uid']) for q in QUESTIONS]


def opening(i,market='internship',site='Ashby'):
    return dict(page_id='fake'+str(i),employer_id='g'+str(i),employer='Sample',site=site,wave=1,cohort='primary',
                market=market,status='application',url='https://jobs.ashbyhq.com/fictitious/'+str(i),
                fields=[dict(uid=q['uid'],type=q['type'],required=q['required'],label=q['label'],
                             id=q['id'],value='',selected='',valid=True,combo=False) for q in QUESTIONS],
                resolved='https://example.invalid/form')


def mock_trial(row,meta,n):
    t=_fixture(meta['version'],n,QUESTIONS)|meta
    for stage in ('before','early','after'):
        for observed,blank in zip(t[stage],QUESTIONS,strict=True):
            observed['label']=blank['label']
            observed['combo']=False
    if meta['phase']=='cold':
        t.update(expectedUrl=t['resolved'],workerMs=200,observedMs=2050,loadMs=300,domMs=100,http=200,
                 submitVisible=True,diagnostic=dict(errors=0,cancelled=False,blockedSubmission=False,engineMs=165))
        for k in ('machineMs','scanMs','panelActionMs','scanWithDriverMs','clickToResultMs','renderedResult'):
            del t[k]
    else:
        t['conclusion']=dict(rendered=True,settled=True,cancelled=False,interrupted=False,
                             submissionBlocked=False,errors=0)
    return t


def write(path,o):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(o))


class Schedule(unittest.TestCase):
    def test_interrupted_visits_never_get_a_second_start(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            path=root/'cold/v1/one.json'
            ident=dict(page_id='one',version='v1')
            with attempts.exclusive(root):
                with self.assertRaises(FileExistsError),attempts.exclusive(root):
                    self.fail()
                start,active=attempts.reserve(path,ident)
                self.assertTrue(active)
            with attempts.exclusive(root):
                self.assertEqual(attempts.reserve(path,ident),(start,False))
                with self.assertRaises(ValueError):
                    attempts.reserve(path,ident|dict(version='v2'))
                with self.assertRaises(ValueError):
                    attempts.inventory(root,set())
                row=ident|dict(startedUTC=start,finishedUTC=p.cold.utc(),status='error',error='Interrupted')
                p.write(path,row)
                attempts.check(path,ident,row)
                attempts.inventory(root,{path})
                with self.assertRaises(FileExistsError):
                    attempts.reserve(path,ident)
                with self.assertRaises(ValueError):
                    attempts.check(path,ident,row|dict(finishedUTC='2020-01-01T00:00:00+00:00'))
                with self.assertRaises(ValueError):
                    attempts.check(path,ident,row|dict(finishedUTC='9999-12-31'))
            self.assertFalse(p.access.eligible(dict(status='interrupted',fields=[])))

    def test_review_without_listing_or_profile_identifiers(self):
        job=opening('secret')
        job['fields'][0].update(value=p.answers.VALUES['firstName'])
        job['fields'][1].update(label='Last name at Sample (https://example.invalid/listing)')
        job['fields'][2].update(choices=['New Person','Yes'])
        items,_=adjudicate.tasks([job])
        public=json.dumps(items)
        for secret in ['secret','New Person','Sample','example.invalid',p.answers.VALUES['firstName']]:
            self.assertNotIn(secret,public)
        assigned={k:'preserve/firstName' if q['preset'] else 'review' for k,q in items.items()}
        review=adjudicate.materialize([job],assigned)
        self.assertEqual(review['requiredDefaults'][job['page_id']],{'a':'firstName'})
        with self.assertRaises(ValueError):
            adjudicate.materialize([job],{})
        with self.assertRaises(ValueError):
            adjudicate.materialize([job],dict.fromkeys(items,'preserve'))

    def test_platform_balance_and_closure(self):
        groups=[opening(i,'graduate') for i in range(133)]
        rare=opening('rare','graduate','Lever')
        gone=opening('inaccessible','graduate','Greenhouse')|dict(status='sign_in')
        sample=groups+[rare,gone,opening('x')]
        selected=p.ui_sample(sample)
        self.assertEqual(len(selected),61)
        self.assertEqual(selected,p.ui_sample(sample[::-1]))
        self.assertIn(rare,selected)
        self.assertNotIn(gone,selected)
        order=p.schedule(selected,NEW,'panel')
        first=[order[r['page_id']][0] for r in selected if r in groups]
        self.assertLessEqual(abs(first.count(OLD)-first.count(NEW)),1)
        for t in [sample+[sample[0]],[gone|dict(url='https://example.invalid/')]]:
            with self.assertRaises(ValueError):
                p.schedule(t,NEW,'cold')

    def test_mismatch_and_safety(self):
        r=_fixture(OLD)|dict(expectedUrl='https://example.invalid/form')
        meta=dict(page_id='fake')
        self.assertEqual(pairs.verify(r,meta,''),r['finishedUTC'])
        for mutation in [dict(page_id='oops'),dict(audit={}),dict(expectedUrl='https://example.invalid/changed'),
                         dict(finishedUTC=''),dict(audit=r['audit']|dict(fileResponses=1)),
                         dict(pdf=dict(mode='extension'))]:
            with self.assertRaises(ValueError):
                pairs.verify(r|mutation,meta,'')
        with self.assertRaises(ValueError):
            pairs.verify(r,meta,r['finishedUTC'])
        self.assertTrue(pairs.limited(dict(audit={'education':[{'status':429}]})))

    def test_empty_comparison(self):
        data=results.market([opening(4)|dict(status='sign_in')],{},VERSIONS)
        self.assertEqual(data['comparison']['accessible'],0)
        self.assertIsNone(data['comparison']['changeCi95PP'])
        empty=ui.clocks(ui.isolated(ui.ANALYZER,VERSIONS),[],5)
        self.assertEqual(empty['scheduled']['matched']['n'],0)
        self.assertFalse(empty['scanMs'])

    def test_every_control_reviewed(self):
        job=opening('blank')
        job['fields'][0].update(value=QUESTIONS[0]['expected'])
        pid=job['page_id']
        review=dict(answers={pid:{'a':'preserve','b':'lastName','c':'review'}},
                    requiredDefaults={pid:{'a':'review'}})
        keys,approved=p.adjudicated([job],review)
        self.assertEqual(approved,{pid:{}})
        self.assertEqual(len(keys[pid]),3)
        review['requiredDefaults'][pid].clear()
        with self.assertRaises(ValueError):
            p.adjudicated([job],review)
        review['requiredDefaults'][pid]['a']='firstName'
        job['fields'][0]['value']=p.answers.VALUES['firstName']
        self.assertEqual(p.adjudicated([job],review)[1][pid]['a'],p.answers.VALUES['firstName'])
        del review['answers'][pid]['c']
        with self.assertRaises(ValueError):
            p.adjudicated([job],review)

    def test_impossible_clocks_and_partial_review(self):
        analyzer=ui.isolated(ui.ANALYZER,VERSIONS)
        for change in (
                lambda t:t.update(observedMs=t['clickToResultMs']),
                lambda t:t.update(scanMs=10000),
                lambda t:t.update(finishedUTC=t['startedUTC']),
                lambda t:t['afterReview'].update(online=False),
                lambda t:t['earlyReview'].update(submitEvents=1),
                lambda t:t['conclusion'].update(cancelled=True)):
            row=mock_trial(None,dict(version=NEW,phase='panel'),1)
            ui.validate_clocks(analyzer,row)
            change(row)
            with self.assertRaises(ValueError):
                ui.validate_clocks(analyzer,row)


class Exercise(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=self.root=Path(tmp.name)
        for m in (pairs,results,ui,p):
            for attr,target in dict(OUT=root,RAW=root/'blank',TRIALS=root/'trials',PANEL=root/'panel',
                        CLOSED=root/'sealed',REGISTRATION=root/'plan',DEST=root/'cold.json').items():
                if hasattr(m,attr):
                    self.enterContext(patch.object(m,attr,target))
        rows=self.rows=[opening(i,m) for i,m in enumerate(p.MARKETS)]
        rows.append(opening('x')|dict(status='expired'))
        keys=self.keys={r['page_id']:QUESTIONS for r in rows[:3]}
        plan=self.plan=dict(candidate=NEW,method='synthetic',
                            timing={},archives=dict.fromkeys(VERSIONS,'test'))
        write(root/'plan',plan)
        write(root/'sealed',dict(sealedUTC='2025-12-31',uiOrder=p.schedule(p.ui_sample(rows),NEW,'panel'),
              coldOrder=p.schedule(rows[:3],NEW,'cold'),approvedDefaults={k:{} for k in keys}))
        for mod in (ui,results):
            self.enterContext(patch.object(mod,'registered',return_value=plan))
            self.enterContext(patch.object(mod,'seal',return_value=(rows,keys)))
        n=0
        for mode in ('cold','panel'):
            for r,v,path,meta in pairs.visits(plan,rows,keys,mode):
                n+=1
                trial=mock_trial(r,meta,n)
                write(attempts.marker(path),dict(identity=attempts.signature(meta),startedUTC=trial['startedUTC']))
                write(path,trial)

    def change(self,market,mode,transform):
        path=pairs.filename(self.rows[market],NEW,mode)
        value=p.read(path)
        transform(value)
        write(path,value)

    def test_reports(self):
        results.run(False)
        results.run(True)
        cold=p.read(self.root/'cold.json')['markets']
        self.assertEqual(cold['internship']['comparison']['draw'],2)
        for name in p.MARKETS:
            c=cold[name]['versions'][NEW]
            self.assertEqual(c['totals']['endToEnd'],1)
            self.assertEqual(c['independentTotals']['correct'],2)
            self.assertEqual(c['strict']['totals']['auditedEndToEnd'],1)
            self.assertEqual(c['strict']['totals']['correct'],2)
        ui.analyze(False)
        ui.analyze(True)
        timings=p.read(self.root/'timing.json')['markets']
        costs=p.read(self.root/'student-time.json')['markets']
        self.assertEqual(timings['graduate']['scheduled']['sameInputOutputNoNewErrors']['n'],1)
        self.assertEqual(timings['graduate']['scheduled']['strictSameOutput']['n'],1)
        self.assertEqual(costs['internship']['withFiles']['fullDraw'][NEW]['forms'],2)
        self.assertEqual(costs['returning']['panelMatched'][OLD]['forms'],1)

    def test_do_not_reward_changed_or_partial_outputs(self):
        def change(t):
            for stage in ('early','after'):
                t[stage][0]['value']=''
        self.change(0,'cold',change)
        self.change(0,'panel',change)
        self.change(1,'panel',lambda t:t['before'][0].update(valid=False))
        self.change(2,'panel',lambda t:t.update(status='invalid_run'))
        results.run(False)
        ui.analyze(False)
        info=p.read(self.root/'timing.json')['markets']
        self.assertEqual(info['internship']['scheduled']['tradeoffs']['fasterWithLoss'],1)
        for m in info.values():
            self.assertEqual(m['scheduled']['sameInputOutputNoNewErrors']['n'],0)
        cold=p.read(self.root/'cold.json')['markets']
        self.assertEqual(cold['internship']['comparison']['metrics']['endToEnd']['lost'],1)
        time=p.read(self.root/'student-time.json')['markets']['returning']
        self.assertIsNone(time['panelMatched'])
        self.assertEqual(time['excludedFromMatched'],['fake2'])

    def test_failed_starts_count_against_accuracy(self):
        def abort(raw):
            keep={k:v for k,v in raw.items() if k in ('page_id','site','employer','market','version','phase',
                'archive','split','startedUTC','finishedUTC','expectedUrl','oracle_sha256','sealed_sha256','plan_sha256')}
            raw.clear()
            raw.update(**keep,status='error')
        self.change(0,'cold',abort)
        self.change(0,'panel',abort)
        results.run(False)
        ui.analyze(False)
        time=p.read(self.root/'student-time.json')['markets']['internship']
        self.assertIsNone(time['withFiles'])
        self.assertEqual(time['missingPreviewPlatforms'],['Ashby'])
        t=p.read(self.root/'cold.json')['markets']['internship']['versions'][NEW]['totals']
        self.assertEqual((t['known'],t['correct'],t['measured']),(2,0,0))

    def test_wrong_source_and_extra_run(self):
        path=self.root/'trials/unexpected.json'
        write(path,{})
        with self.assertRaises(ValueError):
            results.cold_result()
        path.unlink()
        self.change(0,'cold',lambda t:t.update(archive='other'))
        with self.assertRaises(ValueError):
            results.cold_result()

    def test_no_missing_or_duplicate_visits(self):
        path=pairs.filename(self.rows[1],NEW)
        start=attempts.marker(path)
        stamp=p.read(start)
        start.unlink()
        with self.assertRaises(FileNotFoundError):
            results.cold_result()
        write(start,stamp|dict(identity='other'))
        with self.assertRaises(ValueError):
            results.cold_result()
        write(start,stamp)
        write(start.with_name('extra.start'),stamp)
        with self.assertRaises(ValueError):
            results.cold_result()

    def test_incomplete_audit(self):
        self.change(0,'cold',lambda t:t['audit'].update(eventTypes=['attempt']))
        with self.assertRaises(ValueError):
            results.cold_result()

    def test_same_control_different_question_and_browser(self):
        self.change(0,'panel',lambda t:t['before'][0].update(label='Wrong question'))
        results.run(False)
        ui.analyze(False)
        timings=p.read(self.root/'timing.json')['markets']['internship']['scheduled']
        self.assertEqual(timings['sameInputOutputNoNewErrors']['n'],0)
        self.assertEqual(timings['identity'][NEW]['totals']['auditedEndToEnd'],0)
        self.change(1,'panel',lambda t:t.update(browser='changed'))
        with self.assertRaises(ValueError):
            ui.analyze(True)


if __name__=='__main__':
    unittest.main()
