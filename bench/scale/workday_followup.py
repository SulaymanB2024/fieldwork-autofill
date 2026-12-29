"""Predeclared supplemental check of partial and confirmed Workday guest screens.

Some pages render the address ahead of the legal-name controls. Give those
unresolved guest views one longer pass, separate from the locked 60-page study.
No account, save, application advancement, upload or submission action.
"""
import argparse
import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile

from workday_check import (OUT, ROOT, WD, TEMP, panel, read, resolved, save, guest, sha)


def cohort():
    return [r for r in resolved().values() if r['status'] in ('possible_guest_form','guest_form')]


def archive(version):
    path=ROOT/'versions'/(version+'.zip')
    assert path.parent.resolve()==(ROOT/'versions').resolve()
    return path


def challenge(version):
    return {'pages':[t['page_id'] for t in cohort()],'scorer':sha(WD/'guest.py'),
            'wait':85,'guard':sha(WD.parent/'live/guard.js'),'runner':sha(Path(__file__)),
            'version':version,'source':sha(archive(version)),'profile':sha(guest.PROFILE)}


async def measure(version):
    folder=OUT/('followup-'+version)
    folder.mkdir(exist_ok=True)
    lock=challenge(version)
    if (folder/'lock.json').exists():
        assert read(folder/'lock.json')==lock
    else:
        save(folder/'lock.json',lock)
    os.environ.update(WORKDAY_WAIT_SECONDS=str(lock['wait']),WORKDAY_GUEST_ONLY='1')
    TEMP.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        session=Path(tmp)
        with zipfile.ZipFile(archive(version)) as z:
            z.extractall(session)
        save(session/'panel.json',panel)
        guest.HERE=session
        guest.ROOT=session
        guest.OUT=folder
        for pid in lock['pages']:
            if not (folder/(pid+'.json')).exists():
                await guest.main(pid,pid)


def verify(version):
    folder=OUT/('followup-'+version)
    lock=read(folder/'lock.json')
    assert lock==challenge(version)
    with zipfile.ZipFile(archive(version)) as z:
        src={Path(k).name:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.endswith('.js')}
    rows=[]
    for pid in lock['pages']:
        t=read(folder/(pid+'.json'))
        assert t['page_id']==pid and t['source']==src
        assert t['first_step_only'] and not t['issued_next'] and not t['contacted_employer_with_data']
        assert t['profile_digest']==lock['profile'] and t['scorer_digest']==lock['scorer']
        if t['applicant_data_entered']:
            assert t['sameDocument'] and t['offline'] and not (t['newResponses'] or t['advanceAttempts'] or t['submitAttempts'])
        score=guest.score(t)
        assert set(score.pop('unplannedChanges'))==set(t['score']['unplannedChanges'])
        assert all(t['score'][k]==v for k,v in score.items())
        rows.append({k:t.get(k) for k in ('page_id','status','workerMs','score')})
    return rows


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('version',choices=['0.2.4','0.3.0'])
    ap.add_argument('--run',action='store_true')
    a=ap.parse_args()
    if a.run:
        asyncio.run(measure(a.version))
    print(verify(a.version))
