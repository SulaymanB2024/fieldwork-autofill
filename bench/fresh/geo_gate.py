"""Strict benchmark allowlist for requests initiated by the real site's city picker.
Use ONLY after all other browser routes are denied. Never log full URLs, headers or bodies.
"""
import hashlib, re
from urllib.parse import parse_qsl, urlsplit

ORIGINS=('https://api-geocode-earth-proxy.greenhouse.io','https://jobs.lever.co','https://jobs.ashbyhq.com')
CITY='Boston'

async def allow_city(request):
    """Permit a native, read-only city lookup only. No redirects or account operations."""
    try:
        u=urlsplit(request.url)
        if (request.resource_type not in ('xhr','fetch') or request.redirected_from or
            request.is_navigation_request() or u.scheme!='https' or u.fragment or u.username or
            u.password or u.port or request.frame!=request.frame.page.main_frame):return False
        parent=urlsplit(request.frame.url)
        if parent.scheme!='https':return False
        pairs=parse_qsl(u.query,keep_blank_values=True,strict_parsing=True,max_num_fields=8)
        q=dict(pairs)
        if len(q)!=len(pairs):return False
        if request.method=='GET' and not request.post_data:
            if u.netloc=='jobs.lever.co' and parent.netloc==u.netloc:
                return u.path=='/searchLocations' and q=={'text':CITY}
            if u.netloc=='api-geocode-earth-proxy.greenhouse.io' and (parent.netloc=='greenhouse.io' or parent.netloc.endswith('.greenhouse.io')):
                return (u.path=='/v1/autocomplete' and set(q)<=set(['text','lang','layers','api_key']) and
                    q.get('text')==CITY and bool(re.fullmatch('[a-zA-Z,-]{0,100}',q.get('layers',''))) and
                    bool(re.fullmatch('[a-zA-Z-]{0,10}',q.get('lang',''))))
        if (request.method=='POST' and parent.netloc==u.netloc=='jobs.ashbyhq.com' and
                u.path=='/api/non-user-graphql' and q=={'op':'ApiAutocompleteGeoLocation'}):
            body=request.post_data_json
            # Pin the exact selector query emitted by the public picker during discovery.
            return (set(body)=={'query','operationName','variables'} and body['operationName']==q['op']
                and body['variables']=={'text':CITY,'locationTypes':['City','Country']}
                and body['query'].lstrip().startswith('query ')
                and hashlib.sha256(body['query'].encode()).hexdigest()=='bd60a76c77bdb2a361ed0d6108c284db0ac195d06ea238d6a5a0fc419bf0cfec')
        return False
    except Exception:
        return False
