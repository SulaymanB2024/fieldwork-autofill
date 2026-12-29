# Preview scheduling and read-only form discovery

An open question is whether an earlier preview really leaves less waiting for the student. This experiment measures each side of a deliberate Fill click. It is separate from the sealed live study.

## Scope and hypotheses

- **Base** uses the 0.3.2 ZIP and its QA source lock.
- **Startup** overlaps the initial active tab query with locked profile loading, uses this tab as the initial scan target and retains the pre-dispatch tab, URL and profile checks. It avoids a transient Scan again action. It must abandon automatic scanning if the identity or route changes.
- **Inventory** reuses the heading lists and password presence for each ancestor or form during one synchronous traversal only. The nearest preceding heading is still computed per field. Every later inventory and individual write check reads the live DOM again. No result survives the traversal.
- **Both** applies the two independent edits. Variants change only the identified source files in disposable directories. They share the version string for measurement. We identify each arm by its full file digests. A candidate containing any other changes needs separate testing.

The startup probe simulates asynchronous dependencies and browser changes. The discovery probe compares field receipts across four scans on each of two synthetic DOMs, including a changed heading, a password field and user edits. Neither probe measures milliseconds.

## Fixed outcome and design

The primary timing for tasks requiring Fill is combined elapsed time. This adds navigation to terminal preview and the interval from one panel click to the extension result appearing. The user's reading and click time are excluded. Read-only tasks use preview duration. First enabled Fill, preview duration, action duration and premature Scan again are reported separately. A fleeting Scan button before the busy state cannot finish a trial. The panel is a background extension page in headless Chrome. There is no claim about toolbar opening, visible paint or full human application time.

The eight fixture types have four to 48 application questions and test empty, partial and prefilled forms, changed headings, other-person questions and a password form. Each trial uses a fresh application and fresh panel document in an isolated persistent browser for that arm. The extension worker is used during setup to populate a synthetic profile. This does not measure a cold service worker. No prescan, PDF or network lookup is used. The observations use local fixtures only, an offline browser and a localhost grant.

There are eight repetitions of eight tasks on four builds. The order is a balanced Williams design, rotated across tasks. The first, second, third and fourth positions occur exactly twice per arm per task. Every ordered pair of different arms is consecutive twice per task. The one-repetition pilot is for debugging and cannot satisfy the verifier.

Every attempt stays in the schedule. Timing comparisons use only sets in which all four arms match the expected panel labels and statuses, the unchanged page at preview and the final independent control values and event counts after a further 350 ms. The grader checks for extraneous writes, focus, wrong or missing choices, navigation, visible warnings and submit events. An error or timeout cannot earn time credit. Ties, slower observations and omitted sets are explicit. The unit tests include a fake speedup that moves work from preview to Fill.

Reject a timing claim if correctness declines or the improvement disappears on combined time. With a mixed result, report each component and the affected tasks. Defer adoption if combined time or p95 latency regresses meaningfully. The usable preview and cancellation behavior can be evaluated independently of any speed gain.

## Reproduction

Run against the frozen base with no other browser work in progress. The two Node commands take an unpacked base as their argument.

```sh
node bench/preview/startup_probe.cjs extension
node bench/preview/discovery_probe.cjs extension
python -B -m unittest bench.preview.test_workload
python -B scripts/reap.py python -B bench/preview/run.py --pilot --out .tmp/preview-pilot.json
python -B scripts/reap.py python -B bench/preview/run.py --out .tmp/preview.json
python -B bench/preview/run.py --verify .tmp/preview.json
```
