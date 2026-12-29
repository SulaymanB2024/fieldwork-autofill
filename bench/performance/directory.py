"""Long, shuffled option lists. Kept outside the dynamic and historical suites."""
from pathlib import Path

import evaluate as ev
import scenarios

one = scenarios.one


def cases():
    rows = []
    for kind, size in [('country', 245), ('school', 295), ('discipline', 180)]:
        for reverse in [False, True]:
            items = [(f'entry-{n}', f'Example {kind} {n + 1}') for n in range(size)]
            items.insert(23, scenarios.RIGHT[kind])
            widget = scenarios.spec(kind, onFocus=True, reverse=reverse, items=items)
            rows.append(dict(case=f'large-{kind}-' + ('reverse' if reverse else 'forward'),
                             family=kind, config=dict(controls=[widget]), outcome='selected', action=None))
    return rows


def fingerprint():
    return dict(directory=ev.digest(Path(__file__)), dependencies=scenarios.fingerprint())
