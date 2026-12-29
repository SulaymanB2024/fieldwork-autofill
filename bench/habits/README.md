# Does teaching a repeated application question pay back?

This authored experiment counts the browser inputs a student makes across eight applications at one portal. It compares two ways to supply the same two links with the same installed Fieldwork release. It measures the cost of teaching and the number of later actions avoided. It has no human participants and makes no estimate of seconds saved.

## Protocol

The release is `versions/0.3.0.zip`. Its exact digest is pinned in [protocol.py](protocol.py). A disposable copy moves localhost access from optional to granted in the manifest. The application scripts and panel are unchanged. Chromium runs offline. The foreground page is a local fixture intercepted by Playwright. The installed extension's panel document is open at 400 × 1040 in another tab. This exercises the actual panel controls and extension messages. Opening the toolbar or native sidebar is outside the measurement.

A synthetic profile with first and last names, student status, school email, portfolio and code hosting URL is ready before the experiment. Both paths start with empty answer history. The manual path goes first in one disposable browser profile. It must create no saved answer. The panel is then reloaded for the learning path. Cross-site suggestions stay disabled.

All eight openings use the same origin and path with different query strings. Every application asks for three required profile fields and one or both of two additional required URL prompts. “Showcase URL” means the student's portfolio here. “Code repository URL” means their code hosting profile. Both appear on the first two applications. Later openings vary order and sometimes omit one prompt. There are 14 URL answers in each path. Each form also has an optional sponsorship choice and a consent checkbox that must stay untouched.

- Both paths get an automatic first scan. The student clicks Scan again on each later document, then Fill once per application.
- The manual student has each URL ready to insert as a single text expansion. They click the first blank and use Tab for a second blank. No time or action is charged to prepare, retrieve or copy a link.
- On first encounter the learning student opens the answer editor, tabs to the profile menu, selects by its initial letter, checks the exact-question autofill box and confirms. Choosing the profile entry turns on remembering. The second visit presents the saved suggestion. The student checks autofill and confirms again. Subsequent visits use ordinary Fill. No worker calls perform the task on the student's behalf.
- Only trusted pointer downs, key downs and whole URL insertions are counted. The verifier checks the actual input sequence on each surface. It rejects extra and missing actions. Scrolling, pointer movement, reading, decisions, profile setup, page navigation and submission are excluded. An input count cannot capture the different cognitive costs of learning and manual entry.
- The observer independently reads the page before intervention, after ordinary Fill, after any remaining actions and at least 800 ms later. It checks every required answer, both optional controls, input events including transient changes, form validity and absence of submit clicks or events. Extension-reported success is never an outcome. Stability means agreement over this observation window only.

## Negative and correction checks

Eight additional documents are outside both workload totals. On a different path the old link must remain blank. The student saves the suggested link twice there without enabling autofill. The next ordinary Fill must still leave it blank. On the original path, duplicate captions and a new reference-contact instruction added after scanning must suppress reuse. A manually entered replacement must survive a stale preview. Undo must restore all native fields and prevent automatic reuse on the next document.

## Replay

The inexpensive checks need only Python and the pinned archive.

```sh
python -B bench/habits/verify.py
python -B -m unittest bench.habits.test_verify
```

For a fresh run, install the same Playwright Chromium build and select a new destination. The runner refuses to overwrite an existing report. Set `PLAYWRIGHT_BROWSERS_PATH` when the browser is installed in a nondefault location.

```sh
scratch="$(mktemp -d)"
TMPDIR="$scratch" python -B scripts/reap.py python -B bench/habits/browser.py --scratch "$scratch" --trial "$scratch/replay.json"
python -B bench/habits/verify.py "$scratch/replay.json"
HABITS_REPORT="$scratch/replay.json" python -B -m unittest bench.habits.test_verify
```

The [recorded observations](../../results/habits/0.3.0/browser.json) include per-document values, actions, write events, release and script hashes, and calculated totals. This fixture deliberately has high recurrence. The incidence of such prompts, the likelihood of returning to the same scope and behavior after expiry require separate evidence.
