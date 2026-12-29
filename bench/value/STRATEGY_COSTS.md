# When can a student save time?

`strategy_costs.py` replays the [original model](../time_saved/MODEL.md) and tests one assumption at a time. These are modeled milliseconds per accessible opening. Each cohort keeps failures, unstarted trials and losses. Unavailable openings remain in the draw. No scenario changes a grade, measures student speed or establishes a whole-application saving.

## Why fast students can lose time

Consider four plain name, email and phone controls of length 6, 8, 24 and 10. All four answers persist. A 100 ms preview scan and 200 ms worker are illustrative. There is no document action.

| Strategy | Manual entry | Assisted total | Base net | Net with equal browser checks |
| --- | ---: | ---: | ---: | ---: |
| Ordinary | 9,600 | 7,450 | +2,150 | +2,150 |
| Fast | 1,300 | 5,700 | −4,400 | −2,000 |
| Power | 300 | 4,250 | −3,950 | −2,150 |

One browser suggestion fills the entire group for fast and power users. With even one residual contact they still pay the whole suggestion cost. Equal checks charge each suggested contact on both paths, including fallback. Rechecking prior answers overwritten by a later suggestion could reduce the benefit further. The ordinary path has no browser action by default. Letting that student choose a contact suggestion and check all four answers costs 4,900 ms manually, turning the ordinary gain into a 2,550 ms loss.

Even with zero latency, each plain power-user text entry avoids at most four 100 ms keys and adds a 450 ms check. The two panel clicks and decision cost 2,150 ms. A plain-text-only form with no document therefore loses at least 2,150 ms plus 50 ms per retained fact under the base assumptions. Faster software alone cannot close that gap.

## Reading the cases

* `allEligible` and `requiredOnly` use the same observed intervention. Required-only removes optional demand on both paths and keeps every output check, repair and wait. It models a student who wanted fewer answers, without assuming the product skipped them.
* `groupChecks` charges one check per browser action. `contactChecks` charges one per suggested output. `shortcutChecks` also charges a check for individual copy, clipboard or snippet use when cheaper than typing. Ties use typing. The ordinary browser cases choose the cheaper complete path with or without a contact suggestion, using one click and two keys and retaining the original motion for other fields.
* `cheaperEntry` discounts non-file manual inputs on both paths. `breakEvenEntryFactor` equals one minus aggregate net divided by avoided non-file input time. A factor of 0.8 means a 20% reduction erases the gain at fixed panel, file, review and other costs. A value above one requires slower manual work. Zero avoided input gives null. `netMsPerStart` is the extra cost each invocation can bear before losing the mean gain. Negative values give the deficit.
* `ordinaryShareForNonloss` gives the interval of ordinary user shares for nonnegative mean net against each other strategy separately. Null means no feasible mix or no accessible openings. Each strategy sees the same opening distribution. These thresholds do not estimate actual student composition.
* `keyboardOpen` substitutes a three-key shortcut for opening the panel and keeps explicit confirmation. `twoExtraClicks` prices repeated filtering. Avoiding those two clicks preserves the base result. It adds no benefit over the base.
* `stopAtPreview` models a student who opens and reviews the preview, then uses manual entry if the only eligible work in scope is plain contacts and there is no required résumé or missing known input. Other questions can still require work. This optimistic test assumes perfect recognition at preview, no extra dismissal cost and no worker launch, including on failed attempts that would have timed out. `retainedFactsForegone` counts all product credits given up, including optional ones. Keep this decision with the applicant.

## Reproduce offline

Run `python -B -m unittest -v bench.value.test_strategy_costs` from the repository root. After verifying the corresponding study and time report, run `python -B bench/value/strategy_costs.py 0.3.1 --write`, then repeat with `--verify`. The output at `results/value/strategy-costs-0.3.1.json` contains cohort and site totals without individual answers. Substitute the desired version for other builds.
