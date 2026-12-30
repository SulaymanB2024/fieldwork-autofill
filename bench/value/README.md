# How much work remains at handoff?

These calculations use Bench Scale's frozen questions, independent grading and the predeclared time model. Neither result changes an application grade. Run offline with assertions enabled.

## Inventory

Each opening belongs to exactly one group.

1. The preflight could not confirm the application.
2. The application qualified but the trial could not be measured.
3. A changed value, failed validation, lost control, new question or another quality issue requires checking the form. This includes issues on optional controls.
4. All required items passed the local checks.
5. The remaining applications have visible gaps that can be counted on the current screen.

Only groups four and five contribute to proximity counts. All openings remain in the draw, and groups two through five remain in the accessible denominator. A required résumé leaves the gap count only if Fieldwork selected it and retention and post-file checks succeeded. The browser chooser cannot earn this credit. Repeated prompts remain separate. One required control may need substantial work.

`cumulativeClearIncludingComplete` includes actual completions. `onlyUnansweredReview` excludes completed forms and excludes any outstanding résumé, document, blank known fact, or essay. Its topic names organize questions for the applicant. They do not imply that a question is binary, quick to decide, or permissible to infer.

`inventorySensitivity` counts existing completions plus forms whose sole remaining constraints fall within the stated category. `both` combines blank known facts and one unproven résumé. `onlyEssayDraftsAdded` assumes all required essays were written and approved. `otherQuestionsAnswered` assumes the applicant answered all remaining required review prompts. `resumeAlwaysWorks` reconciles exactly to the locked file sensitivity. These scenarios overlap. They assume an unchanging screen, no new questions and no new errors. Even a successful selection can trigger more requirements or fail server validation. The scenarios are neither performance claims nor forecasts.

Run `python -B -m unittest bench.value.test_opportunities` for synthetic tests. After verifying the corresponding Scale study, use `python -B bench/value/opportunities.py 0.3.1 --verify`. Use `--write` to create a new file and substitute the relevant version. The verifier checks every group against the published count of completions and the independent résumé sensitivity.

## Where can engineering save the most time?

`levers.py` checks the arithmetic of the [student time report](../time_saved/MODEL.md) against its input records. It then changes one cost at a time. The gains are signed milliseconds per accessible opening. Imputed timeout penalties and failed starts remain in the baseline. A speedup applies only to an observed interval. Worker gains stop at the shared menu wait, even when that removes the entire estimated benefit. Preview time on the broad sample uses a platform median. The matched panel experiment supplies the direct software timings.

A second calculation asks how much avoiding the remaining required typing might help. A field must have been measurable, initially eligible, consistently empty at all applicable reads, and absent from the original credits. The model recomputes the entire remaining manual bundle, including any shared browser contact suggestion, and charges an additional check for every new answer. It gives no extra credit for menu waits. It assumes no extra delay, page changes or new errors. The new checks can cost more than the avoided actions. Results by field type overlap because the manual path shares actions. Combining competing estimates would double count savings.

One click is a cost unit, independent of whether a shortcut can remove that action. The review and repair scenarios are also sensitivities. They cannot authorize unattended decisions. These calculations do not change completion, predict adoption or measure any student's speed. Version 0.2.4 here uses the first set of panel timings. Use the matched recheck time report for its direct comparison with 0.3.1.

Run `python -B -m unittest bench.value.test_levers`, then `python -B bench/value/levers.py 0.3.1 --verify` once the cost reports exist. Use `--write` to create a new file.

## Which answers recovered?

`trajectories.py` matches the pinned fact identifiers and whole forms in version order 0.2.4, 0.3.0 and 0.3.1. A history of `101` means that a fact or form passed, failed and passed again. This is a recovery. A history of `001` is a new success. For example, adding recoveries to a count of gains versus 0.2.4 would overstate progress.

The main counts include unmeasured attempts as failures. The measurement mask and a restricted set of forms with usable observations on every attempt separate browser access from outcomes. The pairwise counts also distinguish changes on two measured forms from changes coinciding with missing evidence on either side. The single changed required fact breakdown is descriptive. An optional-field error, a changed site, a file or a validation state could have changed at the same time. Repeated openings do not represent independent employers.

Use `python -B -m unittest bench.value.test_trajectories` to check all eight trajectories, including changes in input order and invalid evidence. After verifying all three studies run `python -B bench/value/trajectories.py --write` followed by `--verify`.

## What accounts for the software wait?

Use `python -B -m unittest bench.value.test_stage_time` then `python -B bench/value/stage_time.py 0.3.1 --verify`. Create missing results with `--write`. The timer starts at worker invocation, excludes the initial preview and ends before the independent observation and document checks. It includes initialization and all elapsed menu waits. The at-most counts keep failed or missing measurements out of the numerator. Use the accessible count as the operational denominator.

