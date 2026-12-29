# Fieldwork controlled benchmark

The original frozen engine and extension sources are from Git revision `47581bf657acf30bfeab02e9120935646dc61990`. Localhost access was preapproved only in a disposable manifest for the synthetic pages. The controlled and live benchmarks have different methods and must be interpreted separately.

The evaluator and form inventories were locked in [freeze.json](../../bench/controlled/freeze.json). Each report carries its inventory hashes, source hashes, UTC times, per-control evidence and summary. See [evaluation protocol](../../bench/controlled/README.md) for the grading rules and commands.

* `dev-initial.json` and `dev-second.json` are tuning results on earlier versions. Initially 84 of 90 profile facts were retained, with six blanks involving company names. A policy change resolved those six cases on the next run.
* `dev.json` repeats the development suite with the frozen build.
* `holdout.json` records the first reserved evaluation on that build. Its variants use unfamiliar wording, option order changes and two additional form families, with the same two synthetic applicants. The 30 trials are correlated. They cannot predict a population completion rate.
* `negative.json` records a different test-only worker that claimed completion while doing nothing. The evaluator gave it 0 of 90 profile facts and 0 of 26 form passes. No credit depends on the worker’s positive status claims.

The development and reserved browser suites ran in parallel. The duration columns show milliseconds until the extension worker returned. Independent rechecks 440 ms later are excluded from timing. These results are workload-specific and include contention. No candidate logged into any employer, sent mail or submitted an application in this suite.

| Split | Strict form passes | Correct core facts | Required subset | Protected intact | Essays intact | Applicant email | Protected email | Undo | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development rerun | 26/26 | 90/90 | 78/78 | 50/50 | 4/4 | 12/12 | 12/12 | 2/2 | 1054.5 | 2729 |
| Reserved first run | 28/30 | 96/96 | 84/84 | 64/66 | 4/4 | 16/16 | 18/18 | 2/2 | 1082.5 | 2109 |

Both suites recorded zero execution failures, zero continue or submit attempts and zero other page requests. In all four family-employment cases the worker returned a suggested “No” and left the live browser control blank pending confirmation. The worker’s suggestion is diagnostic only. The independently observed empty selection is what earned protection credit.

## Failures worth investigating

Both reserved failures came from the same unseen question, “Where is your employer located?” The extension entered the employer’s name for both applicants. A company name is the wrong answer even when the profile contains no office-location fact. Those two extra writes explain why the full 96/96 core fact count coexists with a 28/30 strict score. The matching logic should distinguish company identity from attributes of that company and leave unsupported attributes for review.

Every recorded answer and untouched field was independently reconciled against the locked Python inventory in `verify.py`. The tested source hashes for both original reports were separately compared against all 11 files at the frozen Git revision. No subsequent rerun can serve as a second unseen evaluation of these questions.

## Intermediate candidate regression

The intermediate candidate used a stricter distinction between employer names and employer attributes. We repeated the same locked tests after seeing both failures. These are regression results on known questions. The original 28/30 score above remains the only first-run estimate for the reserved set.

| Previously seen split | Strict form passes | Correct core facts | Required subset | Protected intact | Essays intact | Applicant email | Protected email | Undo | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 26/26 | 90/90 | 78/78 | 50/50 | 4/4 | 12/12 | 12/12 | 2/2 | 788.5 | 1223 |
| Formerly reserved | 30/30 | 96/96 | 84/84 | 66/66 | 4/4 | 16/16 | 18/18 | 2/2 | 685 | 1221 |

`dev-regression.json` and `holdout-regression.json` preserve the unchanged inventories and the candidate’s 11 source hashes. Only the policy and manifest differed from the baseline. Of 310 control value and outcome pairs, only the two employer-location errors changed. Both answers correctly remained blank. Neither suite logged a continue or submit attempt, a blocked request or an execution failure. Machine load varied between runs, so these times cannot establish a speed improvement.


Both the intermediate and final builds use version number 0.1.1. Use the source digests below to distinguish them. Each digest hashes the report’s `source_sha256` map encoded as UTF-8 JSON with sorted keys and no whitespace. The verification script recomputes this fingerprint.

| Build | Source digest |
|---|---|
| Original 47581bf | `f16f3f567ad6ef7b34633bc14745583ddbd3b6c8b14977f3f79f8b9c4bea2b1f` |
| Intermediate candidate | `530a04d84ef050f93f5dd64bceceefc5e1888373d83c4a8976d5412d13bccaf4` |
| Release f5c1fe1 | `1194663e75feb07556c202a234f9c490c3d09a0043e2a5301980238bcfbcbb7a` |

## Release 0.1.1 regression

`dev-final.json` and `holdout-final.json` test release `f5c1fe15aa2597e7c6831133c6c4e12883d8f419`. Both use the original frozen scorer. Each of the release’s 11 recorded source hashes matched the Git revision. Its policy and engine changed from the intermediate candidate. All 310 recorded control values and outcomes agreed with that candidate.

| Previously seen split | Strict form passes | Correct core facts | Required subset | Protected intact | Essays intact | Applicant email | Protected email | Undo | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 26/26 | 90/90 | 78/78 | 50/50 | 4/4 | 12/12 | 12/12 | 2/2 | 1469 | 2646 |
| Formerly reserved | 30/30 | 96/96 | 84/84 | 66/66 | 4/4 | 16/16 | 18/18 | 2/2 | 1184.5 | 2242 |

These 56 controlled regression passes include the two corrected employer-location cases. There were zero execution failures, zero continue or submission attempts and zero unexpected page requests. A fresh independent challenge is needed to estimate performance on new forms.
