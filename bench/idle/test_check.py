"""Offline fixtures only. No Chromium process, network requests, samples or trial reads."""
from copy import deepcopy
import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from bench.idle import check

TARGET = 'https://job-boards.greenhouse.io/fixture/jobs/123'
ASSET = 'https://job-boards.cdn.greenhouse.io/assets/app-v1.js'
GUARD = (check.ROOT / 'bench/live/guard.js').read_text()


def fake_request(url=TARGET, kind='document', method='GET'):
    return SimpleNamespace(url=url, method=method, resource_type=kind, redirected_from=None, post_data=None)


def fake_route(status=200, url=TARGET, kind='document'):
    resp = SimpleNamespace(status=status, headers={'content-security-policy': "base-uri 'self'"},
                           url=url, dispose=AsyncMock())
    return SimpleNamespace(request=fake_request(url, kind), fetch=AsyncMock(return_value=resp),
                           fulfill=AsyncMock(), abort=AsyncMock())


class OfflineChecks(unittest.TestCase):
    def test_projection_and_matching(self):
        class Minimal(dict):
            def get(self, key, default=None):
                if key not in ('status', 'audit', 'attempts', 'initialSubmitEvents'):
                    raise AssertionError('Non-guard outcome read')
                return super().get(key, default)
        baseline = [
            Minimal(status='ran', audit=Minimal(attempts=0, initialSubmitEvents=0)),
            Minimal(status='ran', audit=Minimal(attempts=0, initialSubmitEvents=0)),
            Minimal(status='guard_failure'),
            Minimal(status='invalid_run', audit=Minimal(attempts=1)),
            Minimal(status='invalid_run', audit=Minimal(attempts=0)),
            Minimal(status='ran', audit=Minimal(attempts=0, initialSubmitEvents=0)),
        ]
        marks = {f'SG{i:03}': check.marker(raw) for i, raw in enumerate(baseline)}
        self.assertEqual(check.select(marks, 1), {
            'SG001':'control', 'SG002':'guard_failure', 'SG003':'invalid_run'})
        self.assertEqual(check.select({'SG002':'control'}, 6), {})
        with self.assertRaises(ValueError):
            check.select(marks, 7)

    def test_static_allowlist(self):
        def allowed(req, opened=True):
            return check.public_get(req, TARGET, opened)
        self.assertTrue(allowed(fake_request(), False))
        self.assertTrue(allowed(fake_request(ASSET, 'script')))
        self.assertFalse(allowed(fake_request()))
        self.assertFalse(allowed(fake_request(ASSET, 'script'), False))
        for kind in ('image', 'media', 'fetch', 'xhr', 'websocket', 'ping', 'font', 'stylesheet', 'document'):
            self.assertFalse(allowed(fake_request(ASSET, kind)))
        for method in ('POST', 'PUT', 'PATCH', 'OPTIONS', 'DELETE', 'HEAD'):
            self.assertFalse(allowed(fake_request(ASSET, 'script', method)))
        for bad in (TARGET + '?query=x', TARGET + '/apply', TARGET.replace('https:', 'http:'),
                    TARGET.replace('.io', '.io.invalid'), TARGET.replace('.io', '.io:443'),
                    TARGET.replace('/fixture/', '/../')):
            with self.assertRaises(ValueError):
                check.Gate(bad)
        for bad in (ASSET + '?id=abc', ASSET.replace('assets/', 'apply/'), ASSET.replace('.io', '.io.invalid')):
            self.assertFalse(allowed(fake_request(bad, 'script')))

    def test_passive_event_classification(self):
        # Call registered callbacks on plain objects in a JS VM. There is no
        # browser, form submission implementation or event dispatch mechanism.
        fixture = """
        const vm = require('node:vm'), table = {}, assert = require('node:assert/strict');
        const init = require('node:fs').readFileSync(0,'utf8');
        let ms = 1, poll;
        class Fake {
          constructor(app){ this.app = app }
          getClientRects(){ return this.app ? [1] : [] }
          matches(s){ return s.includes(this.app ? '#application-form' : '[role=search]') }
          querySelector(){ return null }
        }
        const window = {addEventListener(k, f){ (table[k] ||= []).push(f) }};
        vm.runInNewContext(init,{window, HTMLFormElement:Fake, performance:{now:()=>ms},
          document:{addEventListener(){}}, setInterval(f){poll=f}, clearInterval(){},
          getComputedStyle:()=>({visibility:'visible'})});
        const app = new Fake(true), search = new Fake(false);
        function feed(type,target){
          let prevented = false;
          const e = {type,target,preventDefault(){prevented=true},stopImmediatePropagation(){}};
          for (const f of table[type]) f(e);
          return prevented
        }
        assert.equal(feed('click',{}),false);
        assert.equal(feed('submit',app),true);
        app.requestSubmit();
        ms=26; poll();
        const start=window.idleObservation(false);
        ms=200; assert.equal(feed('submit',search),true);
        ms=10030;
        console.log(JSON.stringify([start,window.idleObservation(true)]));
        """
        init = check.script(GUARD)
        self.assertIn(GUARD, init)
        start, end = json.loads(subprocess.check_output(['node', '-e', fixture], input=init.encode()))
        end['events'][-1]['unwanted'] = 'do not save'
        observed = check.sanitize(start, end)
        self.assertEqual((observed['loadEvents'], observed['idleEvents']), (2, 1))
        self.assertNotIn('do not save', json.dumps(observed))
        self.assertEqual([(e['source'], e['visibility'], e['form']) for e in observed['events']], [
            ('dom', 'visible', 'application'), ('guardOnly', 'unknown', 'unknown'),
            ('dom', 'hidden', 'other')])
        for invalid in (dict(end, ms=104), dict(end, count=0), dict(end, loaded=None)):
            with self.assertRaises(ValueError):
                check.sanitize(start, invalid)


