"""Retry the exact idle controls over the workspace's managed HTTP connection."""
import asyncio
import json
import urllib.error
import urllib.request

from bench.idle import check


class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    """Fresh GET to a public HTML page or an allowed JS/CSS asset. No browser state."""
    if not (check.BOARD.fullmatch(url) or check.STATIC.fullmatch(url)):
        raise ValueError("Unknown document or asset")
    opener = urllib.request.build_opener(DirectOnly)
    req = urllib.request.Request(url, headers={'Accept-Encoding':'identity'}, method='GET')
    try:
        response = opener.open(req, timeout=12)
    except urllib.error.HTTPError as error:
        error.close()
        return error.code, {}, b''
    with response:
        if response.url != url:
            raise ValueError('Changed response URL')
        headers = {k.lower():v for k,v in response.headers.items()
                   if k.lower() in ('content-type', 'content-encoding', 'access-control-allow-origin')}
        policy = response.headers.get_all('Content-Security-Policy')
        if policy:
            headers['content-security-policy'] = ', '.join(policy)
        return response.status, headers, response.read()


class WorkspaceGate(check.Gate):
    async def _release(self, route):
        req = route.request
        if self.sealed or not check.public_get(req, self.target, self.opened):
            return await route.abort()
        doc = req.resource_type == 'document'
        if doc:
            self.opened = True
        status, headers, body = await asyncio.to_thread(fetch, req.url)
        if status == 429:
            self.sealed = self.limited = True
        if 300 <= status < 400:
            self.redirect |= doc
        if self.sealed or not 200 <= status < 300:
            return await route.abort()
        if doc:
            prior = headers.get('content-security-policy')
            headers['content-security-policy'] = (prior + ', ' if prior else '') + check.POLICY
        return await route.fulfill(body=body, headers=headers, status=status)


if __name__ == '__main__':
    panel = check.plan(6)
    directory = check.ROOT / 'results/idle'
    original = [json.loads(line) for line in (directory/'observations.jsonl').read_text().splitlines()]
    if (panel != json.loads((directory/'plan.json').read_text()) or
            [(r['page_id'],r['baseline']) for r in original] != list(panel.items()) or
            not all(r['status']=='unobserved' for r in original)):
        raise ValueError('Expected the exact failed first control run')
    asyncio.run(check.observe(panel, WorkspaceGate))
