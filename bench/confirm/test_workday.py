"""Only synthetic data, no browser launches. Exercise the real frozen scoring functions."""

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import AsyncMock, patch
from zipfile import ZipFile

if __package__:
    from . import workday as w
else:
    import workday as w

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('FIELDWORK_BENCH_SOURCE', HERE.parents[1]))
NEW = '0.3.1'
HOST = 'fixture.wd0.myworkdayjobs.com'
URL = 'https://' + HOST + '/board/job/office/Role_ID'
ENTRY = URL + '/apply/applyManually'
PERSON = dict(firstName='Example', lastName='Tester', address='Example Way', city='Testville',
              postalCode='00001', email='fixture@example.invalid', state='MA', phone='0000000000')
SURFACE = dict(headings=['My Information'], summary='Current step 1 of 5 My Information',
               controls=[dict(tag='text', label='First Name *', name='first')], buttons=[])
ZERO = datetime(2025, 1, 1, tzinfo=timezone.utc)


def at(n):
    return (ZERO + timedelta(seconds=n)).isoformat(timespec='microseconds')


def fixture(root):
    for name in ('workday/discover.py', 'workday/guest.py', 'scale/workday_fields.py', 'live/guard.js'):
        target = root / 'bench' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE / 'bench' / name, target)
    base = root / 'bench/confirm'
    base.mkdir()
    shutil.copyfile(HERE / 'workday.py', base / 'workday.py')
    w.write(root / 'bench/fresh/profile.json', PERSON)
    rows = [dict(page_id=f'SWC{i:03}', board=f'fixture{i}', employer_id=f'T{i}', listing_id=f'F{i}',
                 market='access', cohort='access', wave=1, site='Workday',
                 url=URL.replace('fixture.',f'fixture{i}.')) for i in range(1,w.N+1)]
    w.write(base / 'access.json', rows)
    files = {}
    for name in ('extra.py', 'sources.json', 'sample.json'):
        w.write(base / name, {})
        files['bench/confirm/' + name] = w.digest(base / name)
    w.write(base / 'supplement.json', dict(samples={'access.json':w.digest(base / 'access.json')},
            counts=dict(selected=dict(access=dict(Workday=w.N))), inputs=files))
    (root / 'versions').mkdir()
    for version in (w.OLD, NEW):
        with ZipFile(root / 'versions' / (version+'.zip'), 'w') as z:
            z.writestr('extension/manifest.json', json.dumps({'version':version}))
            z.writestr('extension/fixture.js', '// synthetic build')
    proof = root / 'results/release_qa' / NEW
    w.write(proof / 'test.json', {'ok':True})
    w.write(proof / 'lock.json', dict(sources=w.package(root, NEW)['source'],
                                      reports={'test.json':w.digest(proof / 'test.json')}))
    return rows


