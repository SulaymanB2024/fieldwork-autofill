# Jobright · Repeated sections, scheduling and recovery

**Scope**  
Static traces through Jobright 1.29.1’s helper bundle. The observations below describe client decisions on specific branches. The counterexamples are proposed design tests. No live form, record, attachment or service was touched.

## Workday · A history row has three identities

One employer can appear as a profile record, a group of controls and a progress row. Jobright joins these representations in stages.

1. **Prepare.** Page readiness and profile loading run together. The prefill can set country before discovery. In the My Experience branch, two scoped routines click matching Delete buttons in the employment and education sections, spacing clicks by 300 ms. Where no row remains, the helper tries to add a first row. This is an attempted reset. The actual effect depends on the page and any confirmation UI. [J26] [J27]
2. **Expand.** After answers arrive, the two growth loops target the education and work record counts. Each checks the actual new count after an add and breaks if it did not increase. Workday then extracts both groups of controls again. Shared employment execution pairs each group with a record by position and logs and skips a group without a corresponding record. [J28] [J29] [J30]
3. **Reconcile.** The section synchronizer uses the education snapshot index when available and permits positional fallback for employment. It suppresses an absent or slash-only end-date item when “I currently work here” is selected. It preserves a skipped status and recalculates row status from child outcomes. [J36]

**Counterexample.** A user already entered a current role and corrected a title manually. The résumé lists the same employer twice, newest first, but the form sorts by start date. A count of two is compatible with both permutations. Preserve existing values, match on employer, role and dates, carry a separate record ID through every stage, and surface collisions. Never use count agreement to authorize deletion.

### Split expensive resolution from dependent writes

Workday prepares cloned education records when its API base, education groups and education answers are available. Eligible lookups include school on search or multi-select widgets, plus discipline. Jobs are grouped by record index and child label, and independent lookups run in parallel. During that interval the regular-question and employment queues can run. The scheduler joins the resolver after independent work, checks cancellation and passes either the result or its fallback to the education writer. A resolver rejection can discard the benefit of other successful lookups in this batch. [J29] [J31] [J32] [J33]

The subsequent validation retry has **different eligibility**. It targets a degree that was empty or mismatched after candidate attempts. It looks up the matching row and field, clears searchable selections when appropriate, retries with candidate context and snapshots again. Remaining unresolved checks whose field is not explicitly optional can downgrade Education to missed. School lookup and degree retry should therefore be measured separately. [J34] [J35]

**Counterexample.** Resolve two schools and reject just one lookup. Verify that the other row retains its successful decision, the failed row has a reason for review and cancellation prevents either stale response from writing to a replacement row.

### Upload and conditional questions

The Workday upload path checks for one nonempty file compatible with the input. It can click removal controls for existing uploads, waiting for prior items to disappear before dispatching the new upload. This creates a failure window if the replacement is rejected. Require explicit replacement intent and preserve the prior file when the site allows it. [J37]

A dispatched file still has to pass a separate acceptance check. Visible errors can reject it, progress indicators keep it pending, and a positive reading needs one visible item, an NFC-normalized filename match, a visible success marker and a usable removal control. Defaults include a 15-second wait budget per relevant wait, 100 ms polling and a second acceptance check after 150 ms of settling. A matching filename cannot establish file content or server persistence. [J37] [J38] [J39]

Later in the ordinary Workday run, the conditional pass snapshots the form, downgrades empty fields and extracts rules again. New eligible questions can trigger an additional request. Existing questions can reuse answers when their normalized label belongs to the prior form, appears in the missed set and has an answer other than null or an empty string. The retry path deduplicates by label and excludes the generic date rule. This scan follows the optional upload stage. It cannot establish that an upload caused any changed fields. [J40]

**Counterexample.** A parser reorders two positions, clears a phone input and reveals a sponsorship follow-up. Recheck row ownership first, use a still-valid phone answer locally and request only the new question. Report a superseded manual edit separately from a missing answer.

## Greenhouse · Consume work in completion order

Greenhouse derives eligible lookup labels from the first education group, then holds a set of promises indexed by record and label for the current fill. A failed prefetched lookup can resolve to null without invalidating the other results. Later rows with a different schema may lack a prefetched value. [J41] [J42]

The Greenhouse writer selects a shared mode that races pending transforms and processes whichever is ready. It retrieves the latest record for the original index, merges changes relative to the transform’s starting record and treats operation metadata separately. This helps preserve a school choice when a slower discipline transform returns a copy of an older record. The writer still awaits individual handlers. This is evidence of overlapping resolution, with no timing evidence for an end-to-end speedup. [J43] [J44]

**Counterexample.** Resolve a school and a degree for the same row in reverse order, then repeat with the row removed mid-flight. A merge protects unrelated record properties but cannot prove a surviving DOM row still represents the same applicant record.

## Ashby · Reuse selectively

- **Repeated questions.** Duplicate display labels can use a single answer matching the exact element index. The unindexed fallback is narrower. All matching controls must be binary Yes/No selects or checkboxes, counts must agree, indices must be absent and all values must agree. Otherwise the affected mapping is null. Reordering two same-label questions with opposite answers is a useful test of any positional index. [J45]
- **School lookups.** The prefill clears a canonical school cache. Within the run, the lookup key combines tenant and normalized school, and the stored value is a promise. Concurrent duplicates share a lookup. A shorter query is attempted only when the initial candidate list is empty and the token constraints permit it. Empty results can also represent request failure, so caching a null result can suppress a useful retry. Separate transient failure from a confirmed absence. [J45] [J46]
- **Education growth.** The adapter can wait for save idle on either side of synchronizing education rows. Its growth routine waits for the count to change and breaks on no growth. A separate bounded loop attempts to delete excess rows from the end. Restrict any cleanup to empty rows created by this run. [J45] [J47]

## Cancellation contract

The shared cancellation utility separates whole-run abort from field skip. It checks run ownership across asynchronous boundaries, can remember a skip before a field handler starts, and can interrupt a cancellable delay. These protections only cover participating operations. Test a skip during a field wait, then navigate while a second answer resolves. The first event should affect one field and the second should invalidate every outstanding write. [J48]
