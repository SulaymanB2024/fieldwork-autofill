"""Reconcile the two empty-control development probes without opening new pages."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1]/'results/calendar'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    if not __debug__:
        raise ValueError('Use Python with assertions enabled')
    for name, expected in [
        ('get-only','f58d9890fd92b69fcff71add8a25f152e5b14597730c789e6f4ab05e645f1389'),
        ('public','8aafc4cd8d5e14a80fa69c09f4e885bea075bbb11359e217511fd1d475a85361'),
    ]:
        path=DATA/(name+'.json')
        assert digest(path)==expected
        data=json.loads(path.read_text())
        assert not data['extension'] and not data['enteredData']
        if name=='public':
            assert data['publicLoad'] and data['script']==digest(HERE/'observe.py')
        else:
            # Original GET-only code at commit 3167051.
            assert data['script']=='c0786ea3ad78f6b2b5d8a731156bbd99f2082e8496faaf41383985702bbc913e'
        rows=data['observations']
        assert [r['page_id'] for r in rows]==['SA012','SA065']
        for r in rows:
            assert r['partition']=='dev' and not r['limited']
            if name=='get-only':
                assert r['status']=='unconfirmed' and r['signals'] is None
            else:
                assert r['status']=='application' and r['guard']==0
                s=r['signals']
                assert s['observed'] and s['type']=='text' and not s['patternLength']
                assert any('datepicker' in tokens for tokens in s['dateTokens'][1:])
    historical={}
    for name,expected,count,passing in [
        ('before','6b681be7ee789fb13e869e624e00fedc46711b2e26ba06f1af707d4d47275f9f',40,12),
        ('iteration','2e01bf5b519f1d4ac5fbc4ad801d42b14eca5da373fae34e99c3daae5de5d84b',40,39),
        ('replay','7c1f1b20b430c0a40a9d3d1ab018da1be2afed42b5e64f4346077fb6fb6d4f9e',49,14),
    ]:
        path=DATA/(name+'.json')
        assert digest(path)==expected
        result=historical[name]=json.loads(path.read_text())
        cases=result['checks']
        assert result['offline'] and len(cases)==count and sum(r['passed'] for r in cases.values())==passing
        assert all(r['offline'] and r['submits']==0 for r in cases.values())
    assert historical['replay']['sources']==historical['before']['sources']
    assert historical['iteration']['checks']['year-menu-search']['result'][0]['status']=='review'
    print('PASS blank calendar observations, two development controls and three offline probes')


if __name__=='__main__':
    verify()
