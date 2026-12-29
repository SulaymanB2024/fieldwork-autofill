# How much repetitive work could a student save on each application?

**These are modeled net seconds per opening. No students were timed.** The observations establish which controls changed, what survived independent checks and how long the software ran. The comparison with manual entry depends on explicit assumptions about human behavior. Show all three scenarios, including losses.

## Major assumptions

* The student already has a reviewed profile and a saved résumé. Report setup recovery separately. Each opening has equal weight within a cohort. The main cohort has one opening per employer. Keep additional openings, development employers and Workday access checks separate.
* The student wants every eligible known fact, including optional ones, plus one uniquely identified required résumé. A required-only sensitivity removes optional entry credit. Both paths include manual completion of any missed eligible work.
* The benchmark covers the screen that was observed. Question interpretation, common final review, essays, declarations, other files, navigation and submission are outside the estimate. If these take equal time on both paths they cancel in net seconds. **Percent saved uses only modeled repetitive work as the denominator.** A whole-application percentage would require measuring those other tasks.
* Human movements and checks run serially with software. The estimate charges the entire panel scan, fill return and extension attachment action. Browser startup, employer page load and the evaluator's delayed observations are excluded. The side panel and cold worker are measured separately. Adding these may overstate a warmed worker's latency or miss panel repaint time.
* The ordinary, fast and power strategies are separate counterfactuals. Their rates, review times, shortcut availability and picker delays are assumptions. No weighted average assumes a particular user mix.

## Calculation

```text
manual    = human input for eligible work + assumed menu waits
assisted  = human input for remaining work + assumed menu waits − shared menu offset
          + panel inputs + preview decision + scan + fill + file action
          + output checks + correction work + failure triage
net       = manual − assisted
saved %   = 100 × sum(net) / sum(manual)
```

Every loss stays signed. For a zero manual denominator the percentage is undefined. A form can save repetitive entry time and still need extensive work before submission. A correct output can also lose time after review and retries.

