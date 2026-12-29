"""Permit only a public education picker on the current employer's Greenhouse page.

The public page itself initiates lookups. The extension receives no special access.
Use with a default-deny route and disable redirects and third-party submissions.
"""
import re
from urllib.parse import parse_qsl, urlsplit

ORIGINS = ('https://boards.greenhouse.io',)
TERMS = {'schools': 'Boston University', 'disciplines': 'Computer Science'}


async def allow_education(request):
    try:
        if (request.method != 'GET' or request.post_data or request.redirected_from or
                request.resource_type not in ('xhr', 'fetch') or request.is_navigation_request() or
                request.frame != request.frame.page.main_frame):
            return False
        origin = urlsplit(request.frame.url)
        target = urlsplit(request.url)
        if (origin.scheme != 'https' or origin.netloc != 'job-boards.greenhouse.io' or
                target.scheme != 'https' or target.netloc != 'boards.greenhouse.io' or target.fragment):
            return False
        parent = re.fullmatch(r'/([a-zA-Z0-9_-]{1,96})/jobs/[0-9]+/?', origin.path)
        path = re.fullmatch(r'/v1/boards/([a-zA-Z0-9_-]{1,96})/education/(schools|degrees|disciplines)', target.path)
        if not parent or not path or parent[1] != path[1]:
            return False
        pairs = parse_qsl(target.query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
        params = dict(pairs)
        if len(params) != len(pairs):
            return False
        return params == {'page': '1'} or (
            path[2] in TERMS and params == {'term': TERMS[path[2]], 'page': '1'})
    except Exception:
        return False
