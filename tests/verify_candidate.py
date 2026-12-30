"""Offline artifact validation. A missing release or test result is a failure."""
import hashlib
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from run_candidate import ROOT, EXT, BROWSER_SUITES, inputs, sources, read, digest, replay
import calendar_cases
import chronology
import academic_context
import drafts
import choices_ui
import contact_paths
import frame_undo

VERSION='0.3.3'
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


def previous():
    """The reviewed package is a historical benchmark, even after replacing the active sources."""
    archives={
        '0.3.0':('2f057852bcf5bf07c14b70968ef00ffa208810e90ab16874863fce87562908bc',
                 '2fd72ecef4141f023f29bbae7d077d9683e2da13155fedee834b11d30e3dd14f',8),
        '0.3.1':('77010dc82e1e849b7ae1cdde1cfcb92a8b87c666a4d57f9160b05ba703c1d8b7',
                 '2e408de9cb8f5cf180cfac67612b481649dac22bfb9156542417d87bb8df2828',14),
        '0.3.2':('c8796a9a2f5f3bb2961b0888fd3fdf6b02ffd0f2c5ee970cf37df49f1e1bbdf8',
                 'a58e2d00d13885b23dc6b7e31118215fa818fc1f311234d63b99b3ca43eb0d9c',14),
    }
    for version,(archive,proof,n) in archives.items():
        old=ROOT/'versions'/(version+'.zip')
        folder=ROOT/'results/release_qa'/version
        assert digest(old)==archive and digest(folder/'lock.json')==proof
        lock=read(folder/'lock.json')
        assert lock['version']==version and lock['sources']==release_files(old)
        assert len(lock['reports'])==n
        assert {f.name for f in folder.iterdir()}=={'lock.json',*lock['reports']}
        for name,h in lock['reports'].items():
            assert digest(folder/name)==h


def verify(folder=EVIDENCE,*,archived=True):
    if not __debug__:
        raise ValueError('Assertions are required')
    previous()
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
    for suite in BROWSER_SUITES+['profile','windows','academic','academic_unit','review']:
        path=folder/(suite+'.json')
        assert lock['reports'][path.name]==digest(path),suite
        data=reports[suite]=read(path)
        if suite=='academic_unit':
            continue
        only_js=suite=='academic'
        assert data['offline'] is True and data['version']==VERSION
        assert data['sources']=={n:h for n,h in expected.items() if not only_js or n.endswith('.js')}
        if suite=='review':
            replay.history()
            evaluated=replay.parse(data['transcript'])
            assert all(data[k]==v for k,v in evaluated.items())
            assert evaluated['cases']==evaluated['passed']==59
            continue
        assert re.match(r'^\d+\.',data['chromium' if only_js else 'browser'])
    assert set(lock['reports'])=={name+'.json' for name in reports}
    assert {x.name for x in folder.iterdir()}=={'lock.json',*lock['reports']}
    for suite,module,count in [('academic_context',academic_context,51),('drafts',drafts,23),
                               ('choices_ui',choices_ui,17),('contact_paths',contact_paths,45),
                               ('frame_undo',frame_undo,12)]:
        cases=reports[suite]['checks']
        assert len(cases)==count and set(cases)==set(module.CASES),suite
        for name,row in cases.items():
            assert row['passed'] is True and module.correct(name,row),(suite,name)
    checks=reports['profile']['checks']
    windows=reports['windows']['checks']
    dates=reports['calendar_cases']['checks']
    jobs=reports['chronology']['checks']
    responses={k:expected for k,_,_,expected,_ in chronology.examples()}
    assert len(jobs)==105 and jobs.keys()==responses.keys()
    assert jobs['ordinal-012']['after']==['South'] and jobs['ordinal-repeat-employer']['after']==['']
    for name,case in jobs.items():
        assert case['passed'] is True and chronology.check(case,responses[name]),name
    assert jobs['012-third']['after']==['West'] and jobs['012-before']['after']==['South']
    assert len(dates)==49 and dates.keys()==calendar_cases.CASES.keys()
    for name,case in dates.items():
        assert case['passed'] is True and calendar_cases.correct(name,case),name
    assert not dates['picker']['events'] and not dates['completion-picker']['events']
    assert dates['year-menu-confirmed']['result'][0]['status']=='filled'
    assert dates['year-menu-search']['result'][0]['status']=='review'
    city=reports['locations']['checks']
    modes='normal new-owner other-person outside-instruction help-added specific-aria existing manual-edit focus-loss duplicate'.split()
    assert set(city)=={s+'-'+m for s in ('ashby','lever') for m in modes}|{
        'ashby-portal','ashby-portal-other','ashby-portal-removed','ashby-hidden-start'}
    for item,case in city.items():
        expected = int(item.endswith('-normal') or item=='ashby-portal')
        observed,claim = case['observed'],case['receipt']
        assert case['passed'] is True and observed['offline'] and not observed['submits']
        assert not claim['errors'] and not claim['blocked']
        assert claim['filled']==len(observed['chosen'])==expected
        if expected:
            assert observed['value']==observed['chosen'][0] and observed['value'].startswith('Boston, ')
        elif item.endswith('-manual-edit'):
            assert observed['value']=='Edited response'
        elif item.endswith('-existing'):
            assert observed['value']=='Existing response' and not observed['queries']
        else:
            assert not observed['value']
    assert set(windows)==set('delete-stable-identity concurrent-toggle concurrent-forget different-person-forget different-person-reset different-person-view current-forget'.split())
    assert all(passed is True for passed in windows.values())
    assert len(checks)==27 and all(passed is True for passed in checks.values())
    assert set('selection-local-only selection-add-blank selection-shows-owner selection-switch-firstName selection-switch-email selection-discard selection-stale-file'.split())<=checks.keys()
    assert set('save-firstName save-lastName save-email save-fullName stale-save stale-reset stale-changed late hiddenAttachment existingNative removeText clean'.split())<=checks.keys()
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
    unique(rec['checks'],47)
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
    assert unit['counts']['trials']==unit['counts']['passed']==len(unit['results'])>=383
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
