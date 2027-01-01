# Simplify 3.1.20 · product measurement

The packaged client defines three distinct outcomes for a form. A progress indicator describes how much work the extension has processed. A field snapshot describes whether a value changed. A submission record describes what the tracker recorded. None establishes how many applications reached an employer. The evidence below comes from static code. No analytics data or observed rates were available.



Fill diagnostics use an analytics helper. The background analytics path has a gate and can enrich extended events with extension and configuration versions, browser and locale. Delivery, retention and the ability to join records across streams remain unknown. [S56] [S57]

## What a fill event counts

- **One event need not mean one completed form.** The client emits `fill` on a status transition to filled, paused or error. A pause followed by a resumed fill can therefore produce several segments. The event includes ATS, status, résumé selection context, elapsed time, manual waits, hidden time, timing breakdown and tracked questions. [S58]
- **Time has several meanings.** For nonzero elapsed time, `engineMs = max(0, elapsed − manual − hidden + overlap)`. Manual and hidden time are nonnegative and overlap is capped by the smaller interval. This estimates elapsed time outside those waits. It can still include service and DOM latency. It does not measure CPU consumption. [S59]
- **Field counts use a selected population.** The timing summary ignores irrelevant rows and rows without status. It counts filled, skipped and errored entries, including group records where applicable. The timeout bucket also includes missing values and unconfirmed writes. Positive field durations are accumulated by kind. The five slowest paths are ranked by field duration plus dead wait, while dead wait is reported separately from the duration total. [S60]
- **Question diagnostics are a partial sample.** Up to the first 40 eligible tracked questions with labels survive. Hidden and irrelevant questions are excluded. Labels and reasons are limited to 120 characters. Unfilled questions may appear here even when absent from the timing rollup. A long form can systematically lose its final questions. [S61]

### Why the progress bar can reach 100%

The UI applies its own selection, manual, waiting and relevance conditions. An eligible row with a terminal status counts as handled, including skips and errors. In-progress percentage uses handled divided by fillable. Once all are handled, no group is awaiting confirmation and at least one row was filled, the final calculation returns 100% if there are no counted errors. With errors it uses the rounded ratio of filled to fillable, floored at 1%. [S62] [S63]

**Illustrative calculation.** Eight filled rows and two skips among ten eligible rows can display 100%. Eight fills, one skip and one error can display 80%. Both examples have eight filled rows. Neither indicates whether the answers were correct.

## Corrections and submission

The Copilot snapshot logic distinguishes a first differing readback within two seconds from a later change. An early mismatch can set a new comparison baseline. A later difference is compared with that baseline or the original fill, and a reported flag limits repeat events for the snapshot. The payload can indicate response ID, field identity, elapsed time and redaction status. Timing alone cannot identify who made a change. A quick human edit and a delayed framework reset could be classified in opposite ways. [S64] [S65]

The same `submission` event name covers two stages. The page can report `advanced` or `failed`, with attempt count, failure signature and form digest. A page advance may merely reach the next step. The background classifies a returned record ID, an analytics record with a job posting ID, or an affirmative applied flag as `submitted`. Other analytics-only records can become `analyticOnly`, with `noRecord` for the remaining case. The background also records answer counts and dropped or unmatched answers. A recent duplicate can be suppressed within 30 seconds, using keys that vary by path. Counting all events as unique applications would conflate stages and retries. [S66] [S67] [S68]

## Measurement recommendation

Define activation as a first non-tutorial fill with at least one value verified after rerender. Keep separate identifiers for applicant-approved application, fill attempt, segment and field revision. Report coverage against every eligible field discovered, show skipped and unresolved counts, and measure verified persistence after a page transition. Treat applicant-confirmed corrections separately from unattributed changes. Count employer receipt only with independent confirmation. Store categorical reasons and aggregate durations wherever possible, avoiding raw answers and question text.
