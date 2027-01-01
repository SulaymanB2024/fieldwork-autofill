# Jobright · What the measurements count

**Key finding.** The same fill can yield different percentages in the progress UI, status report and rating prompt. Each path answers a different question. This is a static trace of client version 1.29.1. Event volumes, collection success, conversion rates and actual user satisfaction are unavailable.

## From fill to result

| Signal | Observed trigger | Interpretation limit |
|---|---|---|
| `autofill_cancel_click` | Records a current field and a rounded completion percentage before requesting cancellation. [J58] [J59] | The click alone does not identify the cause or establish that the operation stopped. |
| `autofill_stuck_after_30s` | A timer spans an active filling state. When a fill state longer than 30 seconds ends, `autofill_long_duration_completed` can record elapsed seconds. [J60] | A slow run can generate both signals. The latter hook measures the end of that state regardless of result. |
| Request error | A client timeout has a dedicated event. The handler also branches on missing form elements, credit limits, extension updates, server errors and a site switch. [J61] | Some branches update the UI only in this handler. A branch count cannot be inferred from the event list. |
| Successful completion predicate | Accepts a result object containing three arrays for registered, filled and missing fields. [J62] | Three empty arrays pass. A returned progress object can still describe an incomplete fill. |

## Three different denominators

1. **Visible progress.** Use required rows whenever any exist, otherwise all registered rows. A row counts as filled if its normalized label occurs in the set of filled labels. Cancellation rounds this ratio to a whole percent and uses zero for an empty denominator. [J58] [J59]
2. **Reported status.** A shared builder counts all retained labels and required labels separately. It uses distinct label intersections for filled counts. The reporting filter excludes recognized history section labels, skills, résumé variants and cover-letter file fields lacking a corresponding non-file label. The base finalizer also removes guarded, preserved labels from the outgoing filled list while retaining progress state for the UI. [J63] [J64] [J65]
3. **Rating eligibility.** The rating helper counts required rows with exact label membership in the filled list. When no required rows exist, it returns 100% even if optional questions remain empty. [J70]

**Worked counterexample.** Suppose the only two registered required rows are both named “City” and one filled label is “City”. If both rows reach these helpers unchanged, visible progress and the rating fill calculation count 2/2. The status builder counts one distinct intersection against two rows, or 1/2. This illustrates the formulas. It does not show that every adapter passes duplicate rows through registration.

The status builder also computes rule preparation, request and fill durations from timestamps, in seconds rounded to two decimals. Missing timestamps can produce a zero. A submit-time invocation computes the last interval through the current time, which can include manual review. Do not pool these durations with automatic write time. [J63]

## Corrections, submission and feedback

**Edits.** The base submit listener pairs an autofill snapshot with the submit snapshot, then advances the baseline to that submission snapshot. A failed read can substitute the earlier snapshot with a fallback marker. A second click can therefore measure changes since the first click, while a fallback can make the snapshots appear identical. Exclude fallbacks when estimating edits. [J66]

**Application outcome.** One click handler sends submit status if it finds neither of two local error classes. A separate ATS flow creates a pending attempt and sends a confirmation request referencing its attempt ID and rule evidence. Count clicks, validation outcomes, evidence-backed confirmations and accepted records separately. The code does not establish how many confirmations became applied jobs. [J67] [J68] [J69]

**Feedback selection.** For Greenhouse, Lever and Ashby, the observed star prompt path requires at least 90% required fill and at most 10% modification. It compares stringified values over baseline keys only, treating nullish values as empty and returning zero modification for an empty baseline. Newly added keys are invisible to this ratio. Changes may come from the page itself. The path also requires configured success selectors and waits up to 30 seconds for observed success. A prior rating click, three unclicked exposures or an exposure within 48 hours can suppress the prompt. Exposure and score-click events exist, with distinct branches for five stars and lower positive scores. [J70] [J71]

**Independent measurement recommendation.** Keep immutable run and attempt IDs, per-instance field IDs, original and final status, edit origin, missing-read flags and confirmation evidence types. Count correct retained answers separately from pre-existing values. Sample feedback across failed, cancelled and successful runs, and publish the invitation and response denominators. These measures distinguish progress, correctness and sentiment without collecting raw applicant answers.
