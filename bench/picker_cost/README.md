# Fieldwork picker timing lab

## Recommendation

Keep the current response budgets and guards. Two faster schedules selected a stale option ID even though the label, ownership, visible result and internal verification agreed. The two independent patches here are candidates for offline browser testing. Neither changes timers or starts concurrent writes.

The clock harness reads the modules in an unpacked 0.3.2 archive. Two rejected designs are retained as negative controls. The [transformations](variants.cjs) run in memory only.

```sh
unzip -q versions/0.3.2.zip -d .tmp/picker-base
node bench/picker_cost/trial.cjs .tmp/picker-base/extension
python -B -m unittest bench.picker_cost.test_browser
python -B scripts/reap.py python -B bench/picker_cost/browser.py --out .tmp/picker.json
python -B bench/picker_cost/browser.py --verify .tmp/picker.json
```

## Supported findings

**Skip impossible searches before focus.** In the preflight arm, the education guard checks the existing resolver against a singleton containing the desired answer. For this resolver, a rejected self-match means the normalized query is blank or specifically excluded. It cannot match any other list. The city guard rejects a region that normalizes to an empty string. Its state alias set would always be empty. Five synthetic impossible searches avoided 6,250 or 6,550 virtual ms each with no focus, query text, click or success claim. Punctuation-only placeholder values are narrow cases. Upstream academic validation already rejects several non-answers, including “Other”. Frequency and end-to-end impact are unknown.

**Reduce repeated layout reads.** In the filtered arm, city candidates are tested for a label match before checking geometry. Education retains the first eligible option to preserve the exact search trigger, then every possible direct or broad match. The initial degree read remains complete because its unmatched revision needs all labels. Each interaction reads fresh options and verifies uniqueness again. Preserve this coupling if the resolver gains new aliases.

A virtual list with 250 eligible rows, the match last and a successful click after three stability checks produced the following counts per picker. Geometry and style columns each count calls to the corresponding API on row elements. The synthetic clock assigns zero duration to DOM reads.

| Picker | Original geometry / style | Filtered geometry / style | Original / filtered innerText reads |
| --- | ---: | ---: | ---: |
| School or discipline | 1,000 / 1,000 | 8 / 8 | 1,004 / 1,008 |
| Degree | 1,000 / 1,000 | 256 / 256 | 1,004 / 1,007 |
| City on three widget types | 1,000 / 1,000 | 4 / 4 | 1,004 / 1,004 |

The candidates, separately and together, matched the baseline on 131 synthetic paired cases each, including chosen identity, input and mouse events, visible text, keyboard events, verification and virtual duration. These include late correct results, competing campus rows, disabled and hidden duplicates, cancellation, manual edits, owner replacement, changes on mousedown, degree fallback and unresponsive menus. The negative conditions share existing limitations of the real picker. Equality with baseline does not prove browser equivalence.

## Rejected schedules

| Experiment | Ordinary virtual duration | Counterexample |
| --- | ---: | --- |
| Wake on complete school listbox remount | 735 → 600 ms | The first result at query +315 ms has an obsolete ID. A replacement at +405 ms fixes the ID. The earlier schedule clicks the obsolete ID and reports success. |
| Wake on complete city listbox remount | 510 → 375 ms | Same stale-result sequence. |
| Filter a discipline immediately on a visible minimum-character prompt | 2,600 → 1,750 ms | An early filter sees a cached matching row during catalog hydration. The correction arrives at 1,810 ms. The candidate still clicks too early even when it preserves the original earliest 1,750 ms commit deadline. |

## Limits and next check

The Node harness uses the actual policy, picker modules and engine observer factory with synthetic nodes, event order, focus and timers. It never opens a browser or uses a network. Its option keys provide an external identity check. It runs no panel, full inventory, worker, final settling pass, network or rendering. The expensive DOM calls may overlap browser caches, and reading hidden labels can add work. Before adoption, compare each arm on fresh offline fixtures, including long hidden lists. Use paired elapsed time through final readback, delayed second checks of selected keys, preserved edits, no navigation or submissions and unchanged preview plus Fill time. Keep every correctness failure in the denominator. No measured browser speedup is claimed.

## Chrome comparison on authored menus

The browser test compares only the layout filter to the archived picker. It runs the actual picker and menu observer in a fresh, offline Chrome document for each attempt. The worker and panel are absent. A token supplies a stable prompt for this isolated comparison. Every arm is served the same locally authored fixture and a competing, unowned list with the same label. It uses the original timers. Start order, option position and list visibility are fully crossed for six widgets at three sizes. Half of the tasks mask every distractor, including one hidden duplicate of the correct option. The other half contain visible distractors. These equal weights stress the algorithm and do not estimate production frequencies.

Measure from picker call through its first verification, including synchronous list construction in the fixture. Require the exact independent option ID, one selection, correct label, unchanged neighboring controls, no further actions, no invalid input and a second matching read 180 ms later. The second check is outside the clock. A failed attempt blocks a timing conclusion. Report both slower and faster cases. Small differences below the variation across runs do not justify more code in the product. Only a separate full-application comparison could support a student time claim.
