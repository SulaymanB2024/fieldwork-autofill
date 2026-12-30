# Fieldwork engineering handoff

The product goal is the time a student saves after checking and fixing the form. Measure a matched result first. Then report waiting time, retained answers and remaining work. Give up a fast result if it assigns the wrong person's data, guesses a declaration, writes into a repurposed field or silently loses an edit.

## Which evidence answers which question?

| Question | Evidence | Limit |
| --- | --- | --- |
| How many applications reach review? | [584-opening study](../bench/scale/README.md), [stricter identity audit](../bench/confirm/identity.md) | These are public first-page forms on three platforms. Workday has a separate population. |
| How much time does the panel take? | [0.2.4 and 0.3.1 pairs](../results/recheck/panel/summary.json), [paired design](../bench/confirm/README.md) | The automated clock ends at the result. A student still has to read it. |
| How much work is left? | [Time model](../bench/time_saved/MODEL.md), [manual alternatives](../bench/value/STRATEGY_COSTS.md), [handoff estimates](../results/value/handoff-0.3.1.json) | Reading, correcting, typing, uploading and switching windows have assumed costs. |
| What does learning save on a return visit? | [Eight-application experiment](../bench/habits/README.md), [repeated prompt audit](time-and-learning.md) | Empty-profile cold trials cannot answer this. |
| How do we avoid credit for a wrong answer? | [Independent grading](../bench/scale/crosscheck.py), [identity checks](../bench/confirm/identity_check.py), [synthetic counterexamples](../bench/confirm/test_identity_check.py) | Matching controls exactly can discard legitimate answers on forms with cosmetic changes. Publish both estimates. |
| How do we measure a new build? | [New draw and study order](../bench/confirm/README.md), [guest-screen survey](../bench/confirm/workday.md) | Never replace failed visits. Do not reuse reviewed employers as unseen examples. |

## Earlier live evidence

The 584-opening internship draw had 573 accessible application forms. Of those, 311 were first observations for the primary employer sample, including 249 on the test split. Another 262 were additional jobs. Multiple postings can share one employer's template. Builds saw different live page states on different dates. The table preserves failed visits in each denominator.

| Build | Correct known / 4,996 | Required / 3,814 | Cities / 340 | All known correct / 573 | Locally complete / 573 | Stricter complete / 573 | If résumé always worked / 573 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [0.2.4](../results/scale/analysis/0.2.4.json) | 4,528 | 3,437 | 308 | 310 | 52 | 43 | 59 |
| [0.3.0](../results/scale/analysis/0.3.0.json) | 4,343 | 3,277 | 214 | 268 | 44 | 42 | 51 |
| [0.3.1](../results/scale/analysis/0.3.1.json) | 4,291 | 3,240 | 282 | 303 | 54 | 45 | 61 |

**Known** means a blank with a supported answer in the locked synthetic facts. **Locally complete** requires all remaining required work to be resolved under the original study rules. **Stricter complete** adds stable page, control and answer checks in the [historical audit](../results/confirm/historical.json). **If résumé always worked** is a counterfactual. It grants the file assumption and keeps every other blocker. A PDF selected locally does not demonstrate server acceptance. No applications were submitted.

The 0.3.1 result retained all 52 original completions. It also left more supported fields unfinished overall. The cost of those misses matters to students who would have to finish manually. Across 503 forms, at least one required item went beyond the profile and résumé. Perfect handling of those inputs alone could take at most 70 forms to a locally complete state on this inventory.

The paired panel revisit scheduled 60 applications. Both builds ran on 49. The narrower set with the same outputs and no added errors had 37 pairs. Average panel wait went from 2,345 to 2,355 ms. The resampled interval for the paired mean difference was about −241 to +268 ms. This does not establish a speed gain. Of 27 faster attempts across the wider matched set, three lost a field. Those tradeoffs remain visible.

In the [60-employer Workday draw](../results/scale/analysis/workday.json), 57 required sign-in and one was unavailable. The [two first screens](../results/recheck/workday.json) yielded 15 of 16 literal expected answers and 16 with accepted aliases. The tests stopped before advancing. A first screen cannot establish multi-step completion.

## What changed for 0.3.3

1. **Preview and review.** The panel loads its profile and active tab together, then checks tab identity again before any action. The engine reuses headings and password checks during a read-only traversal. [Preview timings](../bench/preview/README.md) include the subsequent fill. [Next required](../bench/navigation/README.md) verifies the destination before focusing it.
2. **Protect existing answers.** The engine rechecks a native control after focus, verifies the current label and format, and preserves edits. Undo requires the matching document and transaction. A worker or panel can carry the latest 12 action receipts in memory. Losing both or reloading a document can invalidate Undo. Read [field cases](../bench/answer_preservation/) and [the installed frame checks](../tests/frame_undo.py).
3. **Use profile facts in context.** [Contact](../tests/contact_paths.py) and [geography](../bench/location_context/checks.cjs) checks distinguish applicant, institution, employer, reference and other recipients. [Academic checks](../bench/academic_context/) separate a current program from earlier records. [Work history checks](../tests/chronology.py) use defensible date order when a form asks for ranked jobs.
4. **Save review effort.** [Short responses](../bench/choices_ui/README.md) require deliberate user input. [Pending drafts](../bench/drafts/contract.cjs) stay associated with a verified question. The [local model](../extension/intelligence.js) needs corroborating examples from distinct pages and can abstain when another profile key competes. It offers a suggestion for the student's approval.
5. **Diagnose refusal.** The [panel driver](../bench/confirm/panel_trial.py) distinguishes changed addresses, extra tabs and blocked events. It records only the first observed reason in the diagnostic. A missing check cannot authorize a write. The worker study keeps the older, coarser reporting.

## Isolated work

The [one-click saved link](../bench/link_tray/README.md) and [explicit two-program chooser](../bench/program_select/README.md) run in temporary copies of 0.3.3. They are excluded from the fresh comparison. We compare the link shortcut with paste from a ready clipboard. For a multi-field choice, a site may save early edits before it changes a later prompt. Refusing a success receipt and preserving local Undo cannot reverse a remote save.

## New comparison

The three public cohorts have different purposes. The new internship snapshot left only three eligible unseen employers. A separate sample draws 120 previously unseen graduate employers. Another 89 postings are new internships at familiar employers. Each uses a fresh profile. The 100 Workday employers are a separate signed-out study. Keep these populations separate in any performance claim.

Register source digests and the schedule before inspecting live pages. Review anonymous questions against the synthetic facts before either build runs. Preserve both blank-page and trial failures. Report locally retained answers, stable completion and matched panel wait separately. Do not treat human writing, account access or remote file acceptance as solved. Use the [confirmation guide](../bench/confirm/README.md) for the commands.
