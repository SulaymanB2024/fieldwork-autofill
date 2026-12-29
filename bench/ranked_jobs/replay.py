"""Reproduce past rank assignments offline, then compare the new candidate's QA."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
import chronology as cases
from verify_candidate import release_files, previous
BASE='0.3.1'
NEXT='0.3.2'
FIXTURES=['tests/chronology.py','tests/records.py','tests/calendar_cases.py','bench/ranked_jobs/replay.py']
DEST=ROOT/'results/ranked_jobs'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
zipfile_for=lambda v:ROOT/'versions'/(v+'.zip')


def observed(r,version):
    assert r['version']==version and r['sources']==release_files(zipfile_for(version))
    checks=r['checks']
    tests=list(cases.ordinal_examples())
    assert len(tests)==len({x[0] for x in tests})==20
    checked={}
    for name,_,_,want,_ in tests:
        item=checks[name]
        assert item['offline'] is True and item['submits']==0
        passed=cases.check(item,want)
        assert passed is item['passed']
        checked[name]=dict(expected=want,observed=item['after'],passed=passed,
                           unexpectedWrites=sum(not v or v!=want[i] for i,v in item['events']))
    return dict(cases=len(checked),passed=sum(x['passed'] for x in checked.values()),
                eventsToIncorrectValues=sum(x['unexpectedWrites'] for x in checked.values()),
                archive=sha(zipfile_for(version)),answers=checked)


def save(path,data,verify=False):
    body=json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n'
    if verify or path.exists():
        assert path.read_text()==body
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('x') as fd:
            fd.write(body)


def metadata():
    return {p:sha(ROOT/p) for p in FIXTURES}


def collect():
    path=DEST/(BASE+'.json')
    assert not path.exists()
    expected=release_files(zipfile_for(BASE))
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        with zipfile.ZipFile(zipfile_for(BASE)) as z:
            for n in expected:
                z.extract('extension/'+n,folder)
        original=cases.EXT,cases.examples
        try:
            cases.EXT=folder/'extension'
            cases.examples=cases.ordinal_examples
            raw=asyncio.run(cases.run())
        finally:
            cases.EXT,cases.examples=original
    assert set(raw['checks'])==set(x[0] for x in cases.ordinal_examples())
    counts=observed(raw,BASE)
    save(path,dict(raw=raw,fixtures=metadata(),summary=counts))
    print(BASE,counts['passed'],'of',counts['cases'],'passed')


def compare(verify):
    initial=read(DEST/(BASE+'.json'))
    baseline=observed(initial['raw'],BASE)
    assert baseline==initial['summary'] and initial['fixtures']==metadata()
    folder=ROOT/'results/release_qa'/NEXT
    proof=read(folder/'lock.json')
    assert proof['reports']['chronology.json']==sha(folder/'chronology.json')
    for source in FIXTURES[:3]:
        assert proof['tests'][source]==sha(ROOT/source)
    candidate=observed(read(folder/'chronology.json'),NEXT)
    save(DEST/'comparison.json',dict(baseline=baseline,candidate=candidate,
        fixtures=metadata(),method='Same 20 authored cases, offline Chromium. Logged input events count even when later corrected.'),verify)
    print(BASE,baseline['passed'],NEXT,candidate['passed'],'of',candidate['cases'])
    assert candidate['passed']==20 and not candidate['eventsToIncorrectValues']


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['collect','write','verify'])
    action=parser.parse_args().action
    previous()
    if action=='collect':
        collect()
    else:
        compare(action=='verify')
