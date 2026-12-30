"""Run the installed release checks offline and collect source-bound evidence.

Run in a new directory. The release verifier accepts only a complete, consistent set.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bench.reviewer import replay
EXT=ROOT/'extension'
BROWSER_SUITES=['power','documents','suggestions','records','student_forms','guided','locations','calendar_cases',
                'chronology','academic_context','drafts','choices_ui','contact_paths','frame_undo']
SAFETY=['tests/safety/profile.py','tests/safety/windows.py']
REVIEW=['bench/reviewer/replay.py',*(str(p.relative_to(ROOT)) for p in sorted(replay.FIXTURES.glob('*.py')))]
ACADEMIC=['bench/academic/browser.py','bench/academic/check.cjs']
INPUTS=['tests/run_candidate.py',*('tests/'+s+'.py' for s in BROWSER_SUITES),*ACADEMIC,*SAFETY,*REVIEW,
        'bench/navigation/browser.py','bench/navigation/protocol.py','bench/scale/Morgan_Testwell_Resume.pdf']
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
now=lambda:datetime.now(timezone.utc).isoformat()


def sources():
    return {str(f.relative_to(EXT)):digest(f) for f in sorted(EXT.rglob('*')) if f.is_file()}


def inputs():
    return {f:digest(ROOT/f) for f in INPUTS}


def collect(out):
    assert __debug__, 'QA requires Python assertions'
    src=sources()
    manifest=read(EXT/'manifest.json')
    version=manifest['version']
    meta=dict(version=version,sources=src,tests=inputs(),startedUTC=now(),reports={})
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory() as scratch:
        temp=Path(scratch)
        env={**os.environ,'FIELDWORK_EXTENSION':str(EXT),'FIELDWORK_OUTPUT':scratch,
             'FIELDWORK_ACADEMIC_OUTPUT':str(temp/'checks.json'),'PYTHONDONTWRITEBYTECODE':'1'}
        for suite in [*BROWSER_SUITES,'profile','windows','academic','academic_unit','review']:
            assert sources()==src and inputs()==meta['tests']
            print('Checking',suite,flush=True)
            if suite=='review':
                replay.history()
                cmd=[sys.executable,'-B','scripts/reap.py',sys.executable,'-B','tests/review/run.py']
                proc=subprocess.run(cmd,cwd=ROOT,env=env,check=False,text=True,stdout=subprocess.PIPE)
                data=dict(version=version,sources=src,offline=True,transcript=proc.stdout,**replay.parse(proc.stdout))
                assert not proc.returncode and not data['failed'],data['failed']
            elif suite=='academic_unit':
                subprocess.run(['node',ACADEMIC[1],'--write'],cwd=ROOT,env=env,check=True)
                data=read(temp/'checks.json')
            else:
                script={'academic':ACADEMIC[0], 'profile':SAFETY[0], 'windows':SAFETY[1]}.get(suite,'tests/'+suite+'.py')
                cmd=[sys.executable,'-B','scripts/reap.py',sys.executable,'-B',script]
                env['FIELDWORK_OUTPUT']=str(temp/suite)
                if suite in ('profile','windows'):
                    (temp/suite).mkdir()
                    cmd+=['--source',str(EXT),'--out',str(temp/suite/(version+'.json'))]
                proc=subprocess.run(cmd,cwd=ROOT,env=env,check=True,text=True,
                                    stdout=subprocess.PIPE if suite=='academic' else None)
                data=json.loads(proc.stdout) if suite=='academic' else read(temp/suite/(version+'.json'))
                assert data['version']==version and data['offline']
                expected={k:v for k,v in src.items() if k.endswith('.js')} if suite=='academic' else src
                assert data['sources']==expected
            f=out/(suite+'.json')
            f.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
            meta['reports'][f.name]=digest(f)
    assert sources()==src and inputs()==meta['tests']
    meta['finishedUTC']=now()
    (out/'lock.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('PASS',version,'offline Chrome candidate checks',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    collect(args.destination.resolve())
