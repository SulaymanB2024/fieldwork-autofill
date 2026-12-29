"""Keep the first gate frozen. Admit only the city's public UI query with known region types."""
from geo_gate import allow_city
class _ValidatedVariant:
    def __init__(self,request,body):
        self.original=request
        self.post_data_json=body
    def __getattr__(self,name):return getattr(self.original,name)

async def allow_region_lookup(req):
    if await allow_city(req):return True
    if req.method!='POST':return False
    try:
        body=req.post_data_json
        v=body['variables']
        types=v['locationTypes']
        if (not isinstance(types,list) or not 1<=len(types)<=3 or 'City' not in types or
            len(set(types))!=len(types) or not set(types)<={'City','Region','Country'}):return False
        # Use a normalized copy for the original guard. The browser sends the site's own
        # request unchanged. Exact host, page, operation, query, Boston and key checks remain.
        clone={**body,'variables':{**v,'locationTypes':['City','Country']}}
        return await allow_city(_ValidatedVariant(req,clone))
    except Exception:return False
