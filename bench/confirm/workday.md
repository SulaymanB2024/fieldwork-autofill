# Workday confirmation

Use Python 3.10+ with the benchmark's Playwright and Chromium. Run from the repository root.
The offline tests stub Playwright, generate their own synthetic files and never launch a browser.

```sh
python -B bench/confirm/test_workday.py
```

Generate and verify the existing confirmation draw and supplement first. Freeze both archives and the candidate release QA reports before registration. Supply the intended 0.3.x patch at registration only. The example uses 0.3.1.

```sh
python bench/confirm/workday.py register --candidate 0.3.1
python bench/confirm/workday.py check
python -B scripts/reap.py python -B bench/confirm/workday.py blank
python bench/confirm/workday.py seal
python -B scripts/reap.py python -B bench/confirm/workday.py fill
python bench/confirm/workday.py report
python bench/confirm/workday.py verify
```

Only `blank` and `fill` open public pages. Both are sequential. The runner allows a single unambiguous guest entry and stops at authentication, human checks, unsafe controls or rate limits. It uses a fresh, signed-out context, read-only GETs and blocked web sockets. The fill requires a recognized My Information screen again, no pending HTTP requests, the original document, the browser context offline, route abortion, CSP, and zero guard signals before any synthetic data reaches the extension. These are browser-level controls. The evidence cannot certify physical network disconnection.

The 100-employer draw stays separate from the other platforms. Each guest identified on the blank pass contributes eight fields per build, even on a failed or deferred attempt. The report preserves literal and mapped scores separately. Timings describe successfully observed first screens only. No full-application completion claim is possible.

The literal score uses the original labels. The mapped score also admits known aliases checked against field IDs and wrappers. A canonical label can still match on its own in either legacy score. The strict score requires one matching ID, wrapper and accepted label on every read, with a stable tag and required flag. An unmatched or failed attempt still contributes eight slots. A missing read supplies no evidence of a value change. Changes in the set of controls are separate from observed changes to stable, unrelated controls. A paired timing difference requires two successful observations on the same employer.

Evidence is exclusive to `results/confirm/workday/`. Restart the same stage after an interruption. The runner uses start markers to prevent repeated contacts and records incomplete visits as interrupted. If a hard stop leaves the `.running` lock directory, confirm no process is active before removing that empty directory. Do not delete evidence, substitute employers or tune a build between passes. Treat any unresolved safety record as a reason to inspect the evidence before drawing conclusions.
