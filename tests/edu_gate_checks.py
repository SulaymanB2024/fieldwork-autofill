"""Check that unrelated requests do not pass the synthetic school-query exception."""
import asyncio,sys,unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench'/'edu'))
from edu_gate import allow_education
BASE='https://boards.greenhouse.io/v1/boards/public-team/education/'

def allowed(path,board='public-team',method='GET',via_link=False,redirect=False,body=None):
    frame=SimpleNamespace(url=f'https://job-boards.greenhouse.io/{board}/jobs/123')
    frame.page=SimpleNamespace(main_frame=frame)
    req=SimpleNamespace(method=method,resource_type='fetch',frame=frame,url=BASE+path,
      redirected_from=redirect,post_data=body,is_navigation_request=lambda:via_link)
    return asyncio.run(allow_education(req))

class Checks(unittest.TestCase):
    def test_initial_lists(self):
        for k in ['schools','degrees','disciplines']:
            self.assertTrue(allowed(k+'?page=1'))
    def test_expected_terms(self):
        self.assertTrue(allowed('schools?term=Boston+University&page=1'))
        self.assertTrue(allowed('disciplines?page=1&term=Computer%20Science'))
    def test_wrong_term_or_list(self):
        for s in ['schools?page=2','schools?page=1&term=Other','schools?page=1&term=Computer+Science',
                  'degrees?page=1&term=Boston+University','institutions?page=1','degrees?page=1&page=1','schools?page=1&id=0']:
            self.assertFalse(allowed(s))
    def test_context(self):
        for kw in [{'board':'other-board'},{'method':'POST'},{'via_link':True},{'redirect':True},{'body':'payload'}]:
            self.assertFalse(allowed('degrees?page=1',**kw))
if __name__=='__main__':unittest.main()
