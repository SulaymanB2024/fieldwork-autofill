# Fieldwork autofill research and data

Start with [the field study](../docs/field-study.md), [the engineering blueprint](competitors/blueprint/Autofill-blueprint.pdf) and [the build table](study/builds.csv). The results cover what happens after a student brings a profile to an application. The engineering objective is to save the student time through final review, including any work to fix mistakes.

This snapshot preserves the stopped study at [dcb50f5](https://github.com/SulaymanB2024/fieldwork-autofill/commit/dcb50f5668913d5ee78eeec4168fe79ca97636fb). The handoff adds research and offline exports. No new visits were run. All Fieldwork visits used synthetic applicant data. No applications were submitted. Local file retention cannot establish whether an employer would accept an upload.

## What determines completion

The earlier Simplify internship draw covered 584 openings on Ashby, Greenhouse and Lever. The 573 accessible applications included repeated employers. Results below retain failed visits in the denominator. The same pages could change between builds.

| Fieldwork build | Profile facts correct | Required facts correct | Cities correct | Locally complete | Stricter audit | If the résumé worked |
|---|---:|---:|---:|---:|---:|---:|
| 0.2.4 | 4,528 / 4,996 | 3,437 / 3,814 | 308 / 340 | 52 / 573 | 43 / 573 | 59 / 573 |
| 0.3.0 | 4,343 / 4,996 | 3,277 / 3,814 | 214 / 340 | 44 / 573 | 42 / 573 | 51 / 573 |
| 0.3.1 | 4,291 / 4,996 | 3,240 / 3,814 | 282 / 340 | 54 / 573 | 45 / 573 | 61 / 573 |

**Most forms still need a decision.** On 503 of 573 forms, at least one required item fell outside the available profile and résumé. Perfect handling of both would put the ceiling at 70 of 573 (12.2%) under this rubric. Sponsorship came up on 307 forms, work authorization on 268, work location on 172 and writing on 167. These sets overlap. A fast way to review and reuse a verified answer in the right context matters more than hiding those prompts. Leave employer-specific declarations for the student to confirm.

**A speed improvement remains unproven.** The automated worker median fell from 2,841 ms in 0.2.4 to 1,871 ms in 0.3.1 across different successful runs. In the [paired panel revisit](../results/recheck/panel/summary.json) 49 of 60 pairs ran on both builds. For the 37 with matched output and no added errors, mean time to panel result was 2,345 vs 2,355 ms. The resampled interval for the mean difference spanned approximately −241 to +268 ms. Neither clock measures human reading or correction. [Modeled savings](../bench/time_saved/MODEL.md) depend on the assumed costs.

**Learning has an upfront cost.** Teaching two repeated link prompts [reduced browser inputs from 43 to 29](../results/habits/0.3.0/README.md) on eight authored applications at one portal. It cost six extra inputs on the first two and broke even on the fourth. In a separate [recurrence analysis](../docs/time-and-learning.md), only 29 of 546 mandatory review controls matched wording at two other employers. Use the saved context, control type and subject of the question before reusing an answer.

**Workday needs separate reporting.** Of [60 employers](../results/scale/analysis/workday.json), 57 required sign-in and one posting was unavailable. The [two accessible first screens](../results/recheck/workday.json) yielded 15 of 16 literal matches, 16 with accepted aliases. No subsequent pages were tested.

## Stopped comparison of 0.2.4 and 0.3.3

[The protocol](../bench/confirm/README.md) locked the opening list and grading rules in advance. The [blank-page records](../results/confirm/blank/) yielded 193 eligible forms out of 212 public openings, with 1,448 profile facts, 298 file controls, 1,511 review items and 115 writing prompts. Only three eligible internship employers were new.

The study stopped with **70 pairs** recorded. There were 136 runs, three guard failures, one invalid visit with a blocked submit event, and a start marker for the next visit without a result. The two builds kept their own failed visits. These are descriptive results from the recorded portion only. Do not extrapolate to the full draw or combine the three markets into a single estimate.

| Recorded cohort | Pairs | 0.2.4 correct facts | 0.3.3 correct facts | 0.2.4 stricter complete | 0.3.3 stricter complete |
|---|---:|---:|---:|---:|---:|
| Graduate, new employer | 33 | 160 / 194 | 148 / 194 | 7 | 7 |
| Internship, returning employer | 36 | 251 / 321 | 237 / 321 | 0 | 0 |
| Internship, new employer | 1 | 3 / 3 | 3 / 3 | 0 | 0 |

The separate new [100-employer Workday study](../results/confirm/workday/plan.json) had a plan only. The panel comparison and a complete 0.3.3 estimate remain open. The [trial records](../results/confirm/trials/) include failures and start markers.

## How to use the tables

| File | Unit and use |
|---|---|
| [builds.csv](study/builds.csv) | 32 rows by study, cohort, build and platform. Choose platform `all` or the individual platforms to avoid double counting. |
| [openings.csv](study/openings.csv) | 1,892 scheduled opening and build records, including inaccessible pages. Filter on `eligible` for the grading denominator and on `measured` for valid worker timing. |
| [profile-fields.csv](study/profile-fields.csv) | 16,024 expected profile-field checks across builds. Unobserved fields remain visible. |
| [student-work.csv](study/student-work.csv) | 8,681 required controls outside the profile and standard résumé across builds. Group by topic and count distinct pages within a study and build to estimate incidence. |

Join on `study, cohort, build, page, platform`. The row index identifies a control within its own table. Several rows can refer to one form. Pick one build when counting unique opportunities. Empty cells denote unavailable measurements. IDs link to the [historical analysis](../results/scale/analysis/) and [new study sample](../bench/confirm/sample.json). All times in the exports use milliseconds.

- `correct / known` measures supported facts. `requiredCorrect / requiredKnown` narrows that set to mandatory facts. `allKnown` and `requiredFacts` are form counts.
- `endToEnd` measures local readiness for review. `strict_auditedEndToEnd` adds the [page and control identity checks](../bench/confirm/identity.md). `assumingResume` models a working résumé step. `profileOnlyCeiling` assumes perfect handling of available facts and the résumé. Use `eligible` as the denominator for these form counts.
- `workerMs` measures the automated part of an individual run. `medianWorkerMs` is the median among measured records in a group. Use the paired panel study for matched timing.
- [export.py](study/export.py) verifies the locked order, trials and saved grades offline. With the full repository and its dependencies, run `python -B handoff/study/export.py --verify` from the repository root. The script compares regenerated CSV bytes with the saved files.

## Evidence and engineering map

- [Simplify and Jobright blueprint](competitors/blueprint/Blueprint.md) and [profile-to-field traces](competitors/blueprint/evidence/Profile-to-field.md) cover field identity, writing, recovery and verification. [Simplify metrics](competitors/blueprint/evidence/Simplify-metrics.md) and [Jobright metrics](competitors/blueprint/evidence/Jobright-metrics.md) show why progress signals need an independent outcome check.
- [Five-product study](competitors/five-products/README.md) and [13-product inventory](competitors/corpus/manifest.json) cover 356 static findings, 19 REA runs, 268 function extracts and 640 ordered helper evaluations. [Conclusions](competitors/corpus/takeaways.json) and [151 proposed checks](competitors/corpus/acceptance.jsonl) distinguish observed behavior from proposed tests. Third-party extension packages and their source are excluded.
- [Competitor preflight](competitors/live-preflight/README.md) checked 24 public postings. Neither test profile was signed in. Zero of the planned 120 Simplify–Jobright pairs were scored, so there is no head-to-head completion or latency ranking.
- [GitHub survey](engineering/lab/github.json) records 53 queries, 729 unique hits, 25 reviewed projects and 89 findings. [Architecture](engineering/lab/architecture.json), [evidence](engineering/lab/evidence.json) and the [interactive lab](engineering/lab/index.html) accompany the study. [Combined exports](exports/) include earlier snapshots. Use the tables above for the stopped comparison.
- [Engineering notes](../docs/engineering.md), [independent review](../docs/review-0.3.0.md), [additional systems, résumé import and experimental branches](engineering/branches.md), [0.3.3 source](../extension/), [archived versions](../versions/) and [release checks](../results/release_qa/0.3.3/) preserve the implementation and tests.
- [External synthetic email test](../results/mail/external.json) classified 23 of 40 messages correctly, missed four receipts and produced zero false receipts. The [remaining mail results](../results/mail/) and [classifier](../mail/) document the other test sets. No student inbox was used.

The data-only attachment contains the tabular records, JSON, study protocols and notes. Code, browser reports, images, the PDF and extension archives are in the full project snapshot. Historical instructions inside individual studies refer to the original working directories. Use the pinned revisions in the branch guide to reproduce separate prototypes.
