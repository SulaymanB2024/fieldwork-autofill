# Fieldwork · real forms, disconnected writes

Three public application systems exposed 21 signed-out forms. Eight additional Workday checks in three companies stopped at account creation or sign-in. Every fill used a fresh browser profile and disconnected before any synthetic applicant data entered the browser. No job application was submitted. The safe test cannot verify remote search services, server persistence, uploads or complete application readiness.

## Version 0.1.1 on the same forms

The second pass retained 118/134 known facts (88.1%) and 79/92 mandatory known facts. It reached 6/21 clean forms on all known facts and 9/21 clean forms on the mandatory subset. Six existing edits and 16 writing prompts remained untouched. There were zero wrong or unstable known values and no unexpected changes at the sampled readbacks. The two preferred-name mistakes on Zoox were corrected. Three formerly empty Notion LinkedIn fields were now correct. No other keyed outcomes changed. The remaining 16 blanks were the 15 location questions and one specialized experience question. All remain in the denominator.

| Group | Correct | Median call |
|---|---:|---:|
| Ashby | 34/37 | 2.522 s |
| Greenhouse | 38/44 | 6.438 s |
| Lever | 46/53 | 3.151 s |
| All 21 forms | 118/134 | 4.617 s |

The median call took longer on the second run. The 95th percentile was 8.043 seconds. Median time including independent verification was 6.902 seconds. This is a single repeat under variable load. The second pass blocked 62 route requests with zero post-isolation web responses and zero post-isolation submission attempts. The original 9 employer-holdout pages scored 52/61 on this rerun. Their failures informed the fixes. This result is a regression check, and 47/61 from the first pass remains the independent estimate on those employers.

## Version 0.1.0 on the original panel

| Panel | Known correct | Required known correct | All known correct with safeguards | Median extension time |
|---|---:|---:|---:|---:|
| Development | 66/73 | 46/53 | 6/12 | 3.527 s |
| Employer holdout | 47/61 | 30/39 | 0/9 | 2.916 s |
| All tested forms | 113/134 | 76/92 | 6/21 | 3.114 s |
| Ashby | 31/37 | 31/37 | 6/9 | 2.412 s |
| Greenhouse | 38/44 | 28/34 | 0/6 | 4.423 s |
| Lever | 44/53 | 17/21 | 0/6 | 3.428 s |

The 95th percentile extension call took 7.612 seconds. The median including the post-return blur and independent readback period was 5.345 seconds. Page load is separate. All 21 calls returned. Six of six seeded applicant edits survived. Sixteen writing questions, 24 file prompts and 164 additional questions were tracked outside the known-profile denominator. None of those controls showed an unexpected change in the sampled states.

## Failures retained in the scores

| Cases | Failure | Observations |
|---|---|---:|
| G01–06, L01–06, A07–09 | Location remained empty after a disconnected fill. Online lookup behavior is unknown. | 15 |
| A07–09 | Notion's LinkedIn input remained empty. It was absent from the extension's final list despite remaining observable to the external evaluator. | 3 |
| L02 | Palantir's relevant post-college experience question was left to review. The test profile assumed relevant experience matched overall experience. Leaving it blank can be prudent in production. | 1 |
| L05, L06 | Zoox requested preferred first and last names. The extension wrote only the preferred first name. Its self-check incorrectly counted both as successful. | 2 |

The two Zoox errors are an example of why a persisted value is insufficient for credit. The independent oracle penalizes both. All six complete known-answer forms came from one template family at Ramp. The fixed panel cannot establish a market-wide completion rate. Workday contributes eight unmeasured live forms. The original cohort had six NVIDIA listings, and two added attempts at Salesforce and Target reached the same account boundary.

## Evidence

- `preflight.json` records all 29 URLs, with one additional W05 observation after an initial accessibility timeout.
- `release.json` records each isolated trial including its independent before and after inventories and extension diagnostics.
- `release-scores.json` contains per-question outcomes, timings and group summaries.
- `regression.json` and `regression-scores.json` preserve 0.1.1 on the exact same panel. `comparison.json` identifies all five changes.
- `pilots/` contains pre-release development passes, including an incomplete engine trial. These are excluded from release scoring.

In the original pass, network protection blocked 78 route requests. No web responses arrived during the measurement window. The early page blocker prevented a generic submit event on each of G01, G02 and G03 during loading, before synthetic data or the extension ran. There were zero post-isolation submission attempts. The test verified engine and protocol hashes and recomputed outcomes from raw DOM observations. See `bench/live/README.md` for the frozen procedure and limitations.

From the project root run `sh bench/live/verify-versions.sh` to check both sets of raw outcomes against the frozen protocol, source hashes and scored results.
