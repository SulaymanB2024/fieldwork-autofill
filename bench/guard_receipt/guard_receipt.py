"""Offline labels for explicit pre-dispatch stops in the confirmation study.

Call only on the already stopped branch. Pass only the values of checks that
actually ran, in the named fields below. Never supply a row, URL or exception.
There is no success state, I/O, timing, retry, or authorization operation here.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Receipt:
    stage: str
    reason: str

    def __bool__(self):
        raise TypeError("A receipt cannot authorize a run")

    def explain(self) -> str:
        return _STAGES[self.stage] + ". " + _REASONS[self.reason]


_UNKNOWN = Receipt("unknown", "unresolved")
_STAGES = {
    "unknown": "Stop unclassified",
    "blank.guard": "Blank inventory stopped",
    "cold.identity": "Worker trial stopped at page verification",
    "panel.identity": "Panel trial stopped at page verification",
    "cold.pre_worker": "Trial stopped before the worker action",
    "panel.pre_scan": "Trial stopped before the panel scan",
    "panel.pre_fill": "Trial stopped after the scan and before Fill",
}
_REASONS = {
    "unresolved": "Evidence was missing, inconsistent or outside this diagnostic.",
    "blank_events": "The blank page guard reported a blocked event.",
    "blank_counter_missing": "The blank page guard count was unavailable.",
    "trusted": "The current address failed the trusted board check.",
    "matches_lock": "The resolved address differed from the sealed address.",
    "few_pages": "Fewer pages than expected were open.",
    "extra_pages": "More pages than expected were open.",
    "at_seal": "The guard already reported a blocked event when restrictions were installed.",
    "after_settle": "The guard first reported a blocked event at the post-settle check.",
    "before_fill": "The guard reported a blocked event at the final pre-Fill check.",
    "same_site_url": "The exact application address changed.",
    "suffix_changed": "Only the query or fragment of the application address changed.",
    "base_changed": "The application address changed beyond the query and fragment.",
    "same_panel_url": "The extension panel address changed.",
}

# Evaluation order follows the short-circuit conditions in the original drivers.
_IDENTITY = ("changed_page", ("trusted", "matches_lock", "pages"))
_SETTLE = ("guard_failure", ("at_seal", "after_settle", "same_site_url"))
_RULES = {
    "blank.guard": ("guard_failure", ("blank_events", "pages")),
    "cold.identity": _IDENTITY,
    "panel.identity": _IDENTITY,
    "cold.pre_worker": _SETTLE,
    "panel.pre_scan": _SETTLE,
    "panel.pre_fill": (
        "guard_failure", ("same_site_url", "pages", "same_panel_url", "before_fill")
    ),
}
_COUNTERS = {"blank_events", "at_seal", "after_settle", "before_fill"}


def stopped(stage: str, status: str, *, pre_dispatch: bool, **seen) -> Receipt:
    """Describe a witnessed stop. Any ambiguity yields a non-authorizing receipt.

    pre_dispatch must be attested at an explicit stop branch. Never infer it
    from an absent 'started' flag. Counts must be observed nonnegative integers.
    'same_base' is an optional local comparison on the same two address strings
    when same_site_url is false. It cannot override a route change.
    """
    if (pre_dispatch is not True or type(stage) is not str or stage not in _RULES
            or type(status) is not str or any(type(k) is not str for k in seen)):
        return _UNKNOWN
    expected, checks = _RULES[stage]
    if status != expected:
        return _UNKNOWN
    for key in checks:
        if key not in seen:
            return _UNKNOWN
        value = seen.pop(key)
        if key == "blank_events" and value is None:
            # The blank inventory uses != 0, while the other guards test truth.
            reason = "blank_counter_missing"
        elif key in _COUNTERS or key == "pages":
            if type(value) is not int or not 0 <= value <= 2**53 - 1:
                return _UNKNOWN
            if key == "pages":
                wanted = 2 if stage.startswith("panel.") else 1
                if value == wanted:
                    continue
                reason = "few_pages" if value < wanted else "extra_pages"
            else:
                if value == 0:
                    continue
                reason = key
        else:
            if type(value) is not bool:
                return _UNKNOWN
            if value:
                continue
            reason = key
            if key == "same_site_url" and "same_base" in seen:
                base = seen.pop("same_base")
                if type(base) is not bool:
                    return _UNKNOWN
                reason = "suffix_changed" if base else "base_changed"
        # No later operands should have been evaluated after a failed check.
        return _UNKNOWN if seen else Receipt(stage, reason)
    # All clear cannot explain a stop and must never be read as permission.
    return _UNKNOWN


def panel_label(row):
    """Validate and aggregate only declared, pre-click panel stops."""
    status = row['status']
    if status not in ('guard_failure', 'changed_page'):
        if 'stop' in row:
            raise ValueError('Receipt outside stop branch')
        return None
    if row.get('started'):
        raise ValueError('Receipt after dispatch')
    if 'stop' not in row:
        return 'missing'
    stop = row['stop']
    if type(stop) is not dict or set(stop) != {'stage', 'reason'}:
        raise ValueError('Malformed diagnostic')
    stage, reason = stop['stage'], stop['reason']
    if (stage, reason) == ('unknown', 'unresolved'):
        return 'unresolved'
    if type(stage) is not str or not stage.startswith('panel.') or stage not in _RULES:
        raise ValueError('Unknown panel stage')
    expected, keys = _RULES[stage]
    valid = set(keys)
    if 'pages' in valid:
        valid.remove('pages')
        valid.update(('extra_pages', 'few_pages'))
    if 'same_site_url' in valid:
        valid.update(('suffix_changed', 'base_changed'))
    if (status != expected or type(reason) is not str or reason not in valid
            or ('scanMs' in row) != (stage == 'panel.pre_fill')):
        raise ValueError('Inconsistent diagnostic')
    return stage + '/' + reason
