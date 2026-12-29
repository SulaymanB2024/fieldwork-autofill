"""Detect policy coverage changes on development contact labels, with no applicant or trial data."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'bench/scale'))
from study import HERE, PANEL, digest_file, emit, frozen, partition, require

KEYS = set('city email phone location schoolEmail state country phoneCountry countryPhone cityCountry locationCountry'.split())
VERSIONS = ('0.3.0', '0.3.1')
ENGINE = """
const vm = require('node:vm'), fs = require('node:fs');
const {code,cases} = JSON.parse(fs.readFileSync(0,'utf8'));
const context=vm.createContext({});
vm.runInContext(code,context);
const classified = cases.map(q=>{
  const r=context.FWPolicy.classify({label:q.label,kind:q.combo?'combo':q.type});
  return {policy:r.policy,key:r.key};
});
process.stdout.write(JSON.stringify(classified));
"""


def run(development, verify):
    _, keys = frozen(True)
    cases = [dict(page=t['page_id'], uid=q['uid'], type=q['type'], label=q['label'], combo=q['combo'])
             for t in PANEL if partition(t)=='dev' for q in keys.get(t['page_id'],[]) if q['key'] in KEYS]
    require(len(cases)==307, 'Development contact population changed')
    hashes,results={},{}
    for v in VERSIONS:
        if development and v==VERSIONS[1]:
            body=(ROOT/'extension/policy.js').read_bytes()
        else:
            with ZipFile(ROOT/'versions'/(v+'.zip')) as z:
                body=z.read('extension/policy.js')
        hashes[v]=hashlib.sha256(body).hexdigest()
        data=json.dumps(dict(code=body.decode(),cases=cases))
        answers=json.loads(subprocess.check_output(['node','-e',ENGINE],input=data,text=True))
        require(len(answers)==len(cases),'Incomplete classification')
        results[v]=answers
    a,b=VERSIONS
    changes=[dict(page=case['page'], uid=case['uid'], before=left, after=right)
             for case,left,right in zip(cases,results[a],results[b],strict=True) if left!=right]
    report=dict(controls=len(cases), pages=len({c['page'] for c in cases}),
                changed=len(changes),changes=changes,policyDigests=hashes,
                method='Label and input kind only. Development employers including repeat openings. '
                       'Measures policy stability, not correctness, coverage on test employers or actual writes.',
                counts={v:dict(Counter(x['policy'] for x in answers)) for v,answers in results.items()},
                script=digest_file(Path(__file__)),key=digest_file(HERE/'key.json'))
    if not development:
        emit(ROOT/'results/recheck/contact.json',report,verify)
    print(report['controls'],'labels',report['counts'],'changed',len(changes))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--development',action='store_true')
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--write',action='store_true')
    args=parser.parse_args()
    run(args.development,args.verify)
