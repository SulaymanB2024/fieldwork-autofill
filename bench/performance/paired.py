"""Offline, one-browser, matched MV3 trials for Fieldwork. No employer traffic."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'bench' / 'controlled'))
import evaluate as ev  # noqa: E402

BASELINE = '0.2.4'
CANDIDATE = 'candidate'


def distribution(values):
    if not values:
        return {}
    return dict(
        n=len(values),
        median=statistics.median(values),
        p95=sorted(values)[math.ceil(len(values) * .95) - 1],
        total=sum(values),
    )


def comparison(pairs):
    timed = [p for p in pairs if all(r['elapsed_ms'] is not None for r in p.values())]
    if not timed:
        return {'timed': 0}
    times = {k: [p[k]['elapsed_ms'] for p in timed] for k in (BASELINE, CANDIDATE)}
    old, new = times.values()
    savings = [a - b for a, b in zip(old, new, strict=True)]
    ratios = [1 - b / a for a, b in zip(old, new, strict=True) if a > 0]
    return {
        'timed': len(timed),
        'timesMs': {k: distribution(v) for k, v in times.items()},
        'medianMsSaved': statistics.median(savings),
        'relativePairs': len(ratios),
        'medianRelativeReduction': statistics.median(ratios) if ratios else None,
        'totalRelativeReduction': 1 - sum(new) / sum(old) if sum(old) else None,
        'faster': sum(x > 0 for x in savings),
        'ties': savings.count(0),
    }


def report(pairs, actors, suite):
    summaries = {}
    for key in actors:
        rows = [p[key] for p in pairs]
        if suite == 'controlled':
            summaries[key] = ev.summary(rows)
        else:
            summaries[key] = dict(
                forms=len(rows),
                strict_passes=sum(r['complete'] for r in rows),
                run_errors=sum(bool(r.get('failure') or r.get('worker_errors')) for r in rows),
                page_requests_blocked=sum(len(r['egress']) for r in rows),
                actions=sum(len(r['actions']) for r in rows),
            )
    result = {'summary': summaries}
    if len(actors) == 1:
        return result
    result['matched'] = comparison(pairs)
    result['bothStrict'] = comparison([p for p in pairs if all(r['complete'] for r in p.values())])
    result['lost'] = [p[BASELINE]['case'] for p in pairs if p[BASELINE]['complete'] and not p[CANDIDATE]['complete']]
    result['recovered'] = [p[BASELINE]['case'] for p in pairs if not p[BASELINE]['complete'] and p[CANDIDATE]['complete']]
    families = sorted({p[BASELINE]['family'] for p in pairs})
    result['byFamily'] = {
        family: comparison([p for p in pairs if p[BASELINE]['family'] == family]) for family in families
    }
    return result


def stage(source, target):
    """Use the same installer for source folders and the archives in versions/."""
    ext = Path(target) / 'extension'
    if source.is_file():
        with ZipFile(source) as archive:
            names = archive.namelist()
            if 'extension/manifest.json' in names:
                archive.extractall(target)
            elif 'manifest.json' in names:
                archive.extractall(ext)
            else:
                raise ValueError('No extension manifest in the archive')
    else:
        shutil.copytree(source, ext)
    return ext


def hashes(ext):
    return {str(p.relative_to(ext)): ev.digest(p) for p in sorted(ext.rglob('*')) if p.is_file()}


def prepare(work, actor, candidate, record):
    source = ROOT / 'versions' / (BASELINE + '.zip') if actor == BASELINE else candidate
    ext = stage(source, Path(work) / actor)
    sources = hashes(ext)
    if source.is_file():
        record['archive_sha256'][actor] = ev.digest(source)
    if actor == BASELINE:
        expected = json.loads((ROOT / 'results' / 'speed' / 'release.json').read_text())['versions'][actor]
        assert sources == expected
    record['versions'][actor] = sources
    manifest_file = ext / 'manifest.json'
    manifest = json.loads(manifest_file.read_text())
    record['manifestVersions'][actor] = manifest['version']
    manifest['optional_host_permissions'].remove(ev.AUTH)
    manifest['host_permissions'] = [ev.AUTH]
    manifest['short_name'] = actor
    manifest_file.write_text(json.dumps(manifest))
    return ext


class TimedWorker:
    """Collect diagnostics after a response. The fixture oracle never reads these."""

    def __init__(self, worker):
        self.worker = worker
        self.details = {}

    async def evaluate(self, script, payload):
        result = await self.worker.evaluate(script, payload)
        if payload['mode'] == 'fill':
            self.details = dict(stages=result.get('timing'), worker_ms=result.get('elapsedMs'))
        return result


async def controlled(ctx, worker, case, slot):
    """Save the unmodified historical evaluator's observations for offline replay."""
    snapshots = []

    class Page:
        def __init__(self, page):
            self.page = page

        def __getattr__(self, name):
            return getattr(self.page, name)

        async def evaluate(self, expression, arg=None):
            observed = await self.page.evaluate(expression, arg)
            if expression == ev.OBSERVE:
                snapshots.append(observed)
            return observed

    class Context:
        async def new_page(self):
            return Page(await ctx.new_page())

    row = await ev.one(Context(), worker, case, slot)
    row['snapshots'] = snapshots
    return row