Only one instrumented frame with coherent clocks can contribute to phase totals. Rounding differences up to five milliseconds remain signed to preserve the total. The duration for a whole trial remains available even if its phases cannot be separated. Percentiles use nearest ranks for the upper tail. Neither medians nor percentile estimates are additive. The city and education groups depend on requests actually observed, so their membership can change across versions. Use matched click trials for speed comparisons and the student time report for task-level estimates.

## Which students might save time?

`handoff.py` reproduces every usable cost record from the saved observations. It pairs the two builds before subtracting the net time estimates. Positive additional milliseconds mean the candidate is estimated to save more time than the baseline. Both the initial and the remaining manual entry costs change together when the strategy changes. The estimates use the same answers across strategies and award no time for work that was never attempted. An unstarted trial contributes zero time saved. A failed start can cost time. A fast failure cannot become a verified completion.

Use [the alternate workflow assumptions](STRATEGY_COSTS.md) to interpret the seven cases. The two extra ordinary scenarios price access to a shared browser contact suggestion, with and without checking each output. The extra fast and power cases add checking time for shortcuts and browser suggestions. Required-only demand cannot cancel costs for optional outputs actually produced. The cold calculation includes every eligible opening and its file workflow, using the local platform's median preview time. With no preview data for a represented platform in a new population, that aggregate stays unavailable. The direct calculation is conditional on matched panel pairs and does not include a file.

Every opening has equal weight within the population. Repeats can share an employer. To estimate the uncertainty of the average, sum the deviations from that average within each employer, square each employer sum, then add and multiply by `G / (G - 1) / n²`. Here G counts employers and n counts openings. The standard error is the square root of this quantity. Approximate 95% intervals extend 1.96 standard errors to either side. They are suppressed for fewer than 30 employer groups or zero estimated variance. They describe variation among these employers under the stated model. They cannot quantify the effects of incorrect assumptions about a student's speed, a different employer mix, historical tuning, omitted costs, or measurement errors. Reading several alternatives increases the risk of chance findings.

After the underlying time reports are verified, run `python -B -m unittest bench.value.test_handoff` and `python -B bench/value/handoff.py 0.3.1 --verify`. Use `--write` for a new output. Each candidate is compared with 0.2.4. The 0.3.0 and 0.3.1 comparisons revisit the same openings. The 0.3.3 comparison uses the fresh study only.

The original model assumes a wrong text answer will be selected and replaced. When the manual path would leave the field blank, the cleanup sensitivity adds one focus click and one deletion key. This includes optional outputs under required-only demand. It also removes one repeated check, diagnosis and click when the separate file action is observed to change a stable, initially empty, non-résumé file control and both later reads agree. One removal and diagnosis remain. Missing reads receive no discount. These are alternative estimates only.

`transitions` counts starts and measurements using the baseline bit first. A `10` measurement means only the baseline was measured. Changes in the number of credited facts and changes to the cost of the manual task are reported separately. This distinguishes savings that may reflect a different form or a missed start from a faster attempt on the same work.

## Which forms can the supplied inputs cover?

Run `python -B -m unittest bench.value.test_requirements` and `python -B bench/value/requirements.py --verify`. The [requirements report](../../results/value/requirements.json) reads the reviewed blank inventory and validates the study seal. It does not open the extension trials. Each study population and each platform has its own draw, access counts and requirement breakdown.

For every form with required controls, remove all fields answerable from the supplied profile, all independently approved defaults and each known résumé field. The exact number of remaining mandatory controls appears in `remainingHistogram`. The cumulative totals include zero and count repeated prompts separately. A review prompt needs the student's input. A topic is a routing suggestion and conveys no permission to choose an answer. A second document must actually be available and appropriate.

In `sufficientInputs`, each scenario starts from the same perfect profile and résumé assumption. For example, `plusWriting` counts forms whose only remaining work is writing and forms that already have everything. `plusStudentAnswers` grants all non-writing review prompts. These are overlapping, optimistic counts on a static screen. They do not account for validation, later questions, file retention, the time to compose text or a decision to stop applying. They must never be substituted for observed completion counts.

## After Fill on the new draw

Run `python -B -m unittest bench.value.test_remaining`. After verifying the [frozen grades](../confirm/README.md) and `requirements.json`, run `python -B bench/value/remaining.py --write` once and repeat with `--verify`. The analysis joins those sources for each population and platform in `results/value/remaining.json`.

* The original handoff classification above governs `clear`. `identityChecked` also requires no identity warnings, verified required defaults and agreement on credited facts. A form with a new alert drops out of the counts of remaining controls. It stays in the denominator.
* `exact` separates zero, one and two remaining controls. `nearWork` separates the kinds of work. For example, `2/review` means two student questions and `2/known+resume` means one missing supported fact and one unproven required résumé.
* `transitions` counts each opening once, baseline then candidate. `near` means exactly one or two remaining items. The change in the number of controls is computed only on pairs where both counts are observable. One long answer may take more effort than several selections.
