"""Offline recurrence and personalization diagnostics on pre-scale historical evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEST = ROOT/'results/recurrence'
SUITES = ('history.py','repeated.py','leaveout.py','screen.cjs','alias.cjs')
DATA = ('results/coverage/forms.json','results/fresh/study.json','bench/intelligence/cases.cjs')
MODULES = ('policy','academic','student','learning','intelligence')
VERSION = '0.3.1'
ARCHIVE = ROOT/'versions'/(VERSION+'.zip')
digest = lambda b: hashlib.sha256(b).hexdigest()


def crosscheck(rows):
    """Check distinct controls and common sources of inflated transfer credit."""
    hist = rows['history']
    assert hist['required_known']['norm2']['rows'] == 697
    reviews = hist['required_review']['norm3']
    assert reviews['rows']==546 and reviews['recurring_rows']==29
    assert reviews['recurring_topics']==dict(authorization=17,discovery_source=8,sponsorship=4)
    assert rows['repeated']['challenge']['127']==21
    assert rows['repeated']['teach_all_known']['norm']['counts']==dict(right=563,wrong_known=1,unsupported=4)
    assert rows['leaveout']['guarded_0.57']['matched']==rows['leaveout']['fixed']['matched']==14
    assert rows['leaveout']['guarded_0.4']['matched']==16 and rows['leaveout']['loose_0.4']['prompts']==28
    screen = rows['screen']
    assert screen['known']['all']==1011 and screen['allResidual']['all']==605
    for bucket in ('known','allResidual'):
        assert screen[bucket]['screened']==0 and screen[bucket]['teachable']==0
    for name in ('standard','two','userPrefersSwappedLinks','oneContraryVote','twoContraryVotes'):
        for method,trial in rows['alias'][name]['summary'].items():
            assert trial['positive']==72 and 0<=trial['right']+trial['wrong']<=72
            if method=='hybrid':
                assert not trial['onUntaught'] and not trial['onControls']
    assert rows['alias']['userPrefersSwappedLinks']['summary']['static']['wrong']==10


def experiment(development=False):
    if not __debug__:
        raise ValueError('Keep Python assertions enabled')
    sources = [HERE/p for p in SUITES] + [HERE/'replay.py'] + [ROOT/p for p in DATA]
    files = {p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in sources}
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        ext = folder/'extension'
        ext.mkdir()
        if development:
            for k in MODULES:
                (ext/(k+'.js')).write_bytes((ROOT/'extension'/(k+'.js')).read_bytes())
        else:
            evidence = ROOT/'results/release_qa'/VERSION/'lock.json'
            checks = json.loads(evidence.read_text())
            with ZipFile(ARCHIVE) as package:
                for k in MODULES:
                    name = k+'.js'
                    body = package.read('extension/'+name)
                    assert digest(body)==checks['sources'][name]
                    (ext/name).write_bytes(body)
            for path in (ARCHIVE,evidence):
                files[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
        rows = {}
        for suite in SUITES:
            program = ['node'] if suite.endswith('.cjs') else [sys.executable,'-B']
            cmd = [*program,str(HERE/suite)]
            subprocess.run(cmd,check=True,cwd=folder,stdout=subprocess.DEVNULL,
                env=dict(os.environ,RECURRENCE_EXTENSION=str(ext),PYTHONHASHSEED='0'))
            key = suite.split('.')[0]
            rows[key] = json.loads((folder/(key+'.json')).read_text())
        crosscheck(rows)
    rows['provenance'] = dict(inputs=files,history='127 distinct employers from the prior public study',
        candidate=VERSION, synthetic='Authored prompts, with alternative website and portfolio preferences',
        caveat='Retrospective only. No browser timing, no real-user training, no live application results.')
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    for name in ('development','write','verify'):
        mode.add_argument('--'+name,action='store_true')
    args=parser.parse_args()
    rows=experiment(args.development)
    if not args.development:
        DEST.mkdir(exist_ok=True, parents=True)
        for key,record in rows.items():
            path = DEST/(key+'.json')
            body = json.dumps(record,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n'
            if args.write and not path.exists():
                with path.open('x') as f:
                    f.write(body)
            assert path.read_text()==body, path.name
    print('Checked',len(SUITES),'offline exercises. Third and later exact prompts per 20 employers',
          round(rows['repeated']['challenge']['20'],3))


if __name__=='__main__':
    main()