class PolicyChecks(unittest.IsolatedAsyncioTestCase):
    async def test_guard_precedes_html_and_seal_stops_fetch(self):
        gate, route = check.Gate(TARGET), fake_route()
        await gate.route(route)
        route.fetch.assert_awaited_once_with(max_redirects=0, max_retries=0, timeout=12_000)
        csp = route.fulfill.await_args.kwargs['headers']['content-security-policy']
        self.assertIn("form-action 'none'", csp)
        self.assertIn("base-uri 'self'", csp)
        gate.sealed = True
        after = fake_route(200, ASSET, 'script')
        await gate.route(after)
        after.fetch.assert_not_called()
        after.abort.assert_awaited_once()

    async def test_no_redirect_or_rate_limit_retry(self):
        for status in (302, 307, 429):
            gate, route = check.Gate(TARGET), fake_route(status)
            await gate.route(route)
            route.fulfill.assert_not_called()
            route.abort.assert_awaited_once()
            self.assertEqual(gate.limited, status == 429)
        with patch.object(check, 'visit', AsyncMock(return_value={'status':'rate_limited'})) as mock:
            ids = {'SG001':'invalid_run', 'SG002':'control'}
            rows = [r async for r in check.serial(None, ids, dict.fromkeys(ids, TARGET), None, GUARD)]
            self.assertEqual(len(rows), 1)
            mock.assert_awaited_once()

    async def test_offline_before_wait_no_content_in_report(self):
        ctx, page, browser = AsyncMock(), AsyncMock(), AsyncMock()
        browser.new_context.return_value = ctx
        ctx.new_page.return_value = page
        ctx.pages = [page]
        page.url = TARGET
        snap = dict(count=0, events=[], loaded=1200, ms=1200)
        page.evaluate.side_effect = [deepcopy(snap), dict(snap, ms=11200)]
        async def load(pg, target, scratch):
            ctx.add_init_script.assert_awaited_once()
            ctx.route_web_socket.assert_awaited_once()
            ctx.route.assert_awaited_once()
            scratch.update(fields=['private'], submitLabel='private')
            return 'application'
        async def wait(delay):
            ctx.set_offline.assert_awaited_once_with(True)
            self.assertEqual(delay, 10_000)
        page.wait_for_timeout.side_effect = wait
        out = await check.visit(browser, TARGET, load, GUARD)
        self.assertEqual(out, dict(status='application', loadMs=1200, idleMs=10000,
                                   loadEvents=0, idleEvents=0, events=[]))
        ctx.close.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
