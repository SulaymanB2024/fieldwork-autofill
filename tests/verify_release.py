"""Check that the released source and recorded local checks agree."""
from pathlib import Path
import json,hashlib,sys,statistics,math
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench/fresh'))
sys.path.insert(0,str(ROOT/'bench/controlled'))
from analysis import sources
import evaluate as ev
def get(path):return json.loads((ROOT/path).read_text())
def main():
    v='0.2.4'
    current={str(p.relative_to(ROOT/'extension')):ev.digest(p) for p in (ROOT/'extension').rglob('*') if p.is_file()}
    archive=sources(v)
    assert current==archive
    m=get('extension/manifest.json')
    assert not m.get('host_permissions') and not m.get('content_scripts')
    assert set(m['permissions'])=={'activeTab','storage','scripting','sidePanel'}
    assert m['version']==v
    power=get('results/power/'+v+'.json')
    assert power['sources']==current and power['offline'] and power['pdfContactExtractionWithoutOverwrite']
    assert power['submitEventBlockedDuringFillAndGuardRemovedAfterwards']
    for prior in ['0.2.1','0.2.2','0.2.3']:
        assert get('results/power/'+prior+'.json')['sources']==sources(prior)
    assert power['storedPdfOnlyAttachedOnExplicitClick'] and power['visits'][2]['learnedFill'] and power['visits'][3]['undoDemoted']
    geo=get('results/geo/online.json')
    assert len(geo['checks'])==3 and all(r['passed'] for r in geo['checks'])
    for path,h in geo['sha256'].items():
        expected=sources('0.1.1')['policy.js'] if path=='extension/policy.js' else ev.digest(ROOT/path)
        assert expected==h
    edu=get('results/edu/online.json')
    assert edu['safe'] and edu['passed']==3
    for path,h in edu['hashes'].items():
        directory='tests' if path=='edu_online.py' else 'bench/edu' if path=='edu_gate.py' else 'extension'
        expected=sources('0.2.0')['policy.js'] if path=='policy.js' else ev.digest(ROOT/directory/path)
        assert expected==h
    past=get('results/speed/paired.json')
    assert past['versions']['0.2.3']==sources('0.2.3') and past['fixtures']['locked']==ev.fingerprint()
    assert len(past['pairs'])==56 and past['summary']['0.2.3']==ev.summary([p['0.2.3'] for p in past['pairs']])
    s=get('results/speed/release.json')
    assert s['fixtures']['locked']==ev.fingerprint()
    assert s['versions'][v]==archive and s['versions']['0.1.1']==sources('0.1.1')
    cases=ev.suite('dev')+ev.suite('holdout')
    assert len(s['pairs'])==len(cases)
    for idx,(c,p) in enumerate(zip(cases,s['pairs'])):
        assert tuple(p)==[('0.1.1',v),(v,'0.1.1')][idx%2]
        for r in p.values():
            assert r['case']==c['case'] and len(r['fields'])==len(c['items'])
            for f,expected in zip(r['fields'],c['items']):
                assert f['expected']==expected['expected'] and f['bucket']==expected['bucket']
            if r['complete']:
                assert not r['actions'] and not r['egress'] and r['undo'] is not False and not r.get('worker_errors')
                assert all(f['outcome'] in ['correct','preserved'] for f in r['fields'])
    for ver in s['versions']:
        rows=[r[ver] for r in s['pairs']]
        assert s['summary'][ver]==ev.summary(rows)
    both=[p for p in s['pairs'] if all(d['complete'] for d in p.values())]
    assert len(both)==s['bothStrict']['n']
    print('Installed extension, PDF, learning cycle and paired Chromium checks verified.')
if __name__=='__main__':main()
