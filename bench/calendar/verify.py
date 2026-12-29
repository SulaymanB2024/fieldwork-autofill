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
    print('PASS blank calendar observations, two development controls')


if __name__=='__main__':
    verify()
