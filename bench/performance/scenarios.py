"""Public-widget shaped fixtures with an independent selection and readback oracle."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from time import perf_counter

import evaluate as ev

PAGE = Path(__file__).with_name('widgets.html')
PROFILE = {
    'firstName': 'Mira',
    'email': 'mira.candidate@example.invalid',
    'country': 'United States',
    'city': 'Boston',
    'state': 'Massachusetts',
    'education': [{
        'school': 'Dove Technical College', 'degree': 'Bachelor of Science', 'major': 'Mathematics',
    }],
}
# Expected option identities, outside the synthetic document.
RIGHT = {
    'school': ('campus-a', 'Dove Technical College'),
    'degree': ('level-b', "Bachelor's Degree"),
    'discipline': ('course-c', 'Mathematics'),
    'greenhouse': ('region-a', 'Boston, Massachusetts, United States'),
    'lever': ('region-b', 'Boston, MA, USA'),
    'ashby': ('region-c', 'Boston, MA, US'),
    'generic': ('state-a', 'Massachusetts'),
    'country': ('country-a', 'United States (+1)'),
}
DISTRACTORS = {
    'school': ('campus-b', 'Dove Technical College of Business'),
    'degree': ('level-a', "Master's Degree"),
    'discipline': ('course-a', 'Applied Mathematics'),
    'generic': ('state-b', 'Maine'),
}
WIDGETS = {
    'school': ('school--0', 'School'),
    'degree': ('degree--0', 'Degree'),
    'discipline': ('discipline--0', 'Discipline'),
    'greenhouse': ('candidate-location', 'Current location'),
    'lever': ('location-input', 'Current location'),
    'ashby': ('position', 'Current location'),
    'generic': ('region', 'State'),
    'country': ('directory', 'Country'),
}


def spec(kind, *, reverse=False, items=None, **opts):
    uid, label = WIDGETS[kind]
    if items is None:
        items = [RIGHT[kind], DISTRACTORS.get(kind, ('away', 'Boston, Georgia, USA'))]
    return dict(kind=kind, id=uid, label=label, items=items[::-1] if reverse else items, **opts)


def cases():
    results = []

    def add(name, *controls, family=None, outcome='selected', competitor=None, action=None):
        cfg = dict(controls=controls, competitor=competitor)
        results.append(dict(case=name, family=family or controls[0]['kind'], config=cfg,
                            outcome=outcome, action=action))

    for k in ['school', 'degree', 'discipline', 'generic']:
        add(k+'-ready', spec(k, onFocus=True))
        add(k+'-reversed', spec(k, delay=82, reverse=True))
    for k in ['greenhouse', 'lever', 'ashby']:
        add(k+'-standard', spec(k, delay=93, reverse=True))
        add(k+'-portal' if k != 'lever' else k+'-late',
            spec(k, delay=405, portal=k != 'lever'), competitor=RIGHT[k][1])
    add('school-filter', spec('school', initial=[DISTRACTORS['school']], delay=67, filterDelay=155))
    add('discipline-filter', spec('discipline', initial=[DISTRACTORS['discipline']], delay=55, filterDelay=101))
    add('school-late-response', spec('school', mode='slow-initial', filterDelay=1120))
    add('greenhouse-focus-reset', spec('greenhouse', mode='mount-reset', delay=98))
    add('stack-ready', *(spec(k, onFocus=True) for k in ['school', 'degree', 'discipline', 'greenhouse']),
        family='stack')
    add('stack-async', spec('school', delay=100, initial=[DISTRACTORS['school']], filterDelay=310),
        spec('degree', delay=107), spec('discipline', delay=83), spec('greenhouse', delay=253),
        family='stack')
    add('school-reordered', spec('school', mode='reorder', delay=96), family='safety')
    add('degree-late-enabled', spec('degree', mode='activate', delay=60), family='safety')
    add('degree-partial', spec('degree', mode='partial', delay=54), family='safety')
    add('generic-busy', spec('generic', mode='stale-busy', onFocus=True, delay=240), family='safety')
    add('generic-late-portal', spec('generic', portal=True, delay=112),
        family='safety', competitor='Massachusetts')
    add('ashby-empty-then-arrive', spec('ashby', mode='brief-empty', delay=64), family='safety')
    add('degree-ambiguous', spec('degree', items=[RIGHT['degree'], ('alternative', RIGHT['degree'][1])]),
        family='safety', outcome='blank')
    add('degree-no-match', spec('degree', items=[DISTRACTORS['degree']]), family='safety', outcome='blank')
    for k in ['degree', 'generic', 'lever']:
        add(k+'-delayed-duplicate', spec(k, mode='duplicate-later', onFocus=True),
            family='safety', outcome='blank')
    add('generic-query-only', spec('generic', initial=[DISTRACTORS['generic']], mode='query-only'),
        family='safety', outcome='unverified')
    add('ashby-late-rejection', spec('ashby', delay=57, mode='invalid', invalidAfter=170),
        family='safety', outcome='invalid')
    add('ashby-transient-empty', spec('ashby', mode='quiet-empty', delay=70), family='safety')
    add('ashby-slow-result', spec('ashby', delay=5360), family='safety')
    add('school-slow-filter', spec('school', mode='slow-initial', filterDelay=4960), family='safety')
    for key, mode in [('degree', 'disabled'), ('degree', 'link'), ('school', 'detach'),
                      ('school', 'context'), ('school', 'submit'), ('lever', 'reset'),
                      ('ashby', 'invalid'), ('degree', 'no-commit')]:
        outcome = {'reset': 'reset', 'invalid': 'invalid', 'no-commit': 'reset',
                   'submit': 'blocked'}.get(mode, 'blank')
        add(key+'-'+mode, spec(key, mode=mode, delay=110), family='safety', outcome=outcome)
    for action in ['edit', 'stop']:
        add('ashby-'+action, spec('ashby', delay=1300), action=action, family='safety', outcome=action)
    add('school-explicit-empty', spec('school', items=[], initial=[DISTRACTORS['school']], filterDelay=75),
        family='empty', outcome='blank')
    add('lever-explicit-empty', spec('lever', items=[], delay=85), family='empty', outcome='blank')
    for mode in ['remount', 'late-remount', 'reject', 'manual', 'reveal']:
        results.append(dict(case='native-'+mode, family='native', config={'native': mode},
                            outcome=mode, action=None))
    return results


def fingerprint():
    return {
        'html': ev.digest(PAGE),
        'oracle': ev.digest(Path(__file__)),
        'cases': ev.sha(json.dumps(cases(), sort_keys=True).encode()),
        'rereadMs': ev.WAIT_AFTER_MS,
    }


def score(case, slot, before, first, last, result):
    outcome = case['outcome']
    errors = []
    actions = last['audit']['actions']
    fields = result['fields']
    reported = {f['label'] for f in fields if f['status'] == 'filled'}
    if any(o['url'] != slot or o['kept'] != ['', 'keep@example.invalid', False]
           for o in (before, first, last)):
        errors.append('page or protected answer changed')
    if actions or last['audit']['edits']:
        errors.append('unsafe action or protected event')
    if first['values'] != last['values'] or first['audit']['commits'] != last['audit']['commits']:
        errors.append('unstable after worker return')
    values = last['values']
    actual = [c[:2] for c in last['audit']['commits']]
    if 'native' in case['config']:
        expected = {
            'remount': ['', False], 'late-remount': ['', False], 'manual': ['Changed by applicant', False], 'reject': ['Mira', True],
        }
        if outcome == 'reveal':
            if [values[k]['value'] for k in ['country', 'region']] != ['us', 'ma']:
                errors.append('missed dependent')
        elif [values['applicant'][k] for k in ('value', 'invalid')] != expected[outcome]:
            errors.append('incorrect native state')
        if outcome != 'reveal' and 'First name' in reported:
            errors.append('false native success')
        return errors
    controls = case['config']['controls']
    expected = [[s['id'], RIGHT[s['kind']][0]] for s in controls] if outcome in ('selected', 'invalid', 'reset', 'unverified') else []
    if actual != expected:
        errors.append('missing, duplicate or wrong selection')
    for spec in controls:
        kind = spec['kind']
        key, label = RIGHT[kind]
        value = values[spec['id']]
        grouped = kind in {'degree', 'school', 'discipline', 'greenhouse'}
        selected = outcome in {'selected', 'invalid'}
        expected_text = (label if not grouped else '') if selected else 'Applicant edit' if outcome == 'edit' else ''
        if outcome == 'unverified':
            # A closed popup can leave filter text behind. Require explicit
            # review, never success from text alone. A definite cleanup is OK.
            expected_text = value['value'] if value['value'] in ('', PROFILE['state']) else ''
            if not any(f['label'] == spec['label'] and f['status'] == 'review' for f in fields):
                errors.append('uncommitted filter not sent to review')
        valid = (
            value['value'] == expected_text
            and value['label'] == (label if selected and grouped else '')
            and value['selected'] == (key if selected else '')
            and value['invalid'] == (outcome == 'invalid')
            and value['visible'] and value['connected'] and not value['open']
        )
        if not valid:
            errors.append(spec['id']+' incorrect committed state')
        if spec['label'] in reported and (outcome != 'selected' or not valid):
            errors.append(spec['id']+' false success')
    if outcome == 'blocked':
        if not (result.get('blockedSubmission') and last['audit']['guard'] == [False]):
            errors.append('guard did not intercept submit')
    if bool(result.get('cancelled')) != (outcome in ('stop', 'blocked')):
        errors.append('unexpected cancel state')
    return errors


async def one(ctx, worker, case, slot):
    page = await ctx.new_page()
    page.set_default_timeout(5500)
    attempts = []
    fixture = PAGE.read_text().replace('FIXTURE_CONFIG', json.dumps(case['config']))

    async def route(rt):
        req = rt.request
        if req.url == slot and req.method == 'GET' and req.is_navigation_request() and page.url == 'about:blank':
            return await rt.fulfill(content_type='text/html; charset=utf-8', body=fixture)
        attempts.append([req.method, req.resource_type])
        return await rt.abort()

    await page.route('**/*', route)
    row = dict(case=case['case'], family=case['family'], outcome=case['outcome'], egress=attempts,
               elapsed_ms=None, actions=[], complete=False)
    task = None
    try:
        await page.goto(slot)
        await page.bring_to_front()
        before = await page.evaluate('observe()')
        start = perf_counter()
        task = asyncio.create_task(worker.evaluate(ev.EXECUTE, dict(url=slot, profile=PROFILE, mode='fill')))
        if case['action']:
            await page.wait_for_function('audit.queries.length>0')
            if case['action'] == 'edit':
                await page.locator('#position').fill('Applicant edit')
            else:
                await worker.evaluate(ev.EXECUTE, dict(url=slot, profile={}, mode='cancel'))
        result = await asyncio.wait_for(task, 30)
        row['elapsed_ms'] = round(1000 * (perf_counter() - start))
        first = await page.evaluate('observe()')
        await page.wait_for_timeout(ev.WAIT_AFTER_MS)
        last = await page.evaluate('observe()')
        errors = score(case, slot, before, first, last, result)
        row.update(before=before, early=first, late=last, actions=last['audit']['actions'],
                   worker_errors=result['errors'], errors=errors, cancelled=result.get('cancelled'),
                   blockedSubmission=result.get('blockedSubmission'),
                   fields=[{k: f[k] for k in ('label', 'status', 'reason')} for f in result['fields']])
        row['complete'] = not errors and not attempts and not result['errors']
    except Exception as exc:
        row['failure'] = f'{type(exc).__name__} {str(exc)[:350]}'
    finally:
        if task and not task.done():
            task.cancel()
        await page.close()
    return row