async def run(args):
    assert not args.out.exists(), 'Choose an unused result path.'
    lock = json.loads(ev.POLICY.read_text())
    assert ev.fingerprint() == lock['locked']
    if args.suite == 'controlled':
        cases = ev.suite('dev') + ev.suite('holdout')
        trial = controlled
        fixtures = lock
    else:
        if args.suite == 'directory':
            import directory as scenarios
        elif args.suite == 'actions':
            import actions as scenarios
        else:
            import scenarios
        cases = scenarios.cases()
        trial = scenarios.one
        fixtures = scenarios.fingerprint()
    if args.filter:
        cases = [c for c in cases if args.filter in c['case']]
    assert cases and args.repeat >= 1
    actors = [BASELINE, CANDIDATE] if not args.only else [args.only]
    record = dict(
        protocol='One offline Chromium. Both copies installed, one action at a time. '
                 'Fresh page per trial. Reverse order by case index and repetition. '
                 'Localhost permission plus short_name to identify each disposable copy.',
        started=ev.timestamp(),
        suite=args.suite,
        filter=args.filter,
        repeat=args.repeat,
        fixtures=fixtures,
        runner=ev.digest(Path(__file__)),
        versions={},
        archive_sha256={},
        manifestVersions={},
        loadAtStart=os.getloadavg(),
        pairs=[],
    )
    with tempfile.TemporaryDirectory() as work:
        exts = ','.join(str(prepare(work, k, args.candidate, record)) for k in actors)
        async with ev.async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                str(Path(work) / 'browser'),
                channel='chromium',
                headless=True,
                ignore_default_args=['--disable-extensions'],
                args=['--disable-background-timer-throttling', '--disable-renderer-backgrounding',
                      '--disable-background-networking', '--disable-gpu', '--disable-sync',
                      f'--disable-extensions-except={exts}', f'--load-extension={exts}'],
            )
            try:
                await ctx.set_offline(True)
                while len(ctx.service_workers) < len(actors):
                    await ctx.wait_for_event('serviceworker', timeout=24000)
                workers = {}
                for worker in ctx.service_workers:
                    key = await worker.evaluate('chrome.runtime.getManifest().short_name')
                    workers[key] = worker
                assert set(workers) == set(actors)
                record['browser'] = ctx.browser.version
                for rep in range(args.repeat):
                    for i, case in enumerate(cases):
                        pair = {}
                        for k in actors[::(-1 if (i + rep) % 2 else 1)]:
                            worker = TimedWorker(workers[k])
                            row = await trial(ctx, worker, case, ev.URL + str(i))
                            row.update(worker.details)
                            pair[k] = row
                        record['pairs'].append(pair)
                        print(rep + 1, case['case'], *[
                            (k, r['elapsed_ms'], r['complete'], r.get('failure') or '')
                            for k, r in pair.items()
                        ], flush=True)
            finally:
                await ctx.close()
    assert ev.fingerprint() == lock['locked']
    if args.suite != 'controlled':
        assert fixtures == scenarios.fingerprint()
    assert record['runner'] == ev.digest(Path(__file__))
    record.update(finished=ev.timestamp(), loadAtEnd=os.getloadavg())
    record.update(report(record['pairs'], actors, args.suite))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(record, stream, indent=1, ensure_ascii=False)
    print(record['summary'])
    if 'matched' in record:
        print(record['matched'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--candidate', type=Path, default=ROOT / 'extension', help='Source directory or release ZIP')
    parser.add_argument('--suite', choices=['controlled', 'dynamic', 'actions', 'directory'], default='controlled')
    parser.add_argument('--only', choices=[BASELINE, CANDIDATE], help='Diagnostic run, single extension')
    parser.add_argument('--filter', help='Diagnostic subset, match case name')
    parser.add_argument('--repeat', type=int, default=1)
    asyncio.run(run(parser.parse_args()))
