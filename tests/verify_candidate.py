"""Offline artifact validation. A missing release or test result is a failure."""
import hashlib
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from run_candidate import ROOT, EXT, BROWSER_SUITES, inputs, sources, read, digest

VERSION='0.3.0'
EVIDENCE=ROOT/'results/release_qa'/VERSION
ZIP=ROOT/'versions'/(VERSION+'.zip')


def release_files(path):
    with zipfile.ZipFile(path) as z:
        names=[name for name in z.namelist() if not name.endswith('/')]
        assert len(set(names))==len(names)
        assert all(name.startswith('extension/') and '..' not in Path(name).parts for name in names)
        assert z.testzip() is None
        return {n.removeprefix('extension/'):hashlib.sha256(z.read(n)).hexdigest() for n in names}


def unique(items,n):
    assert len(items)==len(set(items))==n and all(items)


def verify(folder=EVIDENCE,*,archived=True):
    if not __debug__:
        raise ValueError('Assertions are required')
    manifest=read(EXT/'manifest.json')
    expected=sources()
    assert manifest['version']==VERSION and manifest['manifest_version']==3
    assert set(manifest['permissions'])=={'activeTab','storage','scripting','sidePanel'}
    assert not manifest.get('host_permissions') and not manifest.get('content_scripts')
    assert not manifest.get('externally_connectable')
    assert not any(x.startswith('.') or x.endswith(('.env','.py','.map')) for x in expected)
    if archived:
        assert expected==release_files(ZIP),'Unpacked source differs from the candidate archive'
    lock=read(folder/'lock.json')
    assert lock['version']==VERSION and lock['sources']==expected and lock['tests']==inputs()
    assert datetime.fromisoformat(lock['finishedUTC'])>=datetime.fromisoformat(lock['startedUTC'])
    reports={}
    for suite in BROWSER_SUITES+['academic','academic_unit']:
        path=folder/(suite+'.json')
        assert lock['reports'][path.name]==digest(path),suite
        data=reports[suite]=read(path)
        if suite=='academic_unit':
            continue
        only_js=suite=='academic'
        assert data['offline'] is True and data['version']==VERSION
        assert data['sources']=={n:h for n,h in expected.items() if not only_js or n.endswith('.js')}
        assert re.match(r'^\d+\.',data['chromium' if only_js else 'browser'])
    assert set(lock['reports'])=={name+'.json' for name in reports}
    assert {x.name for x in folder.iterdir()}=={'lock.json',*lock['reports']}
    p=reports['power']
    assert p['pdfContactExtractionWithoutOverwrite'] and p['storedPdfOnlyAttachedOnExplicitClick']
    assert p['submitEventBlockedDuringFillAndGuardRemovedAfterwards']
    assert p['visits'][2]['learnedFill'] and p['visits'][3]['undoDemoted']
    files=reports['documents']['checks']
    assert set(files)==set('normal noFile ambiguity mixed hidden wrongType optional existing change remount changedSavedPdf'.split())
    for name,row in files.items():
        assert row['submits']==row['other']==0
        assert row['events']==(['resume'] if name=='normal' else [])
        assert row['sha256']==(inputs()['bench/scale/Morgan_Testwell_Resume.pdf'] if name=='normal' else None)
        assert row['combinedOffered']==(name in ['normal','noFile','change','remount','changedSavedPdf'])
    unique(reports['suggestions']['passed'],8)
    assert 'duplicate questions cannot share one association' in reports['suggestions']['passed']
    assert 'undo revokes the last explicit confirmation' in reports['suggestions']['passed']
    rec=reports['records']
    unique(rec['checks'],28)
    assert rec['attempts']==0 and {'stale','missing-unmatched','mixed-periods','menu-edited','radio-1'}<=set(rec['checks'])
    guided=reports['guided']
    unique(guided['checks'],16)
    assert guided['submitEvents']==0 and {'no_learning','correction_invalidates_old_success','manual_change',
        'new_help_text','wording_change','guide_keeps_essay_and_leaves_consent_empty'}<=set(guided['checks'])
    student=reports['student_forms']
    assert student['undo'] and student['derivedExplanation'] and student['submitEvents']==0
    unique([x['label'] for x in student['checks']],24)
    assert all(x['expected']==x['observed'] for x in student['checks'])
    assert sum(bool(x['expected']) for x in student['checks'])==13
    a=reports['academic']
    assert a['after']['audit']==a['afterUndo']['audit']==dict(submit=0,decoy=0,committed=dict(dateMenu='correct',gradeMenu='upper'))
    assert a['previewSize']==19 and a['reverted']==7 and len(a['after']['fields'])==19
    unit=reports['academic_unit']
    assert unit['counts']['trials']==unit['counts']['passed']==len(unit['results'])>=377
    assert all(d['actual']==d['expected'] for d in unit['results'])
    for n,h in unit['sources'].items():
        assert digest(ROOT/n)==h
    print('PASS',VERSION,'candidate source, permissions, PDF identity, learned suggestions, guided review, records and academics')


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--prearchive':
        verify(Path(sys.argv[2]),archived=False)
    elif len(sys.argv)==1:
        verify()
    else:
        raise SystemExit('Usage: python tests/verify_candidate.py [--prearchive DIR]')
