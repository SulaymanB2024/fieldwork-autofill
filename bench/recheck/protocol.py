"""A separately pinned rerun on the original employers, with no new tuning split.

Reuse the original cold trial, panel trial and time estimators. Isolate the
historical modules so changing version and output constants for this study
cannot alter the original survey, its reproducibility, or either test suite.
"""
import argparse
import asyncio
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BENCH = ROOT/'bench'
sys.path[:0] = [str(BENCH/'scale'), str(ROOT)]
from run import config, dump, digest_file, read
from study import OLD, NEW, require, frozen

CANDIDATE = '0.3.1'
VERSIONS = (OLD, CANDIDATE)
OUTPUT = ROOT/'results/recheck'
PANEL = OUTPUT/'panel'
PLAN = HERE/'plan.json'
REGISTRATION = HERE/'registration.json'
PANEL_MODULE = BENCH/'panel_time/panel_trials.py'
ANALYSIS = BENCH/'panel_time/analyze.py'
TIME = BENCH/'scale/student_time.py'


def isolated(source, **constants):
    """Separate namespace. No rewriting source text or altering original imports."""
    spec = importlib.util.spec_from_file_location('recheck_' + source.stem, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in constants.items():
        require(hasattr(module, name), 'Missing parameter ' + name)
        setattr(module, name, value)
    return module


def runner():
    module = isolated(PANEL_MODULE, NEW=CANDIDATE, REPORT=PANEL, LOCAL=HERE)
    original_lock = module.locked_plan
    module.locked_plan = lambda: original_lock() | {'registration':digest_file(REGISTRATION)}
    return module


def analysis():
    module = isolated(ANALYSIS, NEW=CANDIDATE, VERSIONS=VERSIONS)
    module.analyze = lambda: module._report(*module._load(runner()))
    return module


def costs():
    return isolated(TIME, NEW=CANDIDATE, VERSIONS=VERSIONS, PANEL_DIR=PANEL,
                    DEST=OUTPUT/'student-time.json', ui=analysis())


def plan():
    original = isolated(PANEL_MODULE)
    expected = read(original.LOCAL/'plan.json')
    require(expected == original.choose(), 'Original panel plan changed')
    # Same openings and order. Only the candidate identifier may change.
    for pair in expected['plan']:
        pair['order'] = [CANDIDATE if v==NEW else v for v in pair['order']]
    require(runner().choose()==expected, 'The new runner changed the schedule')
    return expected


def registration():
    names = [Path(__file__), PLAN, HERE/'results.py', PANEL_MODULE, ANALYSIS, TIME, BENCH/'panel_time/plan.json',
             BENCH/'scale/freeze.json', BENCH/'scale/study.py', BENCH/'scale/contrast.py',
             BENCH/'scale/crosscheck.py', BENCH/'scale/workday_followup.py',
             BENCH/'scale/workday_fields.py', BENCH/'scale/workday_report.py',
             BENCH/'time_saved/model.py']
    return dict(baseline=OLD, previous=NEW, candidate=CANDIDATE,
                historical={v:config(v)['archive'] for v in (OLD,NEW)},
                protocol=config(OLD)['protocol'],
                files={p.relative_to(ROOT).as_posix():digest_file(p) for p in names},
                attemptedDraw=584, accessible=573, primary=311, additional=262,
                design='Revisit the original sealed openings with the same grading and complete failure accounting. '
                       'Preserve timeouts and guard failures. No replacement draws.',
                panel='60 matched, original ordering, different candidate. Separate 0.2.4 repetitions. No PDFs.',
                workday='Only the two original guest screens. No advancement.',
                primaryOutcome='Net modeled student time saved per primary reachable form, including unsuccessful starts.',
                safeguards='Show incorrect, unstable and unexpected edits, signed timing losses, file failures, '
                           'and strict local end-to-end counts alongside any gain. No employer acceptance claim.')


def check(require_candidate=True):
    require(__debug__, 'Run with assertions enabled')
    require(read(PLAN)==plan() and read(REGISTRATION)==registration(), 'Recheck preregistration changed')
    if require_candidate:
        frozen(False)
        cfg = config(CANDIDATE)
        lock = read(ROOT/'results/release_qa'/CANDIDATE/'lock.json')
        require(cfg['protocol']==config(OLD)['protocol'] and lock['version']==CANDIDATE and
                cfg['source']==lock['sources'], 'Candidate does not match the tested package')
        for name, digest in lock['reports'].items():
            require(digest_file(ROOT/'results/release_qa'/CANDIDATE/name)==digest, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['register','check-plan','check','panel','workday'])
    action = parser.parse_args().action
    if action=='register':
        require(not PLAN.exists() and not REGISTRATION.exists(), 'Already registered')
        dump(PLAN, plan())
        dump(REGISTRATION, registration())
    check(action not in ('register','check-plan'))
    if action=='panel':
        asyncio.run(runner().run(SimpleNamespace(pilot=None)))
    if action=='workday':
        import workday_followup
        asyncio.run(workday_followup.measure(CANDIDATE))
        workday_followup.verify(CANDIDATE)
    print('Verified safety study', action, CANDIDATE)
