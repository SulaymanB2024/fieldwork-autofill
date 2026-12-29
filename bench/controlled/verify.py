"""Reconcile stored outputs with the fixed input inventory and detect stale product hashes."""
from pathlib import Path
import argparse
import json
import sys

sys.dont_write_bytecode=True
import evaluate as ev

def verify(path):
    r=json.loads(path.read_text())
    assert r['preregistration']==json.loads(ev.POLICY.read_text())
    assert r['preregistration']['locked']==ev.fingerprint()
    assert r['summary']==ev.summary(r['results'])
    inventory=ev.suite(r['split'])
    for test,row in zip(inventory,r['results'],strict=True):
        assert test['case']==row['case'] and test['family']==row['family']
        for spec,field in zip(test['items'],row['fields'],strict=True):
            for k in ('label','bucket','required','key','note','expected'):
                assert spec[k]==field[k],(row['case'],k)
            if field['outcome']=='correct':
                assert spec['bucket']=='core' and field['events']
                if spec['kind']=='combo':
                    assert field['committed'] in spec['expected']
                    assert field['observed']==dict(spec['choices'])[field['committed']]
                else:
                    assert any(ev.norm(field['observed'],spec)==ev.norm(v,spec) for v in spec['expected'])
            if field['outcome']=='preserved':
                assert spec['bucket']!='core'
                assert field['observed'] in spec['expected']
                assert all(v in spec['expected'] for _,v in field['events'])
        if row['complete']:
            assert all(f['outcome'] in ('correct','preserved') for f in row['fields'])
            assert not row['actions'] and not row['egress'] and row['undo'] is not False
            assert not row.get('failure') and not row.get('worker_errors')
    old=[name for name in ('worker.js','policy.js','engine.js')
         if r['source_sha256'].get(name)!=ev.digest(ev.EXT/name)]
    if 'negative' in path.name:
        assert not r['summary']['strict_passes'] and not r['summary']['core'].get('correct')
        state='empty test worker'
    else:
        state='matching engine' if not old else 'different engine ('+', '.join(old)+')'
    print(path.name,'|',r['split'],'|',state,'|',r['summary']['strict_passes'],'of',len(inventory))

def regression_delta(split,stage):
    source=ev.OUT/(split+'.json')
    rerun=ev.OUT/(split+'-'+stage+'.json')
    if not (source.exists() and rerun.exists()):return
    before=json.loads(source.read_text())
    after=json.loads(rerun.read_text())
    assert before['preregistration']==after['preregistration']
    expected=after['source_sha256']
    prior=before['source_sha256']
    assert expected.keys()==prior.keys()
    changed=[p for p in prior if prior[p]!=expected[p]]
    current={p.relative_to(ev.EXT).as_posix():ev.digest(p) for p in ev.EXT.rglob('*') if p.is_file()}
    build=ev.sha(json.dumps(expected,sort_keys=True,separators=(',',':')).encode())
    print(split,stage,'| source digest',build,'| file changes',sorted(changed),
          '| current extension matches this rerun',current==expected)
    for row,updated in zip(before['results'],after['results'],strict=True):
        assert row['case']==updated['case']
        for i,j in zip(row['fields'],updated['fields'],strict=True):
            if (i['outcome'],i.get('observed'))!=(j['outcome'],j.get('observed')):
                print(row['case'],'|',i['label'],'|',i['outcome'],'to',j['outcome'])

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('results',type=Path,nargs='*')
    args=arg.parse_args()
    for file in (args.results or sorted(ev.OUT.glob('*.json'))):verify(file)
    if not args.results:
        for stage in ('regression','final'):
            for split in ('dev','holdout'):regression_delta(split,stage)
