# Public employer results for Fieldwork

29 December 2026 · [Fixed sample](../../bench/fresh/sample.json) · [Protocol](../../bench/fresh/README.md) · [Question-level failures](study.json) · [Workday](../workday/README.md)

The engineering build is **0.2.4**. The **127-form comparison** measured **0.2.0 and 0.2.1**. A separately keyed French form and a separate 40-employer Workday exercise bring the total to 168 employers. The three later patches were tested against known failure cases. There is no broad 0.2.4 rate.

## Fixed public cohort

| Build or platform | Facts | Required facts | Remote city pickers | Clean known forms | Visible mandatory items complete | Median ms | p95 ms |
|---|---|---|---|---|---|---:|---:|
| 0.2.0 | 787/1011 (77.8%) | 523/697 (75.0%) | 61/83 (73.5%) | 55/127 (43.3%) | 6/127 (4.7%) | 3548.5 | 12134 |
| 0.2.1 | 929/1011 (91.9%) | 637/697 (91.4%) | 78/83 (94.0%) | 81/127 (63.8%) | 6/127 (4.7%) | 2820.5 | 10703 |
| Ashby | 168/181 (92.8%) | 141/150 (94.0%) | 16/17 (94.1%) | 33/44 (75.0%) | 0/44 (0.0%) | 1393.5 | 4434 |
| Greenhouse | 445/489 (91.0%) | 338/374 (90.4%) | 25/26 (96.2%) | 23/43 (53.5%) | 2/43 (4.7%) | 7329.0 | 15065 |
| Lever | 316/341 (92.7%) | 158/173 (91.3%) | 37/40 (92.5%) | 25/40 (62.5%) | 4/40 (10.0%) | 2482.0 | 8428 |
| 0.2.1 including French case | 935/1019 (91.8%) | 640/700 (91.4%) | 78/83 (94.0%) | 81/128 (63.3%) | 6/128 (4.7%) | 2833 | 10703 |

* 90/127 (70.9%) had all mandatory known facts correct with safeguard checks. 81/127 (63.8%) had all known facts including optional ones. The employer-resampled 95% interval for individual known facts was 89.0% to 94.4%, conditional on this profile and platform mix.
* 6/127 (4.7%) satisfied all detected visible mandatory items. The list was FL002, FL003, FG016, FL019, FL020, FG039. Only 6 of 127 forms started with all required questions directly answerable. A required file appeared on 105 forms, a review decision on 107 and writing on 29. These groups overlap.
* Including the already complete cases, 18 could have met the mandatory rubric if only outstanding résumé uploads were successful. That is an upper bound under a single change. No real attachment or server validation was attempted. No actual application completion or submission rate is inferred.
* 83/91 (91.2%) city and location controls retained the correct value, including ordinary text fields. Only an observed matching native option and a valid stable regional value can earn picker credit. The release allowed region-filter variants on Ashby and public US academic searches. Protocol and product changed together.
* Most frequent known misses by key, with missed / total counts, were expectedGraduation 9/19, location 8/63, school 8/35, student 8/8, gpa 7/11, degreeLevel 6/27, major 4/28, country 4/9. The 0.2.1 engine also changed 9 controls outside the expected set on these pages — FA011, FA013, FG018, FA018, FA036, FL033, FA044. 6 observed known values were incorrect or unverified. This includes the grading discrepancy below.
* Original incomplete or invalid trials — FG005, FG014, FG026. Follow-up incomplete or invalid trials — FG022. They contribute zero facts and stay in the denominator. The guard blocked events on FG005, FG014 for 0.2.0 and FG022 for 0.2.1. A blocked event alone does not identify its origin. Before synthetic data entry, the original and follow-up public pages also triggered 11 and 10 guard events respectively. These pre-fill events are separate from the in-fill counts. No application was submitted. No missing trial receives a timing observation.

## Five missed city pickers

