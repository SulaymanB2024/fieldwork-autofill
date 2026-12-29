import asyncio,sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench/fresh'))
from expanded_gate import allow_region_lookup
from unittest.mock import patch
def simulated(types,extra={}):
   v=dict(text='Boston',locationTypes=types)|extra
   parent=SimpleNamespace(url='https://jobs.ashbyhq.com/example')
   parent.page=SimpleNamespace(main_frame=parent)
   op='ApiAutocompleteGeoLocation'
   req=SimpleNamespace(method='POST',post_data_json=dict(query='query X',operationName=op,variables=v),
      url='https://jobs.ashbyhq.com/api/non-user-graphql?op='+op,frame=parent,
      resource_type='fetch',redirected_from=None,is_navigation_request=lambda:False)
   return asyncio.run(allow_region_lookup(req))
class Gate(unittest.TestCase):
 def test_query_pin(self):
   self.assertFalse(simulated(['City','Region']))
 def test_known_variants(self):
   with patch('geo_gate.hashlib.sha256') as hash_value:
    hash_value.return_value.hexdigest.return_value='bd60a76c77bdb2a361ed0d6108c284db0ac195d06ea238d6a5a0fc419bf0cfec'
    for variant in [['City'],['Country','City'],['City','Region'],['Country','Region','City']]:
        self.assertTrue(simulated(variant))
    for invalid in [[],['Region'],['City','City'],['City','City','Region'],['City','Account'], 'City']:
        self.assertFalse(simulated(invalid))
    self.assertFalse(simulated(['City','Region'],dict(name='x')))
    self.assertFalse(simulated(['City','Region'],dict(text='Elsewhere')))
if __name__=='__main__':unittest.main()
