"""Replay the blank-page diagnostic without importing a browser or reading page content."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
try:
    from . import check
except ImportError:
    import check

RESULTS = check.ROOT / 'results/idle'
DIGESTS = {
    'plan.json': 'e23fd82fc12a1c09bfc3373194f32d8b03c8fadd6c4c12c2c8a29e7c5d6b2d48',
    'observations.jsonl': '72fa5e0674c8be02271cdcee86c94b8872fac1085d015a09ecf85b16bcd546b2',
    'workspace.jsonl': '880fa6c5c7fdfe784739277c97c571ed8d576e1478182f8d5073734e44989fd0'
}


def verify():
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions')
    for name, expected in DIGESTS.items():
        assert sha256((RESULTS / name).read_bytes()).hexdigest() == expected, name
    plan = check.plan(6)
    assert plan == json.loads((RESULTS/'plan.json').read_text())
    assert Counter(plan.values()) == {'control':6, 'invalid_run':5, 'guard_failure':7}
    first, second = [
        [json.loads(line) for line in (RESULTS/name).read_text().splitlines()]
        for name in ('observations.jsonl', 'workspace.jsonl')
    ]
    assert first == [dict(page_id=k, baseline=v, status='unobserved') for k,v in plan.items()]
    assert [(r['page_id'], r['baseline']) for r in second] == list(plan.items())
    for row in second:
        assert row['status'] == 'application'
        assert type(row['loadMs']) is type(row['idleMs']) is int
        assert row['loadMs'] >= 0 and row['idleMs'] >= check.OBSERVE_MS - 2
        assert row['events'] == [] and row['loadEvents'] == row['idleEvents'] == 0
    return dict(extension=False, applicantData=False, firstTransportUnobserved=len(first),
                workspaceApplications=len(second), minimumIdleMs=min(r['idleMs'] for r in second),
                groups=dict(Counter(plan.values())), loadEvents=0, idleEvents=0,
                interpretation='Silence under a stricter network gate cannot establish causation or change trial scores.')


if __name__ == '__main__':
    print(json.dumps(verify(), sort_keys=True))
