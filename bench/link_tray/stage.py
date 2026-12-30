"""Validate a disposable overlay against the exact 0.3.3 sources and run Node contracts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'versions/0.3.3.zip'
ARMS={'link-tray': HERE, 'program-select': HERE.parent/'program_select'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(folder):
    return {p.relative_to(folder).as_posix():digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def prepare(work,arm,base=BASE):
    folder=ARMS[arm]
    lock=json.loads((folder/'sources.json').read_text())
    original=work/'original'
    if base.is_dir():
        shutil.copytree(base,original)
    else:
        with ZipFile(base) as z:
            names=[n for n in z.namelist() if not n.endswith('/')]
            if sorted(names)!=sorted('extension/'+k for k in lock['base']):
                raise ValueError('Unexpected archive inventory')
            z.extractall(work)
        (work/'extension').rename(original)
    if tree(original)!=lock['base']:
        raise ValueError('Use the exact development snapshot a4b55ba or the 0.3.3 archive')
    trial=work/'extension'
    shutil.copytree(original,trial)
    patch=folder/(arm+'.patch')
    subprocess.run(['patch','--batch','--forward','--fuzz=0','-s','-p1','-i',str(patch)],cwd=work,check=True)
    if tree(trial)!=lock['base']|lock['changes']:
        raise ValueError('Prototype files changed')
    return original,trial


def checks(arm,base):
    folder=ARMS[arm]
    with tempfile.TemporaryDirectory() as d:
        original,trial=prepare(Path(d),arm,base)
        for file in ('engine.js','panel.js','worker.js'):
            subprocess.run(['node','--check',trial/file],check=True)
        env={**os.environ,'BASE_EXT':str(original),'FIELDWORK_STUDENT':str(ROOT)}
        if arm=='link-tray':
            subprocess.run(['node',ROOT/'bench/drafts/contract.cjs',trial],env=env,check=True)
        test=folder/('tests.cjs' if arm=='link-tray' else 'test.cjs')
        subprocess.run(['node',test,trial],env=env,check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arm',choices=list(ARMS))
    p.add_argument('--base',default=BASE,type=Path)
    args=p.parse_args()
    checks(args.arm,args.base)
