"""No-network safety and closed-route tests for the city-only research gate."""
import asyncio, sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench'/'fresh'))
from geo_gate import allow_city

GH='https://api-geocode-earth-proxy.greenhouse.io/v1/autocomplete'
LEVER='https://jobs.lever.co/searchLocations'
ASHBY='https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiAutocompleteGeoLocation'

def allowed(url, host='job-boards.greenhouse.io',method='GET',body=None,redirect=False,nav=False,nested=False):
    frame=SimpleNamespace(url='https://'+host+'/test')
    frame.page=SimpleNamespace(main_frame=None if nested else frame)
    request=SimpleNamespace(url=url,method=method,resource_type='fetch',post_data=body,post_data_json=body,
      redirected_from=redirect,is_navigation_request=lambda:nav,frame=frame)
    return asyncio.run(allow_city(request))

class Gate(unittest.TestCase):
    def test_positive(self):
        self.assertTrue(allowed(GH+'?layers=locality&lang=en&text=Boston'))
        self.assertTrue(allowed(LEVER+'?text=Boston','jobs.lever.co'))
    def test_ambiguous_or_unrelated_parameters(self):
        for query in ('','?email=test','?text=Boston&text=Elsewhere','?text=Boston&name=Other','?text=Boston%20Other','?text=Boston#other'):
            self.assertFalse(allowed(GH+query))
    def test_wrong_context(self):
        for opts in ({'host':'jobs.example.org'},{'nav':True},{'redirect':True},{'nested':True},{'method':'POST'},{'body':'data'}):
            self.assertFalse(allowed(GH+'?text=Boston',**opts))
    def test_wrong_operation(self):
        args=dict(operationName='ApiAutocompleteGeoLocation',variables=dict(text='Boston',locationTypes=['City','Country']))
        for query in ('', 'query Unknown { x }','mutation CreateApplication { x }'):
            self.assertFalse(allowed(ASHBY,'jobs.ashbyhq.com','POST',dict(args,query=query)))
    def test_other_paths(self):
        for url in ('https://jobs.lever.co/apply?text=Boston','https://jobs.lever.co.example.org/searchLocations?text=Boston',LEVER+'/?text=Boston'):
            self.assertFalse(allowed(url,'jobs.lever.co'))

if __name__=='__main__':unittest.main()
