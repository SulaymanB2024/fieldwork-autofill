"""Synthetic transport checks. No HTTP client is opened."""
import unittest
from unittest.mock import patch

from bench.idle import workspace
from bench.idle.test_check import TARGET, ASSET, fake_route


class WorkspaceTransport(unittest.IsolatedAsyncioTestCase):
    async def test_public_document_only_then_seal(self):
        gate, route = workspace.WorkspaceGate(TARGET), fake_route()
        with patch.object(workspace, 'fetch', return_value=(200, {
            'content-security-policy':"base-uri 'none'"}, b'empty')) as call:
            await gate.route(route)
            call.assert_called_once_with(TARGET)
            args = route.fulfill.await_args.kwargs
            self.assertEqual(args['body'], b'empty')
            self.assertIn("form-action 'none'", args['headers']['content-security-policy'])
            self.assertIn("base-uri 'none'", args['headers']['content-security-policy'])
            again = fake_route()
            await gate.route(again)
            again.abort.assert_awaited_once()
            post = fake_route(200, ASSET, 'script')
            post.request.method = 'POST'
            await gate.route(post)
            post.abort.assert_awaited_once()
            gate.sealed = True
            await gate.route(fake_route(200, ASSET, 'script'))
            self.assertEqual(call.call_count, 1)

    async def test_stop_and_redirect(self):
        for code in (302, 307, 429):
            gate, route = workspace.WorkspaceGate(TARGET), fake_route()
            with patch.object(workspace, 'fetch', return_value=(code, {}, b'')) as call:
                await gate.route(route)
                route.abort.assert_awaited_once()
                route.fulfill.assert_not_awaited()
                self.assertEqual(gate.limited, code == 429)
                self.assertEqual(gate.redirect, code != 429)
                self.assertEqual(call.call_count, 1)
        self.assertIsNone(workspace.DirectOnly().redirect_request(None))
        with self.assertRaises(ValueError):
            workspace.fetch(TARGET + '?q=other')


if __name__ == '__main__':
    unittest.main()