The unit of motion is a physical key press or an aimed click. An aimed click includes pointing, pressing and releasing. Key chords count their component keys. Capitalization and shifted punctuation count as one character. These choices favor a quick manual path. The decomposition draws on Card, Moran and Newell, [The keystroke-level model for user performance time with interactive systems](https://doi.org/10.1145/358886.358895), *Communications of the ACM* 23(7), 396–410 (1980). The table specifies this experiment's assumed costs in milliseconds.

| Operator | Ordinary | Fast | Power |
| --- | ---: | ---: | ---: |
| One key | 200 | 150 | 100 |
| One aimed click | 1,300 | 1,000 | 700 |
| Preview, diagnosis or triage | 1,350 | 1,000 | 750 |
| Additional output check | 800 | 600 | 450 |
| Search prefix, maximum keys | 4 | 3 | 3 |

### Manual strategies

Recompute motion for the whole eligible set, then for the remaining set. This avoids assigning a separate browser suggestion to each contact field. The motion model assumes direct access to each relevant control, with no extra scrolling or Tab presses across irrelevant fields. Each manual text length comes from the frozen synthetic answer. For phone numbers, count digits only.

| Task | Ordinary manual | Fast copy and browser autofill | Power user |
| --- | --- | --- | --- |
| First text field | Click | Tab | Tab |
| Later text fields | Tab | Tab | Tab |
| Enter text | Type or switch, copy, return and paste with eight keys and one selection click, whichever costs less | Type or retrieve with up to five keys from a prepared clipboard history | Type or expand a prepared snippet with up to three keys |
| Contact suggestion | Enter separately | One click, Down and Enter for the whole group | Tab, Down and Enter for the whole group |
| Checkbox, radio or toggle group | One click | One click | Tab and Space |
| Native select | Two clicks | One click, Down and Enter | Tab, Down and Enter |
| Searchable picker | Select motion plus search prefix | Select motion plus search prefix | Select motion plus search prefix |
| File chooser | Open, select, confirm with three clicks | Two clicks and Enter | One click and four keys |

The fast and power scenarios assume every eligible plain-text name, email, phone and address field in the browser group can be completed together. The exact keys are in `assumptions()`. One remaining contact still costs the whole group action. Prepared sources and snippets take no setup time in these comparisons. Real browser grouping, matching and field order vary.

### What earns credit

1. Start with the blank answer key. Only observed, unlocked blank controls with matching type, picker status and requirement incur manual work. Use `grade()` to verify that both independent post-fill observations match the intended answer. A worker's self-report earns nothing. A searchable field also requires a selected option on both reads or a witnessed city selection under the original grading rule. If a required extension file action follows, each credited fact must remain present, valid and unchanged across both post-file observations.
2. Count a picker delay of 300 ms for each eligible searchable city or school control. A successful product selection can offset this common delay once. Limit offsets by successful observed responses of the corresponding class, by credited controls of that class and by the observed worker duration. The software wait is already included in the worker duration. The observer supplies response counts and no per-field latency. Zero and 1,000 ms alternatives expose this uncertainty.
3. A chooser saving requires an exact extension attachment to the unique required résumé, two retained independent observations, stable post-file checks and zero blocked file requests. A pending, invalid or unobserved file earns nothing. The separate browser-chooser experiment affects neither product credit nor product timing. Server acceptance is unknown.
4. The standard route costs two panel clicks for open and fill. An extension attachment costs a third click in both builds. Optional file probes, their times and their subsequent snapshots are outside this route. The main benchmark still reports their results. With `bundled_pdf=True`, the separate `combinedIfAvailable` sensitivity waives the third click only for a credited file with a unique target and offer plus at least one retained fact. This is an optimistic inference from separate worker traces. The real combined button may have additional preconditions. The `extraAttachScan` sensitivity charges another preview scan after each separate attachment.

Cold trials invoke the worker directly and omit panel repaint, loading the saved file and the panel's follow-up scan. A real panel fill may reuse warmed code from preview. The secondary file-free timings use a real extension document directly and omit the browser toolbar gesture. Neither test measures a human opening Chrome's side panel.

### What costs time

Each started attempt pays one preview decision, its panel actions and the supplied panel scan latency rounded to milliseconds. Each independently observed changed control gets one additional output check. Extra answers on unsupported data, changed prior values, previously unplanned controls and transient changes also receive checks. Every attempted in-scope extension attachment gets one check.

For each uncredited change, charge a diagnosis. If the value reverted on its own, charge no undo motion. Otherwise allow one click for a toggle or file, two for a dropdown, Ctrl+A before replacing a wrong known text answer, or one click and Ctrl+A then Backspace to clear unsupported text. Restore overwritten text from its original length, with a focus click and selection if needed. Manual re-entry of missed facts remains in the fallback work. An uncredited attempted attachment also costs one diagnosis and one recovery click. The model cannot price harms from unintended disclosure or saving an incorrect answer. Report such changes independently.

An invalid or failed started run gets no credit. Charge observed actions and waits plus one triage decision. If the observer lacks a started worker or extension file duration, use the protocol's 33 s or 13 s deadline as a conservative penalty. The row records observed durations separately from charged durations and identifies imputed time. A sensitivity removes these penalties. Missing observations cannot establish how much repair was needed.

Unavailable preflight entries stay in the full draw at zero time saved and no invocation. A preflight application whose worker never started keeps equal observed manual work on both paths and saves zero. Where an initial observation is absent, no manual demand is inferred. Count all scheduled rows, including errors. Never silently intersect successful trials across builds. Recovery charges on unverified outputs are conservative cost assumptions. The separate `unverifiedFiles` count includes blocked requests and missing evidence.

## Reading the outputs

* `manualMs`, `assistedMs`, `netMs`, `savedPct`, `keysSaved` and `clicksSaved` are per opening and scenario. Net motion includes the panel and repairs. `entryKeysSaved` and `entryClicksSaved` show gross motion avoided before those costs. The row retains intermediate costs and counts without copying answer text.
* `summarize` reports the arithmetic mean, median and nearest-rank 5th, 25th, 75th and 95th percentiles. Percentage distributions omit undefined ratios. The aggregate percentage is a ratio of sums. `per100` multiplies sample means by 100 and converts milliseconds to minutes. `compare` requires identical page sets and reports the second build's additional savings. A changed manual demand count flags differences between the two observed initial states.
* Break-even scan time is the current scan time plus net time. Break-even review is the total available time after all other costs divided by checked outputs. Negative thresholds mean even zero time for that component cannot pay back the other costs. Empty denominators return null. Setup recovery divides illustrative one-, three- and five-minute setup costs by mean net savings per opening and rounds up. A nonpositive mean has no finite recovery point.
* Sensitivity cases use the same rows. See `assumptions()["sensitivity"]` for each altered assumption. The cautious case combines required facts only, zero picker or file credit, an extra two seconds per panel invocation and one extra second per output. These stress tests show dependence on modeling assumptions. They do not estimate statistical uncertainty.

## Reproduce the arithmetic offline

From the repository root run `python -B -m unittest -v bench.time_saved.test_model`. The tests use authored inventories and the actual scale grader. They visit no pages and read no study outputs.

```python
from bench.scale.grade import grade
from bench.time_saved.model import assumptions, compare, estimate, inaccessible, summarize

# For each independently keyed application, including failed worker trials
row = estimate(grade(raw, questions), raw, questions, scan_ms,
               panel_clicks=2, panel_keys=0, bundled_pdf=combined_action_supported)
# For each unavailable preflight opening
unavailable = inaccessible(preflight)
# Use complete cohorts in both calls
report = summarize(rows)
change = compare(previous_rows, rows)
```

The numeric `scan_ms` should cover panel startup through enabled preview, excluding the human clicks and the fill worker. Keep the measured latency source and each build's exact archive identity alongside the study.
