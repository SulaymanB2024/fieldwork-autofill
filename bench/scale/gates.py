"""Read-only lookups initiated by the site's own picker. Block other traffic."""
import sys
from pathlib import Path
from urllib.parse import urlsplit

PARENT = Path(__file__).resolve().parents[1]
sys.path.extend([str(PARENT / 'fresh'), str(PARENT / 'edu')])
from expanded_gate import allow_region_lookup
from edu_gate import allow_education, ORIGINS as EDUCATION
from geo_gate import ORIGINS as CITY

ORIGINS = (*CITY, *EDUCATION, 'https://jobs.eu.lever.co', 'https://boards.eu.greenhouse.io')


async def lookup(req):
    if await allow_region_lookup(req):
        return 'city'
    if await allow_education(req):
        return 'education'
    if (req.method != 'GET' or req.post_data or req.redirected_from or
            req.resource_type not in ('xhr', 'fetch') or req.is_navigation_request() or
            req.frame != req.frame.page.main_frame):
        return None
    u = urlsplit(req.url)
    frame = urlsplit(req.frame.url)
    if u.scheme != 'https' or frame.scheme != 'https' or u.fragment:
        return None
    if (u.netloc == frame.netloc == 'jobs.eu.lever.co' and
            u.path == '/searchLocations' and u.query == 'text=Boston'):
        return 'city'
    if frame.netloc == 'job-boards.eu.greenhouse.io' and u.netloc == 'boards.eu.greenhouse.io':
        # Match the EU pairing with identical path, tenant and query restrictions.
        from types import SimpleNamespace
        context = SimpleNamespace(url=frame._replace(netloc='job-boards.greenhouse.io').geturl())
        context.page = SimpleNamespace(main_frame=context)
        check = SimpleNamespace(frame=context, method='GET', post_data=None,
                                redirected_from=None, resource_type=req.resource_type,
                                is_navigation_request=lambda: False,
                                url=u._replace(netloc='boards.greenhouse.io').geturl())
        if await allow_education(check):
            return 'education'
    return None
