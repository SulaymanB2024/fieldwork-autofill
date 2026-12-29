# Offline performance comparison

This compares the archived 0.2.4 package with a candidate extension directory or release ZIP. Both run as installed MV3 extensions. The runner uses one temporary Chromium profile with both extensions loaded, one active command at a time and a new page for each trial. The version hashes describe the original sources. The disposable manifests pregrant localhost and set a short name to identify each worker. Chromium runs offline with GPU and background networking disabled. A route fulfills each synthetic document and denies other page requests.

The old and new engines see the same fixture. The order alternates by case and flips again on each repetition. A full comparison includes the following four suites. These are development and regression cases. The offline menus model selected UI contracts and never query a service.

| Suite | Cases | What earns credit |
| --- | ---: | --- |
| controlled | 56 | The unchanged historical fixture generator and independent scorer check 186 facts, 116 protected inputs, eight writing prompts and four guarded undo trials. |
| dynamic | 53 | External observation of exact option IDs, text, committed state, preservation, review of failed writes and a second read. This includes a dropped or delayed selection, a late duplicate, an initially disabled list, two open menus, invalidation, replacement, human edits, Stop and a synthetic submit event. |
| actions | 19 | Scanned document IDs, a same-URL reload, top and child frames, an explicit confirmation, Stop during startup, repeated Fill, rescan, newly mounted controls and six file cases. |
| directory | 6 | Three synthetic menus in both orders with 246 country options, 296 schools and 181 disciplines. |

The clock starts immediately before evaluating the worker action and stops on its response. This includes browser communication, injection, execution and the engine's final check. The separate evaluator reads immediately and again 440 ms later. Page creation, the evaluator's checks and human review are outside the clock. The actions suite prepares its initial preview and places synthetic file bytes in the test worker before timing the next command. The file cases check delivery to the named local control, MIME type, complete byte equality through 5 MiB and safe refusal of changed or invalid inputs. The PDF parser and actual panel lifecycle have their own test in `tests/power.py`.

A correct text label paired with the wrong option identity fails. A closed menu with only query text requires review. A disappearance, stale success claim, unwanted change, click on Continue, submit event reaching the form or blocked page request can also fail the trial. Exact blanks, preserved edits and correctly handled cancellation are successes where specified. Counts include all trials. Timings use pairs where both measurements exist. Common strict passes are reported separately. The per-pair reduction is one minus the candidate time divided by the baseline time. A zero baseline time has no defined relative change and stays in the absolute timings. The median of these reductions can differ from the reduction between marginal medians. The p95 uses nearest rank.

The menu diagnostics use the synthetic page's own clock and event log. A successful selection contributes one interval from focus to the first appearance of the correct key and another from that appearance to commitment. The last commitment on each fully successful form also contributes a time to the evaluator's first observation. Only intended selection trials that pass on both builds enter those diagnostics. Latency on a production site depends on its network, validation and rendering.

## Reproduce locally

Run from the project root with the project's Python dependencies, an installed Playwright Chromium and Node. Select a previously unused output directory. The Python tools accept a source directory with its manifest at the root, or a ZIP containing `extension/manifest.json` or `manifest.json`. To use a frozen release, set `candidate` to its ZIP path. The dispatch mock takes the unpacked source directory.

```sh
candidate=extension
out=.tmp/performance-run
node bench/performance/dispatch.cjs extension
for suite in controlled dynamic actions directory
do
  python -B scripts/reap.py python -B bench/performance/paired.py "$out/$suite.json" \
    --suite "$suite" --candidate "$candidate" || exit 1
done
python -B bench/performance/verify.py "$out/controlled.json" "$out/dynamic.json" \
  "$out/actions.json" "$out/directory.json" --candidate "$candidate" --out "$out/summary.json"
```

The verifier checks the old package hashes, generated case identities, complete ordering and raw outcomes, then recomputes summaries. It also rejects synthetic false positives using known negative controls. Omit the optional candidate directory to verify archived observations without checking the current source tree. Use `--repeat` for a new repeated experiment. Single-build and filtered pilots are diagnostics and do not satisfy the full-report verifier.
