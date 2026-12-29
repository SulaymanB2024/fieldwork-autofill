# When a saved answer earns back the work

## Observed inputs

The [eight-application study](../bench/habits/README.md) used two recurring URL questions and the installed 0.3.0 panel offline. Teaching cost six extra actions across the first two applications. It broke even at application four. Across eight applications it needed 29 browser inputs versus 43 for a student with links ready to paste. Both paths finished 38 of 38 required fields. The learning path took two more clicks overall. No participant time was measured. All openings were under one site and path with deliberately high overlap.

## Historical exposure to repetition

The [earlier coverage audit](../bench/coverage/README.md) has one application at each of 127 employers. We cannot infer same-employer return rates from it. We normalized case, whitespace, Unicode and required stars. For a question to count as recurring, distinct employers had to ask it.

| Control set | Total | Also at one other employer | Also at two others | Also at two others of the same control type |
| --- | ---: | ---: | ---: | ---: |
| Supported required | 697 | 615 | 599 | 582 |
| Supported including optional | 1,011 | 907 | 889 | 868 |
| Required review | 546 | 48 | 29 | 25 |
| Review, writing and remaining documents | 605 | 51 | 32 | 28 |

Of the 29 recurring required review controls, 17 covered work authorization, four sponsorship, and eight discovery source. The student's answer can depend on this specific job, employer or jurisdiction. In a uniform sample of 20 employers without replacement, the expected number of third or later appearances of *any* matching required review prompt is 0.965. The calculation sums the expected excess over two distinct encounters for each caption under a hypergeometric draw. It assumes perfect memory and no expiry. It estimates exposures, with no credit for student savings.

## How the approaches compare

- Leaving each employer out, we gave exact wording retrieval all available profile mappings from all other employers. Requiring two supporting employers with unanimous votes still yielded a phone-country mix-up and four unsupported mappings, including reference contacts. Adding control type retained all five failures.
- A label-and-type replay of the 0.3.1 rules found the expected profile key for 608 of 623 supported prompts with a key in the synthetic profile. Across 1,011 known and 605 residual controls, zero made it through the optional model's feature checks. Page context, existing values and live options were unavailable. These are diagnostic routing counts. They cannot measure fills, live model use or time.
- For the 16 previously tagged simple source and start-date prompts, guarded nearest neighbors and a fixed rule each retrieved 14 at the 0.57 similarity setting. At 0.4 the guarded model retrieved all 16, while dropping the gate produced 12 additional unsupported proposals. These thresholds were explored retrospectively. The gate count measures coverage of known labels.
- In the separate authored exercise the current weighted model suggested 44 correct keys on 72 positives after three teaching sessions. Requiring two independent scopes per candidate and preferring a unanimous subject when available yielded 56. A static dictionary also got 56, but suggested ten incorrect keys when the synthetic user consistently reversed website and portfolio preferences. The combined variant proposed no incorrect keys there. All variants saw the same restricted grammar. The combined variant is experimental and has no permission to write fields. This study uses a different rule stack from the original intelligence experiment.

## Next experiment

The 127 historical forms contain 64 required school, degree or major selectors across 30 employers. Eleven were observed blank and three unobserved. Repeated exposure alone cannot tell us whether a choice will be ambiguous.

First compare exact menu matching with a single confirmation using full visible option text. Then test whether adding a student-approved alias improves the same interface. Keep campus, program and record identity distinct. Invalidate evidence on corrections, profile changes, deletion or undo. Measure successful settled selections, errors, time spent teaching, later confirmations and the net time across all scheduled forms. Never infer eligibility from a recurring label.

## Reproduction

Run `python -B bench/recurrence/replay.py --verify` with Python and Node.js. It runs five offline exercises against the archived modules and historical evidence. The results include the complete threshold sweep, contradictory votes, unsupported controls and source digests. The study does not read the current 573-form trial outcomes.
