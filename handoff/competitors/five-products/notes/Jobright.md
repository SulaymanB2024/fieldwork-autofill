# Jobright Autofill · 1.29.1

**Most useful lesson**  
Treat an answer as a proposal for a particular version of a particular form. Jobright checks whether the form changed while answers were in flight, whether a control kept its selection, and in some flows whether the page reported that a save succeeded. Each check has a different scope. Four adapters illustrate the distinctions.

## Control flow

| Stage | Owner in the bundle | Observed behavior |
|---|---|---|
| Start | Content loader and helper | Load the helper with retry and check its bootstrap export. Route through the target detector and a constructor table containing 79 keys, including separate Greenhouse and custom Greenhouse paths. This counts keys, including variants and special flows. It gives no measured coverage rate. [J01] [J02] [J03] |
| Select rules | Base filler and site rule resolver | Open a site session inside cancellation handling. An off switch can stop filling. A compatible remote rule set can overlay built-in selector tables, patterns, mappings, types and parameters. An unsupported minimum extension version falls back to built-ins. [J04] [J05] |
| Prepare | Base filler, overridable per site | Initialize, extract rules, register required fields, request answers, handle résumé, write regular fields, process history, look for conditional questions, run site-specific steps, fill cover letters, finalize. Empty forms can take an upload-only branch. [J06] |
| Request | Content helper and background worker | Serialize field descriptors, send the question set and site context, and consume either streamed or conventional answers. [J07] [J08] [J09] [J10] |
| Apply and check | Shared operation handlers plus adapters | Associate answers by label. Apply widget-specific operations. Depending on the adapter, revisit dependencies, retry, verify or downgrade progress. [J11] [J14] [J17] [J19] [J23] [J25] |

The base method is a reference sequence. Workday, Greenhouse, HiringThing and Ashby implement their own orchestration. The concrete checks below should only be attributed to the paths that contain them.

## Where the answer comes from

**Browser to service.** The serializer omits DOM handles and internal bookkeeping, formats labels, identifies numeric inputs and drops the options array for searchable controls. It sends an elements array, site source and applicable job, résumé or tailored résumé identifiers. The wrapper adds URL and optional context. The conventional background path filters options before an HTTP POST. Configuration can select streaming. The stream error handler explicitly falls back on HTTP 404 and 405. Other errors follow separate handling. A stream does not guarantee immediate writes for every field. [J07] [J08] [J09] [J10]

**Service to control.** The shared value lookup tries an exact label key first. Otherwise, it normalizes Unicode, punctuation, whitespace and case, then also compares a separate sequence of meaningful symbols, including plus, hash, percent and several currency signs. This prevents the normalized fallback from equating “C++” with “C” in that lookup. Multiple matches raise an ambiguity error. Empty answers and invalid array entries have explicit rejection branches. This logic binds returned data to a local field. It does not reveal how the service chose the answer. [J11]

**Design implication.** Keep the original label, normalized lookup key, unit or symbol signature and stable field identity separately. Two employers in a history section can both have a “City” field. A label alone cannot safely address both. The service internals, active rule overrides and actual stream availability are unknown from the client package.

## Four worked traces

### 1 · Workday changes the form after a country selection

1. Request initial answers. When country has yet to be filled and a candidate is available, run the country operation in the queue. [J19]
2. On success, extract the rules again. Compare the serialized ordered list of label, type and options before and after. Refresh required-field tracking. A changed, nonempty list triggers another answer request. [J19]
3. Individual controls have site-specific interpretation. For dates, Workday's extraction checks the `data-automation-id` markers for the month, day and year controls. It distinguishes a full date from month/year or year-only input before trying other hints. [J18]
4. For searchable lists, the matcher excludes placeholder rows, tries normalized equality and repeated-label matches, then eligible token and substring matches. Strict mode limits expansion, particularly for short keys. If fuzzy matching is enabled and reached, minimum similarity is 0.7 in strict mode or 0.5 otherwise. Similarity is one minus Levenshtein distance divided by the longer string length. A tie for highest qualifying score yields no fuzzy winner. The matcher also supports first-option fallback in non-strict mode, but the observed Workday search caller disables it. [J20] [J21]

**Tradeoff.** One change in the order of otherwise identical fields can trigger another request. A change to required status alone is absent from this comparison. Test both before adopting a similar invalidation policy. The tie guard only applies to the fuzzy stage. Earlier first-match branches require their own ambiguity tests.

### 2 · HiringThing reveals a referral follow-up

The shared conditional-question path is opt-in. HiringThing turns it on and allows up to three rounds. It inherits a 300 ms initial delay, specifies 300 ms of quiet and caps each settling wait at two seconds. The observer watches document mutations. Question keys combine normalized label, field type and the first available marker from input or label, preferring `data-test-id`, then name, ID and `aria-labelledby`. A round combines previously unseen rules and controls that became ready late. Pending controls can keep the loop alive. New eligible questions can be sent as a smaller follow-up set. [J12] [J13] [J14]

For a guarded referral detail, the adapter captures the source container and checks whether the question is still current or has closed. A trusted input or change event can invalidate the pending operation. Before writing, the guard rechecks ownership, label, initial value and option identity. HiringThing restricts this guarded path to eligible text fields. The shared guard also supports native selects for other adapters and requires an exact option match and unique value there. After a write, this path waits 150 ms and checks whether the control held its value. Readback distinguishes closed, missing, preserved and filled. [J15] [J16] [J17]

**Design implication.** If a person edits the referral answer during a network wait, discard the late operation. Record a preserved answer separately from an automated completion. Include a test where the site replaces a select with visually identical options in different DOM nodes.

### 3 · Greenhouse displays a location but loses its selection

Greenhouse begins education resolution ahead of regular-field filling, then handles history and runs validation before finalizing. A retained location requires the previous root, matching displayed text and matching native option ID. Validation considers empty or mismatched fields with attempted candidates for retry. [J22] [J23]

**Design implication.** A text readback can miss loss of the underlying selection. Verify both the human-readable value and the widget's committed identity. Re-resolve an input after the site replaces its container.

### 4 · Ashby reconciles a save with visible controls

In the inspected path, the Ashby adapter fills regular questions, country, education and files through distinct stages. An active save session can request verification before final DOM reconciliation. The reconciler groups tracked controls by normalized label, checks each group, and can revoke a previous filled status when a check fails. Some checks establish presence, such as nonempty text, without comparing the value with the applicant's intended answer. [J24] [J25]

**Design implication.** Track presence, correctness and persistence separately. Test duplicate labels and a delayed reset after an optimistic save. A check that can revoke progress is valuable even when the application exposes no durable save receipt.

## What to reuse in an independent design

| Priority | Decision | Acceptance condition |
|---|---|---|
| First | Attach each proposed answer to a form revision and a field instance | A delayed response cannot overwrite a manual edit, a replaced widget or a closed follow-up. |
| First | Track the reason for each status change | A preserved answer never counts as an automatic fill. A vanished selection can downgrade an earlier success. |
| Next | Re-extract only dependent sections after a controlling answer | Changing country discovers new address requirements without asking again about unchanged education. |
| Next | Separate versioned site rules from widget operations | An incompatible rules version falls back predictably, with the active version recorded in a diagnostic trace. |
| Later | Overlap independent lookups with safe local work | Delayed results attach only to the correct history row and form revision. |

These are design recommendations. No live applications were submitted, no extension code was executed and no service responses were observed. This analysis cannot establish completion rate, latency, actual deployment of configurable features, or the provider and quality of any model used behind the service.