* FG004 (Found Energy), FA011 (Nubank) and FL024 (Cirrus Logic) had no city request admitted by the benchmark gate. The evidence cannot distinguish a widget that never initiated a request from a rejected variant. The observed Boston University selection on FG004 is a school choice and earns no geography credit.
* FL004 (Acceldata) and FL021 (Emerson Collective) received a successful HTTP response but had no confirmed matching city selection. Both are blanks. An API response is insufficient to prove that a selection persisted.
* The other three location misses were combined city and state text fields. They all received both components in the selected 0.2.2 regression. That outcome does not alter the original 83/91 figure.

## Comparison under identical network rules

The precommitted 24-employer subset includes eight per platform. Both products use the same release protocol, evaluator and profile. This is a comparison against our own previous version, with the same-site limitations described in the protocol.

| Version | Facts | Required facts | Remote city pickers | Clean known forms | Visible mandatory items complete | Median ms | p95 ms |
|---|---|---|---|---|---|---:|---:|
| 0.1.1 | 162/220 (73.6%) | 106/139 (76.3%) | 4/16 (25.0%) | 3/24 (12.5%) | 0/24 (0.0%) | 2278.5 | 7995 |
| 0.2.1 | 199/220 (90.5%) | 127/139 (91.4%) | 15/16 (93.8%) | 10/24 (41.7%) | 0/24 (0.0%) | 3458.5 | 10921 |

There were 37 recoveries and 0 losses. The comparison is observational. Browser startup, network and execution order can differ. Outcomes and latencies include the site's client-side behavior.

## Selected regression tests

| Set and version | Known facts | Clean known forms | Unexpected changes | Wrong or unverified |
|---|---|---|---:|---:|
| Six combined-location, link and student forms, 0.2.1 | 55/65 (84.6%) | 0/6 (0.0%) | 1 | 3 |
| Same six, 0.2.2 | 60/65 (92.3%) | 2/6 (33.3%) | 0 | 0 |
| Eight interpretation and safety forms, 0.2.1 | 38/57 (66.7%) | 0/8 (0.0%) | 6 | 3 |
| Same eight, 0.2.3 | 52/57 (91.2%) | 4/8 (50.0%) | 0 | 0 |
| Three multi-intent and portfolio forms, 0.2.1 | 9/11 (81.8%) | 0/3 (0.0%) | 2 | 0 |
| Same three, 0.2.4 | 10/11 (90.9%) | 2/3 (66.7%) | 0 | 0 |

The eight-case set includes the translated listing and a previous guard intervention. All follow-ups target previously observed failures. No improvement on these sets was substituted into the headline. Check the separate [power user evidence](../power/0.2.4.json) for PDF extraction, explicit attachment on a local fixture, two independent confirmations, automatic reuse, revocation and a deliberately triggered submit event.

## Speed and Workday

Two of the original [0.2.3 runs](../speed/paired.json) failed the portfolio-link case. The release narrowed the rule and reran the entire offline comparison. Across the 56 identical offline forms, 0.1.1 passed 56 and 0.2.4 passed 56. On 56 common passes, median worker time changed from 710.0 ms to 318.5 ms. The median of paired reductions was 60.3%. The newer build was faster in 55 cases. These were alternating-order local trials under shared compute. Page load, independent rechecks and human review time were excluded. See [raw timings](../speed/release.json).

Workday required sign-in on 37 of 40 employers. The integrated 0.2.1 build retained 24/24 known personal facts on the three public first steps in a median of 1562 ms. 0 met all visible requirements. Later steps, employer-specific questions, file handling and account access remain outside this measurement.

## Known key limitations

* FL021 requested just a year. The grader compared the observed year 2028 with the full profile month 2028-05 and counted a miss. FG011 asks about a program specialization, which a general student flag alone does not establish. Both remain in the frozen denominator.
* Question labels and requiredness are inferred from observable controls. The inventory may miss a later condition, coalesce related fields or include a field an applicant cannot actually answer. Device performance, access controls, website changes and user characteristics affect transfer.
* Starting with a fully approved structured profile is stronger than starting with a PDF. The bundled PDF reader is limited to unambiguous contact information. Do not treat these numbers as résumé parsing results.
