"""Offline allowlist tests for the extra public board regions."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bench'/'scale'))
from gates import lookup


def permission(source,target,**extra):
    frame=SimpleNamespace(url=source)
    frame.page=SimpleNamespace(main_frame=frame)
    req=SimpleNamespace(method='GET',resource_type='xhr',post_data=None,redirected_from=None,
                        url=target,frame=frame,is_navigation_request=lambda:False)
    for k,v in extra.items():
        setattr(req,k,v)
    return asyncio.run(lookup(req))


if __name__=='__main__':
    app='https://job-boards.eu.greenhouse.io/b/jobs/122'
    picker='https://boards.eu.greenhouse.io/v1/boards/b/education/schools?page=1&term=Boston%20University'
    lever='https://jobs.eu.lever.co/b/id/apply'
    city='https://jobs.eu.lever.co/searchLocations?text=Boston'
    assert permission(app,picker)=='education'
    assert permission(lever,city)=='city'
    for u,v in ((app,picker),(lever,city)):
        for change in [dict(method='POST'),dict(resource_type='document'),dict(post_data='x'),
                       dict(is_navigation_request=lambda:True),dict(redirected_from=True)]:
            assert permission(u,v,**change) is None
        for altered in [v+'#target',v+'&file=x',v.replace('Boston','Marseille'),
                        v.replace('eu.',''),v.replace('https://','http://')]:
            assert permission(u,altered) is None
        assert permission(u.replace('eu.',''),v) is None
        assert permission('https://example.invalid',v) is None
    assert permission(app,picker.replace('/b/','/other/')) is None
    assert permission(app,picker.replace('/education/schools','/upload')) is None
    assert permission(lever,city.replace('searchLocations','apply')) is None
    print('PASS regional picker boundaries and same-tenant checks')