class Study(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        env = patch.multiple(w, ROOT=root, OUT=root/'results/confirm/workday')
        env.start()
        self.addCleanup(env.stop)
        self.rows = fixture(root)
        self.plan = dict(study=w.enrollment(NEW), registeredUTC=at(0))
        w.write(w.OUT / 'plan.json', self.plan)
        # A missing browser dependency is harmless here. Calling this stand-in
        # would immediately fail, preventing accidental Playwright execution.
        fake = Obj(async_playwright=None)
        with patch.dict(sys.modules, {'playwright':Obj(async_api=fake), 'playwright.async_api':fake}):
            self.m = w.modules()

    def test_registration_verifies_qa_and_inputs(self):
        self.assertEqual(w.registered(), self.plan)
        for v in ('0.3', '0.2.4', '../0.3.0', None, '0.4.1', '0.3.01'):
            with self.assertRaises(ValueError):
                w.enrollment(v)
        for f in ('bench/confirm/access.json','bench/confirm/extra.py','bench/scale/workday_fields.py',
                  'bench/live/guard.js','bench/fresh/profile.json','results/release_qa/'+NEW+'/test.json'):
            p = self.root / f
            raw = p.read_bytes()
            p.write_bytes(raw + b' ')
            with self.assertRaises(ValueError):
                w.registered()
            p.write_bytes(raw)
        self.assertEqual(w.versions(self.plan, 0), [w.OLD, NEW])
        self.assertEqual(w.versions(self.plan, 1), [NEW, w.OLD])
        with w.exclusive(), self.assertRaises(FileExistsError), w.exclusive():
            self.fail('Parallel run allowed')

    def test_only_pinned_package_and_tenant_granted(self):
        ext = self.root / 'extension'
        self.assertEqual(w.package(self.root, NEW, into=ext, host=HOST), self.plan['study']['builds'][NEW])
        self.assertEqual(w.read(ext / 'manifest.json')['host_permissions'], ['https://' + HOST + '/*'])
        with ZipFile(self.root/'versions'/(NEW+'.zip'), 'a') as z:
            z.writestr('extension/../other', 'fixture')
        with self.assertRaises(ValueError):
            w.registered()
        for v in [URL.replace('https:', 'http:'), URL.replace(HOST, HOST+'.invalid'), URL+'?x',
                  URL.replace(HOST,'user@'+HOST), URL+'/%2e%2e/unsafe']:
            with self.assertRaises(ValueError):
                w.target(v)

    def test_recognizer_rejects_auth_challenge_and_partial(self):
        for changes, expected in [
                ({}, 'guest_form'), ({'password':True}, 'login_required'), ({'headings':['Sign In']}, 'login_required'),
                ({'challenge':True}, 'human_decision'), ({'summary':'Create an account'}, 'login_required'),
                ({'summary':'Current step 2 of 5 My Information'}, 'possible_guest_form'),
                ({'headings':[], 'summary':''}, 'possible_guest_form'),
                ({'controls':[], 'summary':'', 'headings':[], 'buttons':['Apply as Guest']}, 'method_choice')]:
            self.assertEqual(w.classify(self.m.discover, SURFACE | changes), expected)
        for action in ('Continue','Continue as Guest and submit','Save','Apply','Sign In','Next','Create account'):
            self.assertFalse(w.METHOD.fullmatch(action))

    def test_guest_choice_unique_and_only_once(self):
        for count, expected in ((0,0), (1,1), (2,0)):
            button = Obj(count=AsyncMock(return_value=count), is_visible=AsyncMock(return_value=True),
                         evaluate=AsyncMock(return_value='Apply Manually'))
            pg = Obj(get_by_role=lambda *a, **k:button, wait_for_timeout=AsyncMock())
            with patch.object(w, 'inspect', AsyncMock(return_value='method_choice')):
                self.assertEqual(asyncio.run(w.surface(pg, None, w.Traffic(ENTRY), {})), 'method_choice')
            self.assertEqual(button.evaluate.await_count, expected)

    def test_shared_bundle_only_as_a_public_static_asset(self):
        bundle='https://www.myworkday.com/wday/asset/uic-shared-vendors/shared-vendors.min.js'
        def allowed(url=bundle,kind='script',method='GET',body=None):
            return w.allowed(Obj(url=url,method=method,post_data=body,resource_type=kind),ENTRY)
        self.assertTrue(allowed())
        self.assertTrue(allowed(bundle[:-3]+'.css','stylesheet'))
        for kind in ('document','xhr','fetch','stylesheet','image','websocket'):
            self.assertFalse(allowed(kind=kind))
        for url in (bundle+'?q=x',bundle+'#f',bundle.replace('asset/','asset/../'),
                    bundle.replace('asset/','asset/%2e%2e/'),bundle.replace('asset','login'),
                    bundle.replace('www.',''),bundle.replace('.com','.com.invalid'),
                    bundle.replace('https:','http:'),bundle.replace('www.','other.')):
            self.assertFalse(allowed(url))
        self.assertFalse(allowed(method='POST'))
        self.assertFalse(allowed(body='data'))

    def test_cdn_smoke_only_accepts_static_label_translations(self):
        base='https://cdn.myworkdaycdn.com/wday/asset/candidate-experience-jobs/compiled-lang/'
        en=base+'generic/en-US.json'
        def get(url,kind='fetch'):
            return w.allowed(Obj(url=url,method='GET',post_data=None,resource_type=kind),ENTRY)
        self.assertTrue(get(en))
        self.assertTrue(get(en.replace('-jobs/','-apply-flow/')))
        self.assertTrue(get(base+'contact_information/fr.json','xhr'))
        for url in (base+'answers.json',base+'../en.json',en+'?name=x',en+'#x',
                    en.replace('cdn.com','cdn.com.invalid'),en.replace('en-US','answers'),
                    en.replace('compiled-lang','application'),en.replace('candidate-experience','other'),en+'.js'):
            self.assertFalse(get(url))
        self.assertFalse(get(en,'document'))

    def test_transport_stops_on_any_429_and_seal(self):
        def route(url=ENTRY, method='GET', kind='document'):
            return Obj(request=Obj(url=url, method=method, post_data=None, resource_type=kind),
                       continue_=AsyncMock(), abort=AsyncMock())
        n = w.Traffic(ENTRY)
        first = route()
        asyncio.run(n.route(first))
        first.continue_.assert_awaited_once()
        origin=ENTRY.split('/')[2]
        path='/wday/cxs/board/region/jobApplications/config'
        for host in [origin,'other.invalid',origin]:
            post=route('https://'+host+path,'POST','fetch')
            asyncio.run(n.route(post))
            post.abort.assert_awaited_once()
            post.continue_.assert_not_awaited()
        self.assertEqual((n.audit['applicationPostBlocks'],n.audit['onlinePostBlocks']),(2,3))
        data=w.blocked_initialization([dict(status='unconfirmed',audit=n.audit),
                                       dict(status='login_required',audit=w.Traffic(ENTRY).audit),
                                       dict(status='interrupted')])
        self.assertEqual(data['applicationPost'],dict(openings=1,byStatus={'unconfirmed':1}))
        for r in [route(), route(ENTRY, 'POST'), route('https://else.invalid/x',kind='script'),
                  route(ENTRY+'/submit',kind='xhr'), route(ENTRY+'/login',kind='fetch')]:
            asyncio.run(n.route(r))
            r.abort.assert_awaited_once()
        n.response(Obj(status=429))
        r = route(ENTRY+'/asset',kind='script')
        asyncio.run(n.route(r))
        r.abort.assert_awaited_once()
        self.assertTrue(n.limited)
        self.assertEqual(w.defer(dict(status='rate_limited')), 'rate_limit_deferred')
        n = w.Traffic(ENTRY)
        n.sealed = True
        for kind in ('document','script','xhr','image','fetch'):
            r = route(kind=kind)
            asyncio.run(n.route(r))
            r.abort.assert_awaited_once_with('internetdisconnected')
            r.continue_.assert_not_awaited()
        ws = Obj(close=AsyncMock())
        asyncio.run(n.websocket(ws))
        ws.close.assert_awaited_once()
        self.assertTrue(w.clean(n.audit))
        n.response(Obj(status=200))
        self.assertFalse(w.clean(n.audit))

    def test_fill_fails_closed_before_and_after_worker(self):
        for issue in ('none','online','changed','pending','login','file','response','throw','incorrect_profile'):
            with self.subTest(issue):
                trace = []
                n = w.Traffic(ENTRY)
                row = {}
                async def network(offline):
                    self.assertTrue(offline and n.sealed)
                    trace.append('offline')
                async def run_worker(js, data):
                    self.assertEqual(trace[:3], ['offline','seal','read'])
                    self.assertEqual(data['profile'], PERSON)
                    trace.append('worker')
                    if issue == 'response':
                        n.response(Obj(status=200))
                    if issue == 'throw':
                        raise RuntimeError()
                    return True
                async def evaluate(js, *args):
                    if js == w.CHECK:
                        return dict(w.GOOD, offline=issue!='online', sameDocument=issue!='changed',
                                    noFiles=issue!='file')
                    if js == self.m.guest.READ:
                        trace.append('read')
                        return []
                    if js == '()=>window.guestSeal()':
                        trace.append('seal')
                        return True
                    if 'activeElement' in js:
                        return
                    return SURFACE | {'password':issue == 'login'}
                worker = Obj(evaluate=run_worker)
                pg = Obj(url=ENTRY, evaluate_handle=AsyncMock(), evaluate=evaluate,
                         wait_for_timeout=AsyncMock(), frames=[1])
                ctx = Obj(set_offline=network,pages=[pg],service_workers=[worker])
                if issue == 'pending':
                    n.pending.add(1)
                plan = deepcopy(self.plan)
                if issue == 'incorrect_profile':
                    plan['study']['inputs']['bench/fresh/profile.json'] = 'invalid'
                test = w.fill(ctx,pg,worker,self.m,n,row,plan,lambda k:None)
                if issue == 'none':
                    asyncio.run(test)
                    self.assertEqual(row['status'],'ran')
                    self.assertEqual(trace,['offline','seal','read','worker','read','read'])
                else:
                    with self.assertRaises({'throw':RuntimeError,'incorrect_profile':ValueError}.get(issue,w.Unsafe)):
                        asyncio.run(test)
                    self.assertEqual('worker' in trace,issue in ('response','throw'))
                    if issue == 'throw':
                        self.assertEqual(row['checks']['final'],w.GOOD)

    def scored(self):
        city = dict(id='address--city', wrapper='formField-city', label='City or Town *', value='', valid=True,
                    tag='input', required=True)
        return dict(page_id='SWC001', status='ran', attempted=True, before=[city],
                    early=[city|dict(value=PERSON['city'])], after=[city|dict(value=PERSON['city'])],
                    checks={k:w.GOOD.copy() for k in ('before','start','early','after','final')},
                    timingNs={k:n*1_000_000 for k,n in zip(
                        ('loadStart','loadEnd','offline','workerStart','workerEnd','early','after'),
                        (10,20,30,380,450,900,2200))}, reach='guest_form', http=200,
                    browser='fixture',audit=w.Traffic(ENTRY).audit,initialGuard={'submits':0,'advances':0})

    def test_scoring_literal_alias_and_denominator(self):
        sample = self.scored()
        failed = dict(page_id='SWC002',status='error',attempted=False,timingNs={})
        result = w.summarize(self.m,[sample,failed])
        self.assertEqual(result['literal']['expected'],16)
        self.assertEqual(result['literal']['correct'],0)
        self.assertEqual(result['mapped']['correct'],1)
        self.assertEqual(result['mapped']['expected'],16)
        self.assertEqual(result['workerMs'],dict(n=1,median=70))
        self.assertEqual(result['observationMs']['median'],1820)
        for item in ('id','wrapper','label'):
            corrupt = deepcopy(sample)
            corrupt['early'][0][item]='unrecognized'
            self.assertEqual(w.score_one(self.m, corrupt)['mapped']['correct'],0)
        self.assertEqual(w.summarize(self.m,[])['literal']['expected'],0)

    def test_no_credit_for_conflicting_identity_and_no_phantom_edits(self):
        sample = self.scored()
        self.assertEqual(w.score_one(self.m,sample)['strict']['correct'],1)
        failed = dict(page_id='missing',status='timeout',attempted=True,timingNs={},
                      before=sample['before']+[dict(id='a',wrapper='',label='Extra',value='',valid=True)])
        one = w.summarize(self.m,[sample,failed])
        self.assertEqual(one['controls'],dict(complete=1,missing=1,unplannedValues=0,ambiguousOrChanged=0))
        self.assertEqual(one['strict']['expected'],16)
        self.assertEqual(w.paired_clock(one,one)['matched'],1)
        self.assertEqual(w.paired_clock(one,one)['medianCandidateMinusBaseline']['workerMs'],0)
        self.assertEqual(w.paired_clock(one,w.summarize(self.m,[failed]))['matched'],0)
        for key in w.MOMENTS:
            sample[key][0].update(label='City',id='conflicting')
        result = w.score_one(self.m,sample)
        self.assertEqual(result['mapped']['correct'],1)
        self.assertEqual(result['strict']['correct'],0)
        self.assertEqual(result['observedControls']['unplannedValues'],1)
        sample['early'].append(sample['early'][0].copy())
        result = w.score_one(self.m,sample)
        self.assertEqual(result['observedControls']['ambiguousOrChanged'],1)
        self.assertEqual(result['observedControls']['unplannedValues'],0)

    def test_recheck_offline_chronology_and_timing(self):
        meta = w.identity(self.rows[0], NEW, 'a', 'b')
        row = meta | self.scored() | dict(startedUTC=at(0), finishedUTC=at(3), elapsedNs=3*10**9)
        def check(r):
            return w.verify_row(r,meta,at(0),None)
        self.assertEqual(check(row),at(3))
        for k,v in [('early',899),('after',2199),('offline',31),('workerStart',470)]:
            r = deepcopy(row)
            r['timingNs'][k] = v*10**6
            with self.assertRaises(ValueError):
                check(r)
        for k in ('offline','sameDocument','noPassword','noFiles','single','extensionOnly','sealed','sameURL'):
            r = deepcopy(row)
            r['checks']['start'][k]=False
            with self.assertRaises(ValueError):
                check(r)
        for k in ('rateLimited','newResponses','changes','fileChoosers','allowedOffline'):
            r = deepcopy(row)
            r['audit'][k]=1
            with self.assertRaises(ValueError):
                check(r)

    def test_full_replay_and_changed_evidence(self):
        plan_sha = w.digest(w.OUT / 'plan.json')
        def save(t, version, seal, raw, start):
            meta = w.identity(t, version, plan_sha, seal)
            path = w.OUT / ('fill' if version else 'blank') / (version or 'reach') / (t['page_id']+'.json')
            end = start + timedelta(seconds=3)
            stamp = start.isoformat(timespec='microseconds')
            w.write(path.with_suffix('.start'), dict(identity=meta, startedUTC=stamp))
            w.write(path, dict(attempted=False, timingNs={}) | raw | meta |
                    dict(startedUTC=stamp, finishedUTC=end.isoformat(timespec='microseconds'), elapsedNs=3*10**9))
            return end
        t = ZERO
        for i, r in enumerate(self.rows):
            kind = 'guest_form' if i < 2 else 'login_required'
            raw = dict(status=kind, reach=kind, browser='fixture', http=200, audit=w.Traffic(ENTRY).audit,
                       timingNs=dict(loadStart=1, loadEnd=2), initialGuard={'submits':0,'advances':0})
            t = save(r, None, None, raw, t)
        _, guests, seal = w.sealed(self.plan, True)
        t = datetime.fromisoformat(seal['sealedUTC'])
        self.assertEqual(len(guests),2)
        lock = w.digest(w.OUT/'seal.json')
        audit = w.Traffic(ENTRY).audit | dict(rateLimited=True)
        trials = [self.scored(), self.scored(), dict(status='rate_limited',http=429,audit=audit),
                  dict(status='rate_limit_deferred')]
        for g in guests:
            for version in seal['order'][g['page_id']]:
                t = save(g,version,lock,trials.pop(0),t)
        with patch.object(w,'modules',return_value=self.m):
            w.report(True)
            w.report(False)
            summary = w.read(w.OUT/'summary.json')
            self.assertEqual(summary['access'],dict(guest_form=2,login_required=98))
            self.assertEqual(summary['builds'][NEW]['mapped']['expected'],16)
            self.assertEqual(summary['builds'][w.OLD]['literal']['correct'],0)
            self.assertEqual(summary['builds'][NEW]['status'],dict(rate_limited=1,ran=1))
            for path in [w.OUT/'fill'/NEW/'SWC001.json',w.OUT/'blank/reach/SWC002.json']:
                raw = path.read_bytes()
                path.write_bytes(raw+b' ')
                with self.assertRaises(ValueError):
                    w.report(False)
                path.write_bytes(raw)
            w.write(w.OUT/'fill/extra.json',{})
            with self.assertRaises(ValueError):
                w.report(False)

    def test_no_retry_after_interrupt_or_429(self):
        path = w.OUT / 'trial/fixture.json'
        meta = w.identity(self.rows[0],NEW,'a','b')
        w.write(path.with_suffix('.start'),dict(identity=meta,startedUTC=w.utc()))
        with patch.object(w,'visit',AsyncMock()) as visit:
            def run(p,defer):
                return asyncio.run(w.observe(None,None,self.rows[0],self.plan,NEW,p,meta,defer))
            result = run(path,None)
            self.assertEqual(result['status'],'interrupted')
            self.assertIsNone(result['attempted'])
            w.verify_row(result,meta,at(0),None)
            self.assertEqual(w.defer(result),'safety_deferred')
            self.assertEqual(run(path,None),result)
            again = run(path.with_name('deferred.json'),'rate_limit_deferred')
            self.assertEqual(again['status'],'rate_limit_deferred')
            visit.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
