"""How often could the two-program chooser have enough inputs to be considered?"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INVENTORY=ROOT/'bench/scale/key.json'
ARCHIVE=ROOT/'versions/0.3.1.zip'
REPORT=ROOT/'results/programs/estimate.json'
KEYS={'school','major','degree','gpa'}
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def count(rows,required=True,native=True):
    sets=Counter()
    controls=0
    for questions in rows:
        keys={q['key'] for q in questions if q.get('key') in KEYS
              and (not required or q['required'])
              and (not native or (not q['combo'] and q['type'] in ('text','select','select-one')))}
        if 'school' in keys and len(keys)>1:
            sets['+'.join(sorted(keys))]+=1
            controls+=len(keys)
    return dict(openings=sum(sets.values()),distinctFactsWithinPage=controls,patterns=dict(sets))


def project():
    if digest(ARCHIVE)!='77010dc82e1e849b7ae1cdde1cfcb92a8b87c666a4d57f9160b05ba703c1d8b7':
        raise ValueError('Expected the pinned 0.3.1 archive')
    originals=json.loads((ROOT/'bench/scale/freeze.json').read_bytes())
    assert originals['bench/scale/key.json']==digest(INVENTORY)
    rows=list(json.loads(INVENTORY.read_bytes()).values())
    assert len(rows)==573
    with tempfile.TemporaryDirectory() as folder:
        env={**os.environ,'TZ':'UTC','FIELDWORK_PROGRAM_SOURCE':folder}
        with ZipFile(ARCHIVE) as data:
            for file in ('policy.js','student.js','academic.js'):
                (Path(folder)/file).write_bytes(data.read('extension/'+file))
        tests=subprocess.check_output(['node',HERE/'test.cjs'],text=True,env=env).splitlines()
        assert len(tests)==6 and all(x.startswith('Passed ') for x in tests)
        model=json.loads(subprocess.check_output(['node',HERE/'study.cjs','--json'],env=env))
    files=sorted(HERE.glob('*.cjs'))+[Path(__file__),ARCHIVE,INVENTORY]
    return dict(sources={p.relative_to(ROOT).as_posix():digest(p) for p in files},
                method='The model counts authored gestures. Exposure counts come from the original blank-page key only.',
                assumptions='Distinct school plus at least one major, degree or GPA anywhere on the same form. '
                            'Unknown grouping, profile ambiguity, section wording, existing entries and menu matches. '
                            'Native is a necessary screen within this inventory. It is not the count of eligible applications.',
                denominator=len(rows),authored=model,tests=tests,requiredPlain=count(rows),
                requiredAnyType=count(rows,native=False),includingOptionalPlain=count(rows,required=False),
                includingOptionalAnyType=count(rows,required=False,native=False))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=cli.parse_args()
    if not __debug__:
        raise ValueError('Assertions required')
    data=project()
    body=json.dumps(data,indent=2,sort_keys=True)+'\n'
    if args.verify or REPORT.exists():
        assert REPORT.read_text()==body
    else:
        REPORT.parent.mkdir(parents=True,exist_ok=True)
        with REPORT.open('x') as f:
            f.write(body)
    print('Required plain co-occurrence',data['requiredPlain']['openings'],'of',data['denominator'])
