# Paired side-panel timing

The question is how long a student would wait for a preview and a visible fill result, and whether a faster result kept the same answers. These are **software timings**. The separate [student-time model](../time_saved/MODEL.md) also budgets human actions, checking and repairs.

## Design and clocks

[The frozen plan](plan.json) specifies 60 distinct primary employers with accessible blank application forms. It takes 24 Greenhouse, 24 Ashby and 12 Lever openings, ranked by a fixed seeded employer hash within site. The two archived builds run consecutively on each opening, one clean browser at a time. The first build alternates within site. The pooled result gives each selected opening equal weight. Its platform mix differs from the full application study. Both development and test employers are present. The report shows that split.

[The runner](panel_trials.py) loads the extension panel document in an inactive 368 × 940 tab beside the active employer page. A normal synthetic profile is already stored. The evaluator adds temporary test host grants to each unpacked manifest. It clicks the panel's Fill button programmatically once. The panel's one-shot listener witnesses that click. It cannot independently rule out additional events. The run excludes PDFs and submission. The clocks use the panel's own document timeline.

| Quantity | Start | End |
| --- | --- | --- |
| `scanMs` | Panel document time origin | The panel exposes enabled Fill and rescan controls |
| `panelActionMs` | Fill click event | The busy action is gone, the original button has been replaced and rescan is enabled |
| `machineMs` | Sum of these two intervals | Excludes the time between preview and click |

The direct clocks cover DOM readiness. They exclude browser toolbar chrome, paint, human reading, pointing, page loading and the later evaluator waits. Headless scheduling, concurrent machine load, page changes and public lookup latency can still affect results. `scanWithDriverMs` and `clickToResultMs` include driver overhead. `observedMs` includes independent delayed readback. These three diagnostic clocks stay in the per-pair evidence.

## Reproduce offline

Run from the repository root. The unit tests use a fabricated 60-pair collection in a temporary directory. They need no archive, network, browser or stored observations.

```sh
python -B -m unittest -v bench.panel_time.test_analysis
```

Once both archives and all 120 scheduled records exist, run the following commands. The analyzer imports protocol helpers from the collection runner, so its Python dependencies must be installed. It starts no browser, launches no collection and reads no scale prediction records.

```sh
python -B bench/panel_time/analyze.py --out results/panel_time/summary.json
python -B bench/panel_time/analyze.py --verify results/panel_time/summary.json
```

With neither flag, the analyzer prints JSON. Creation uses exclusive mode. Verification recomputes the entire report including the analysis source digest. Run without Python optimization so the frozen protocol's assertions remain enabled.

The loader rederives the selection from the sealed blank inventories, verifies the runner and plan lock, and recomputes each archive's digest, manifest version, source digests, protocol digests and temporary grants. It checks the expected files, employer uniqueness, metadata, per-site order, nonoverlapping UTC intervals after key sealing, site stops, started URLs, browser identity, action evidence and clock arithmetic. It grades each observation directly with [the independent scale grader](../scale/grade.py) and the matching sealed answer key. An unstarted observation that lacks an audit receives an empty audit for the grader's file check. It still earns zero credit. The report stores raw record hashes and outcome counts without recopying the answer text.

## Reading the report

**Signed changes are 0.3.0 minus 0.2.4.** Negative milliseconds mean a faster candidate. Positive accuracy points mean more accepted fields. A positive `reductionPct` means less total wait. It equals 100 times one minus the sum of candidate times divided by the sum of reference times on identical pairs. `pairReductionPct` separately describes the distribution of individual proportional reductions. A zero denominator yields null. The median paired change can differ from the change between two medians.

Each `pooled` or `bySite[site]` block contains the following populations.

* `scheduled`, `versions` and `scheduledAccuracy` keep all planned openings. Known-field accuracy is field weighted. Unobserved known answers get zero credit. Status counts preserve failures, unavailable actions and deferrals.
* `preview` pairs both direct scan clocks when both builds reached the guarded click, even if an action subsequently failed. An unavailable Fill action has no direct preview time.
* `matched` requires a rendered panel result and independently measurable trials on both builds. This is the main timing comparison. It includes faster runs that lost answers or introduced errors. Its `accuracy` uses just this paired set. Missing timings remain outside the timing estimate and in scheduled accuracy. Report the paired count beside every speed claim.
* `sameOutputNoNewErrors` is a stricter sensitivity. Both builds must retain the same nonempty set of independently verified field IDs. The map of changed control IDs to both observed values, selections and flags must agree. The candidate may add no field-specific reliability flag, validation count or missing submit control. This excludes no-op wins, different fields with equal counts and even different accepted phone formats. This selected subset can differ materially from the full group.
* `tradeoffs` counts gained and lost IDs separately, including equal-count swaps. It also counts faster pairs with lost answers, with new flags or with neither. Losses and new flags can overlap. Flags include every nonblank grade issue, including structural drift or unusual prior values, plus visible validation and submission signals at each read. These are conservative warnings. A page change can introduce one independently of the extension. `sameInitial` counts pairs with equivalent observed starting values, types, requirement, lock, validity and picker state.
* `byFirstVersion` separates the signed matched changes for each order. The planned crossover balances which build goes first within each site. Incomplete pairs can disturb that balance.

For example, `report["pooled"]["matched"]["machineMs"]` has both time distributions, the paired `deltaMs` distribution, relative reductions, faster/tied/slower counts and uncertainty. `pairs` retains every opening, run order, both builds' counts and clock readings, independent grade eligibility and signed differences where available.

## Uncertainty

The preassigned unit is an employer pair. Each 95% percentile interval uses 10,000 seeded bootstrap resamples of whole pairs with replacement within site and first-version strata. Stratum sizes stay fixed within each analyzed population. Recompute the paired mean change, median change, ratio-of-sums time reduction and field-weighted accuracy difference on each draw. This preserves covariance within a page and avoids treating fields as independent observations. Quantiles use nearest rank, with the ordinary midpoint median for even samples.

Singleton strata contribute a fixed pair on every draw. `singletonStrata` identifies that limitation. Intervals are null if no stratum can vary, or a rate denominator vanishes in any draw. `signP` is an exact two-sided binomial sign probability under independent fair signs, omitting ties. It is null without non-ties. View these as descriptive checks. No multiple-comparison adjustment is applied. Small strata, deterministic ordering, varying servers and selection on observed success limit inference. The intervals characterize these employers under this design. They do not measure repeated-run noise on one page or establish a causal effect for all job sites.

## Preview cost for student time

```python
from bench.panel_time.analyze import scan_ms
from bench.time_saved.model import estimate

latency = scan_ms(report, raw["site"], version)
row = estimate(graded, raw, questions, latency, bundled_pdf=(version == "0.3.0"))
```

Use the independently graded **scale** trial and its measured worker return in this call. `scan_ms` returns the site and version median in milliseconds on `preview` pairs. It retains half milliseconds and raises on absent, unknown or inconsistent cells. The same values appear in `report["scanMs"][site][version]`. There is no pooled fallback. The side-panel action clock includes the fill and must stay out of this addition to the worker duration. A separate cold worker plus a representative scan is a modeled approximation to actual panel use.
