"""Compare synthetic preview behavior from archived builds. No browsing or applicant data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import os
import subprocess
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'results/academic_context'
GROUPS={'authored':248,'pairs':72}
BASE='0.3.2'
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def run(version):
    require(re.fullmatch(r'\d+\.\d+\.\d+',version),'Expected a measured version')
    candidate=ROOT/'versions'/(version+'.zip')
    proof=ROOT/'results/release_qa'/version/'lock.json'
    key=read(proof)
    scripts={p.name:digest(p) for p in [Path(__file__),HERE/'runner.cjs',HERE/'cases.cjs',HERE/'pairs.cjs']}
    studies={}
    with tempfile.TemporaryDirectory() as t:
        src=Path(t)/'extension'
        with ZipFile(candidate) as z:
            require(all(k.startswith('extension/') and '..' not in Path(k).parts for k in z.namelist()),
                    'Malformed archive')
            z.extractall(t)
        require(read(src/'manifest.json')['version']==version==key['version'],'Version changed')
        require(key['sources']=={p.relative_to(src).as_posix():digest(p) for p in src.rglob('*') if p.is_file()},
                'Archive and QA disagree')
        for study,n in GROUPS.items():
            out=Path(t)/(study+'.json')
            subprocess.run(['node',str(HERE/'runner.cjs'),str(src),str(out)],env=os.environ|dict(
                PROBES=study,STRICT='0'),check=True,stdout=subprocess.DEVNULL)
            data=studies[study]=read(out)
            rows=data['results']
            require(len({r['case']['idCase'] for r in rows})==len(rows)==n==data['totals']['n'],'Case set changed')
            for row in rows:
                actual=row['actual']
                expected=row['case']['expected']
                correct=(actual['status']==expected['status'] and actual['value']==expected['value'])
                require(correct==(row['result']=='pass'),'Incorrect result label')
    return dict(method='Fixed synthetic date and profiles. Preview status and proposed string or option label. '
                       'These adversarial prompts do not estimate live prevalence. No form writes.',
                version=version,archive=digest(candidate),proof=digest(proof),tests=scripts,studies=studies)


def record(v,verify):
    evidence=run(v)
    document=json.dumps(evidence,separators=(',',':'),sort_keys=True,ensure_ascii=False)+'\n'
    dest=OUT/(v+'.json')
    if verify or dest.exists():
        require(dest.read_text()==document,'Stale '+v+' evidence')
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('x') as out:
            out.write(document)
    for title,group in evidence['studies'].items():
        print(v,title,group['totals'])
    return evidence


def compare(a,b):
    require(a['tests']==b['tests'],'Test mismatch')
    for name in GROUPS:
        for baseline,now in zip(a['studies'][name]['results'],b['studies'][name]['results'],strict=True):
            require(baseline['case']==now['case'],'Different inputs')
            if baseline['result']=='pass' and now['result']!='pass':
                print('Regressed',name,now['case']['idCase'])
        scores=b['studies'][name]['totals']
        require(not any(scores[k] for k in ['unsafe','wrong','status']),'Unexpected autofill plan in '+name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.version==BASE:
        record(BASE,args.verify)
    else:
        compare(record(BASE,True),record(args.version,args.verify))
