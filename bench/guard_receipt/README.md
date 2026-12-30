# Explaining a stop before Fill

The [confirmation panel trial](../confirm/panel_trial.py) records a stage and a reason when a page check stops the run. It keeps failures in the scheduled denominator. This pure Python formatter cannot trigger a browser action. Examples for the blank and worker paths describe possible future instruments only. Earlier observations are unchanged.

### Why a stop can be hard to explain

The same `guard_failure` label covers a positive event counter and several identity checks. In the panel trial, a stop can occur before the scan or after the scan but before the Fill click. `changed_page` also combines three separate checks. The next check often never runs because Python stops evaluating an `or` expression at the first true operand.

The audit starts with zero-valued fields. A default zero cannot establish that a check ran. The cold driver's final guard read is conditional on `started`, and panel event types are read only after Fill. The blank page guard records click, submit and form-method events. A positive count alone cannot identify the event kind, its origin, intent, network delivery or a completed submission. Reading a different document's guard later cannot recover the original observation.

### Evidence and boundaries

Pass exactly the preceding successful checks and the first failed check. Unobserved operands stay absent. An incomplete, contradictory or all-clear sequence returns `unknown / unresolved`. No receipt has a success state. Testing a receipt as a boolean raises an exception.

| Stage | Existing status | Ordered readings | Source |
| --- | --- | --- | --- |
| `blank.guard` | `guard_failure` | `blank_events`, `pages` | `bench/scale/preflight.py` 122–124 |
| `cold.identity` | `changed_page` | `trusted`, `matches_lock`, `pages` | `bench/scale/run.py` 219–222 |
| `panel.identity` | `changed_page` | `trusted`, `matches_lock`, `pages` | `bench/confirm/panel_trial.py` 81–84 |
| `cold.pre_worker` | `guard_failure` | `at_seal`, `after_settle`, `same_site_url` | `bench/scale/run.py` 225–232 |
| `panel.pre_scan` | `guard_failure` | `at_seal`, `after_settle`, `same_site_url` | `bench/confirm/panel_trial.py` 87–94 |
| `panel.pre_fill` | `guard_failure` | `same_site_url`, `pages`, `same_panel_url`, `before_fill` | `bench/confirm/panel_trial.py` 108–111 |

- Event readings are the nonnegative integer counts observed at those checks. The blank inventory's explicit unavailable count (`None`) is separately recognized because that gate checks inequality with zero. Use the actual value returned at seal, never a default audit value. If a later guard count is absent or invalid, preserve the stop and report unresolved.
- `pages` is the number of pages at the original check. The panel expects two. The worker and blank inventory each expect one. The receipt reports only too many or too few.
- `trusted` is the existing trusted-board predicate. `matches_lock` is the original resolved-address comparison against the frozen expectation. These are booleans. Use a true comparison with an actual lock for the latter. A missing lock cannot attest a match.
- `same_site_url` and `same_panel_url` are exact equality booleans from the original checks. If the application address changed, an optional `same_base` boolean may compare the two already-read strings locally, omitting only the query and fragment as in `preflight.py` line 88. Do this only after refusal. Retain no strings. Even a suffix-only difference remains a failure.
- `pre_dispatch=True` is an explicit assertion by the caller at the stop branch, before the worker action or panel Fill click. A panel scan or synthetic profile storage may already have happened. Neither a missing `started` flag nor an interrupted reservation establishes a pre-dispatch stop.

### Minimal use on an already stopped branch

```python
from dataclasses import asdict
from guard_receipt import stopped

# Synthetic example. A previously made decision stopped this trial.
receipt = stopped("panel.pre_fill", "guard_failure",
                  pre_dispatch=True, same_site_url=True, pages=3)
print(asdict(receipt))
print(receipt.explain())
```

```text
{'stage': 'panel.pre_fill', 'reason': 'extra_pages'}
Trial stopped after the scan and before Fill. More pages than expected were open.
```

The panel address and last guard count were skipped. Their absence supplies no evidence about either condition. For example, `same_site_url=False, same_base=True` by itself would instead yield `suffix_changed` at that stage. Neither observation requires another visit or browser read.

### Integration conditions

1. Preserve the immutable scale drivers. The new panel protocol is registered separately before collecting data. Pin its driver, module and reason vocabulary for both builds. Keep the existing schedule, durable reservations, treatment of interruptions, rate-limit deferrals and stop conditions.
2. Bind the original operands once, in place and in order, preserving short-circuit evaluation. Capture booleans and counters only. Keep the original guard expression authoritative. Never ask this module to authorize an action, retry, evaluate an address, or decide which pages to score. Missing guard evidence must halt before any action in a future driver.
3. Set the existing failure status before formatting. Keep the original unconditional return and cleanup. No new browser reads, UI actions, timers, event listeners, routing rules, lookups or requests are necessary. Never log raw exceptions, addresses, hashes of addresses, page IDs, labels, field values, event text, timestamps or profile data in the diagnostic.
4. Store only `stage` and `reason` as an optional nested field in the confirmation study's single exclusive result write. Keep result identity, chronology, reservation and inventory verification intact. A formatter failure must leave the trial stopped. Preserve the primary failure with a constant unresolved label if necessary. Never rewrite past rows or recover missing diagnostics by repeating an attempt.
5. Summarize counts by stage and first reason separately from outcomes. Include unresolved cases and missing receipts in reporting coverage. Preserve every original failure and its primary score. Prefer aggregate reporting because even a small category linked to other data may identify a visit.

### Verification and limits

Run from this directory using only the Python standard library.

```sh
python3 -B -S -m unittest -v
python3 -B -S test_guard_receipt.py
```

Four tests cover 52 combinations of boolean outcomes over six gate sequences, 14 illustrative stops, invalid inputs, a synthetic redaction marker and refusal to act as a boolean permission. The second command prints the examples. The confirmation suite also tests 12 driver scenarios with an inert browser stub. These tests establish local diagnostic behavior only. They do not exercise a browser, prove driver integration, validate any historical row or quantify how often each cause occurs. The formatter has no way to attest the caller's honesty, detect an unobserved transition or prove that a form never received data. Guard startup exceptions, errors after dispatch and interruptions remain outside its scope.
