"""Check each city-only visit including unsuccessful attempts. No live requests."""
import hashlib
from pathlib import Path
import json
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FOLDER=ROOT/'results/locations'
FINGERPRINT='4e17e9380698251cbf5810d1996397c3de80fb09e029702ac7ac98d5ac5e3ba6'
IDS={'FA004':'Ashby','FL003':'Lever'}
sha=lambda b:hashlib.sha256(b).hexdigest()


def verify():
    if not __debug__:
        raise ValueError('Run with assertions')
    keys=sorted(FOLDER.rglob('*.json'))
    assert len(keys)==6
    assert sha(b''.join(p.relative_to(FOLDER).as_posix().encode()+b'\0'+p.read_bytes() for p in keys))==FINGERPRINT
    with ZipFile(ROOT/'versions/0.3.0.zip') as archive:
        before={name[10:]:sha(archive.read(name)) for name in archive.namelist()
                if name.startswith('extension/') and not name.endswith('/')}
    result={}
    hashes={}
    for folder in ('before','attempt','fixed'):
        correct=0
        for page,site in IDS.items():
            d=json.loads((FOLDER/folder/(page+'.json')).read_text())
            assert d['script']==sha((HERE/'dev.py').read_bytes()) and d['page_id']==page and d['site']==site
            assert d['status']=='observed' and d['startedFill'] and not d['limited']
            assert d['allowed']==1 and d['lookups']==[200]
            assert hashes.setdefault(folder,d['sources'])==d['sources']
            probe=d['probe']
            assert probe['targets']==1 and not (probe['errors'] or probe['skipped'] or probe['cancelled']
                                                or probe['blocked'] or probe['otherWrites'])
            assert d['instrumented']==(folder=='before')
            if d['instrumented']:
                assert d['sources']==before and d['version']=='0.3.0'
                assert not probe['trace'][0]['changed'] and 'semantic' in probe['trace'][-1]['changed']
            else:
                assert not probe['trace'] and d['version']=='0.3.1'
            observations=d['observations']
            assert len(observations)==2 and all(r['unique'] and not r['signals'] for r in observations)
            won=all(r['selected'] and r['valid'] and not r['expanded'] and 'mousedown' in r['events']
                    for r in observations)
            assert won==(probe['claimed']=='filled')
            if not won:
                assert not any(r['selected'] or r['events'] for r in observations)
            correct+=int(won)
        result[folder]=correct
    assert result=={'before':0,'attempt':1,'fixed':2}
    assert set(hashes['attempt'])==set(hashes['fixed'])
    assert {f for f in hashes['fixed'] if hashes['fixed'][f]!=hashes['attempt'][f]}=={'engine.js'}
    return result


if __name__=='__main__':
    print('Stable menu-backed location selections per two attempts',verify())
