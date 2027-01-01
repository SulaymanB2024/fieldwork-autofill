# Job application autofill
## Engineering blueprint and measurement plan
> Start with Simplify’s separation of known facts and custom questions. Add Jobright’s ability to revisit a changed form. Give every proposed answer a precise destination, and withdraw credit if the page loses it.

A strong extension should save the applicant work without making them check every field twice. The most important product decision is what earns a check mark. A writer returning successfully is only the first piece of evidence.

### What the user should see

| In the review panel | What it means |
|---|---|
| 8 verified by the extension | Eight values still match their intended typed answers after the page settles. |
| 1 existing answer preserved | The applicant’s entry stayed intact. The extension takes no credit for filling it. |
| 1 decision needed | The profile does not establish work authorization for this country. Review this specific question. |

This is an illustrative run. Neither vendor’s actual completion rate can be recovered from its distributed code. This document separates observed client behavior, worked counterexamples and proposed acceptance criteria.

### Reading guide

| Pages | Decision |
|---|---|
| 02–04 | Which mechanisms to reuse, where profile data comes from and what each component owns |
| 05–10 | How answers are selected, scheduled, written, checked and repaired |
| 11–15 | What the current products count and how to measure the same run fairly |
| 16–18 | How to test superiority, order engineering work and audit the evidence |

Scope begins with a profile available and an application open in Chrome. It ends at applicant review and observable submission evidence. The study covers Jobright 1.29.1 and Simplify 3.1.20. No product was built, no account connected and no application submitted.

---
# Where configuration stops
## Use rules for discovery and small site routines for behavior
> A selector can find a country field. A site routine needs to know that choosing a country can replace the state field, change its options and invalidate a proposed answer.

### What the two codebases reveal

**Jobright.** Of 79 factory entries, 74 point to classes directly extending the shared BaseFiller. All 74 declare their own rule extraction. Of those, 65 declare their own main fill method, 58 declare a résumé handler and 29 declare a combined education and employment method. A declaration can delegate. The pattern nevertheless makes a strong case for explicit extension points. [J02] [D1]

**Simplify.** Its packaged fallback has 166 configuration keys, including variants and constants. Across 2,302 top-level mapped entries, the candidate lists contain 1,392 strings and 2,304 objects. Of the objects, 554 specify actions and 131 carry an array flag. A generic reader needs a way to ask for specialized behavior. [S05] [D2]

| Simplify rule | Mapped entries | Tracked definitions | Candidates with actions |
|---|---|---|---|
| Greenhouse | 62 | 24 | 103 |
| Workday | 51 | 4 | 40 |
| Lever | 42 | 3 | 3 |
| AshbyHQ | 39 | 4 | 19 |

A mapping can contain multiple candidates, so the last column can exceed the first. Neither count measures supported fields in a real application. Only 42 names match between the registries after case folding. Seven additional analyst aliases are listed separately. Different names cannot establish a coverage gap.

### Design decision

A versioned rule describes where to look, which fact is relevant, how to interpret a choice and what confirms acceptance. A site routine may discover a step, declare dependencies or inspect a receipt. Only the shared writer may change a field. A routine cannot waive the edit check or award itself completion.

---
# From profile to proposed answer
## How the two clients turn user data into field values
### Simplify • Project known values, then handle questions

The mapped reader checks explicit values and exceptions such as an upload-ready cover letter. In the ordinary path it can choose the first usable preferred string, a preferred list or the profile property named by the rule. A stand-in value has its own currency check. A wholly nullish array becomes absent. A derived value can be withheld when the live input already contains a different string. [S69] [S70] [S71]

The scan records separate flags for required, fillable and manual. Configured aliases and dependencies help apply user-disabled categories. A tracked question may also resolve locally. One narrow binary rule asks whether the person has LinkedIn, GitHub or a portfolio. A nonempty corresponding string yields Yes. Missing data can yield No. That rule illustrates why an unanswered profile field needs its own state. [S72] [S73] [S74] [S75]

**Example.** Workday’s packaged phone-country rule prefers a phone-specific country, with the general country as a fallback. For a candidate living in London with a French mobile, preserve the French calling code. The phone number and the postal address have different owners. [S11] [S69]

### Jobright • Parse a service response back into records

A shared path sends field descriptions with site context and, where applicable, job and résumé identifiers. It strips local handles and omits options for searchable controls. The client can receive a stream or a conventional response. The server’s internal sources, prompts and ranking cannot be determined. [J07] [J08] [J09] [J10]

The response initializer merges two profile naming conventions. An overlapping camel-case object property wins. Education and employment use the first array found in ordered aliases, even an empty array. It retains raw field entries. If two entries with the same exact name disagree, the simple lookup for that name becomes null. A later lookup tries exact names before normalized names, preserves meaningful symbols and rejects ambiguity. [J72] [J73] [J74] [J75] [J11]

> Proposed rule • Keep the original fact, its source and its scope. Make a formatted display value a separate, disposable result. A missing portfolio URL means unknown. A false answer requires evidence of false.

---
# Ownership and data contracts
## One decision per field, one writer per live control
| Component | Lives in | Responsibility and boundary |
|---|---|---|
| Form reader | Permitted page frame | Find the active root, visible controls, labels, constraints and existing values. Keep DOM handles local to this document. |
| Coordinator | Extension worker | Pin a rule version, track dependencies, route requests and cancel stale work. Restore only minimal run metadata after a restart. |
| Resolver | Extension context | Read the selected profile version. Project typed facts, scoped memory and optional drafts. Return proposals only. |
| Control writer | Owning frame | Reacquire and check the live target immediately before a write. Acknowledge the attempt and independently read it back. |
| Review panel | Extension UI | Explain sources, missing decisions and lost values. Let the applicant preserve, edit, retry, undo or stop. |

### Records shared between components

**Run.** Application ID, attempt ID, selected profile and résumé revisions, site, active rules version, document and frame generations, step and cancellation state. A reload invalidates handles. Reconnect to a draft only after matching the application and re-reading the page.

**Field.** Stable semantic identity combines section, bound applicant record, role and a site marker. Its live binding adds the current document and control generation. Keep raw text, units, locale, requiredness, option identities, dependency revisions, initial typed value and edit revision locally. An ordinal can locate a candidate but cannot establish ownership.

**Proposal.** Field ID, exact revisions read, typed answer, source, applicability, reason, required approval and expiry. The approval belongs to this value and this context. It expires on a material change.

**Outcome.** Operation ID, field ID, precondition result, attempt count, readback, validation, persistence evidence and reason. Record these separately. Use a unique operation ID to recognize a repeated message after an interrupted worker.

> A restarted worker may safely rediscover a field. It may never assume a missing acknowledgment means “add the row again.”

---
# How an answer earns a write
## Resolve conflicts before touching the page
| Priority | Condition | Decision |
|---|---|---|
| 1 | Applicant changed or cleared the field, or chose to skip it | Preserve the decision. Only a new explicit request can reopen it. |
| 2 | Existing nonempty value or selected option | Leave intact. If it conflicts with the profile, show both sources for review. |
| 3 | Sensitive declaration, signature, consent or legal eligibility | Ask the applicant in the relevant context. Never infer a protected characteristic or consent. |
| 4 | Exact current profile fact or an approved, applicable correction | Use the typed fact. If the sources disagree, request a choice and preserve the original. |
| 5 | Deterministic conversion with all inputs | Format a phone number, month or unit. Refuse invented precision and unsupported conversions. |
| 6 | Ambiguous label, uncertain choice or open prose | Offer a scoped suggestion or opt-in draft for review. Leave unresolved if evidence is missing. |

### Rules for ambiguous questions

Keep original and normalized labels. Preserve negation, C++ versus C, currency, geography and period. Match a known option ID first, then one exact normalized label, then a unique approved alias. Fuzzy results are suggestions. A tied result never triggers a write. Jobright’s Workday search has tie handling in its fuzzy stage. Earlier matches still need separate ambiguity tests. [J20] [J21]

A stored answer includes the original prompt, canonical meaning, options, country, scope and date. “Do you require sponsorship?” and “Can you work without sponsorship?” differ in polarity. New wording, a changed jurisdiction or an ambiguous inversion requires review. Simplify has conflict checks for proposed profile corrections. Its packaged correction prompt is disabled. [S44] [S45] [S46] [S47]

### Remote boundary

For an allowed classification request send only the question, relevant section, locale and choices. For a draft, let the applicant select supporting résumé facts. Require a field ID and supporting fact references on return. Reject unsupported claims, stale context and unrecognized choices. Never send the entire form by default. The system must still fill local facts when offline.

---
# Scheduling and cancellation
## Parallelize reading and resolution. Serialize conflicting writes.
### Evidence behind the design

Jobright’s base incremental path checks whether the ordinary writer and upload method are unchanged and whether a custom formatter is absent. Some results are deferred. Duplicated display names can be separated by element index. Immediate rules are marked before queuing and filtered out of the ordinary pass. A task chain treats cancellation separately from a field failure. A drained stream may still be partial. Its tracking accumulator checks an epoch, which establishes freshness for tracking only. [J49] [J50] [J51] [J52] [J53] [J54] [J55] [J56]

Simplify’s unified path can group 20 questions per request and isolate some failed slots. One optional re-query path keys on label, section and context. It can ask again after choices arrive, with edit protection. The packaged realtime and options-prefetch switches are off. This is conditional behavior. [S23] [S48] [S49] [S50] [S51] [S52] [S53]

### Proposed scheduling contract

| Trigger | Independent work | Block or discard |
|---|---|---|
| Run starts | Read the page and resolve local facts. Start approved school lookups. | Hold address children until country settles. Hold fields affected by résumé parsing. |
| Answers arrive out of order | Apply only the property resolved for the bound record. Merge against the latest record. | Reject old revisions, duplicated operation IDs and sibling changes from stale copies. |
| A controlling field changes | Rescan the affected section. Reuse unchanged proposals after rebinding. | Invalidate descendants even if labels stay the same. Recheck requiredness and choice identities. |
| Skip, stop or navigation | A field skip cancels its subtree. Stop cancels the whole attempt. | No queued write after cancellation. Reconcile any write already sent. |

**Initial budgets to test.** Two parallel remote requests per application. One mutation at a time per dependent group or shared popup. Three conditional rediscovery rounds, 300 ms quiet and a two-second settling limit per round. On expiry expose review rather than looping. These are proposed starting settings, inspired by one HiringThing path. [J13] [J14] [J48]

---
# Workday • Repeated records
## Match existing rows before adding anything
**Observed tradeoff.** Jobright has a preparation path that targets section Delete controls before rebuilding work and education rows. It checks row growth and re-extracts the groups. A specific Simplify layout binds initial positions and permits one pending append. A valid append keeps the prior ID sequence intact and adds exactly one. Neither a matching count nor ordered IDs prove that the intended employer occupies that row. [J26] [J27] [J28] [J29] [J30] [S26] [S27] [S28] [S29]

### Proposed reconciliation procedure

1. Read all existing rows without modifying them. Normalize employer, role and available start and end dates. Keep original strings. For education use school, qualification and dates. Never collapse two roles at one employer.
2. Prefer a previously confirmed record binding when its live values still agree. Otherwise require one mutually unique match on employer, role and start month with no contradictory known values. Ask when dates lack precision, records conflict or multiple matches remain.
3. Reserve unmatched nonempty rows for the user. Reuse a confirmed blank row before adding. If an unmatched row might represent the intended record, ask before creating a duplicate. Never trim an extra record automatically.
4. Before one addition capture collection identity, ordered row IDs, current user-edit revision and pending operation. Accept only one attributable new blank row with the old prefix intact. On a timeout, thrown action, concurrent edit or reorder, rescan without clicking again. [S30] [S31] [S32] [S33]
5. Rebind every child after remount. When “current role” hides an end date, remove that field from the active denominator and log the reason. Check saved children again before closing the group. [J36] [S20]

> Worked case • Two roles share an employer. One has a corrected title and the other is blank. Keep the correction. Ask which record the changed row represents before assigning the blank row. An extra click is cheaper than a silently swapped employment history.

---
# Greenhouse and Ashby • Late results
## Preserve independent work when one lookup fails
### A school and a discipline resolve in reverse order

Jobright’s Greenhouse path can prefetch lookups using the first education group as a template. Each failed lookup can resolve independently. A transform that finishes later merges its changes relative to the original record. In the observed Ashby path, the school cache pairs tenant and normalized school and can reuse an in-flight promise. A null result may conflate absence with a failed request. [J41] [J42] [J43] [J44] [J46]

| Sequence | Proposed response | Why |
|---|---|---|
| A | Discover each row’s actual controls before issuing requests. | A second school may have a different degree form. |
| B | Share a read-only lookup within one run for the same tenant, normalized query, locale and option source. | Share results, never the destination or write permission. |
| C | Discipline returns first. Commit its value only if row identity and dependencies still hold. | Preserve the pending school operation. |
| D | The user edits the school or deletes the row. | Cancel the school write. Re-evaluate discipline if its options depend on that school. |
| E | A lookup times out. | Retry a transient read once. Cache confirmed absence separately. Keep other successful rows. |

### Two separate kinds of retry

On Workday, school and discipline resolution can overlap independent work. A later runtime repair is narrower and targets degree validation. Treating both as a generic “education failed” would hide the difference. Measure search failures, rejected options and lost selections separately. [J31] [J32] [J33] [J34] [J35]

### Duplicate labels

Ashby has a narrow fallback for unanimous unindexed binary answers. For a new product, a common category can be shared but each target must retain its own answer. When rows both say “City”, bind Boston and London by record ID. If responses contain only the label and no usable identity, reject both assignments. [J45] [J47] [S10]

---
# Files • Acceptance and replacement
## Treat the attachment as a separate outcome
**Jobright on Workday** checks file compatibility and can clear an existing upload. It looks for progress to stop, no visible rejection, one expected filename, a success marker and a usable removal control. It checks again after a settling period. [J37] [J38] [J39]

**Simplify** tracks a file and its receiving input. After a remount it can reject competing candidates, reacquire the same file or look for a new receipt. A later attempt can inspect a cached receipt against live evidence and invalid state. A connected control and a displayed filename are different grades of evidence. [S36] [S37] [S38] [S39]

| Stage | Required evidence | On failure |
|---|---|---|
| Select | Applicant’s chosen document revision, compatible size and type, unique target | Keep the original attachment and show the constraint. |
| Replace | Explicit approval if anything exists. Warn when the site requires deletion first. | Leave deletion to the applicant where replacement cannot be recovered. |
| Dispatch | One operation associated with one input and one document revision | Acknowledge locally. Do not count it as accepted. |
| Observe | New scoped receipt, compatible name, no progress or rejection, stable after rerender | Wait up to 20 seconds as a starting budget. On timeout report uncertainty and offer a recheck. |
| Reconcile | Confirm the receipt after a step change when possible. Inspect any fields rewritten by the parser. | Revoke lost credit. Never blindly repeat an upload. |

**Greenhouse edge case.** A specific Simplify fallback watches for a particular error for two seconds. It can try résumé text of at least 120 characters. If a different nonempty textarea is already present, its helper preserves the text and returns success. A new design should label this “existing text preserved”. Offer the text alternative for review, with formatting loss explained. [S40] [S41] [S42] [S43]

> A visible receipt establishes browser evidence. It cannot guarantee which document an employer stored. Record that distinction even when the UI looks complete.

---
# Verification after a write
## A field can lose its check mark
**Proposed lifecycle.** Discover the instance, bind its owner, propose a value, check revisions, attempt a write and read back the result. Mark it verified locally only after the expected typed value survives a stable render with no blocking validation. Later evidence can revoke that status.

| Control | Required readback | Reject or escalate |
|---|---|---|
| Text or textarea | Current live value after framework processing. Normalize only approved display differences. | The element remounted, value reverted or a new user edit intervened. [S15] [S16] [S17] |
| Date or number | Calendar components at the requested precision, or a numeric value with its currency and period | Month-only data supplied to a required full date. An annual amount presented as hourly. [J18] |
| Entity or listbox | Selected identity plus matching display and context, where identities are exposed | A typed city without an entity, a tied skill or a stale option ID. Bound scrolling by progress and deadline. [J23] [S18] |
| Checkbox group | Set equality, including deselection and mutually exclusive options | One matching item in a larger incorrect set. |
| Saved section | All applicable children pass and the required group acknowledgment appears | Save stalls or the reopened row differs. Withdraw prior group credit. [J24] [J25] [S20] |

### Retry rules

Check after the next stable render, then again at section exit. When the site remounts a control, rebind to one equivalent, unedited target. Allow one retry for a reversible rejected write. Skip retries for ambiguity, permission loss, uploads or row creation. Use targeted rechecks for stale validation flags instead of globally ignoring errors. [S13] [S14] [S34] [S35]

### Applicant control

Offer “keep mine”, “use profile” and “review later” at the field. Undo only when the live value still equals the extension’s most recent write and the previous value is known. Never undo a subsequent manual edit. A required decision stays visible. Final submission remains manual.

---
# What Jobright measures
## One application can produce several different percentages
| Signal | Client logic | Interpretation |
|---|---|---|
| Visible progress | Prefer required rows when present. Count rows with a normalized label in the filled set. Cancellation records a rounded percentage. [J58] [J59] | Optional questions can disappear from the denominator. Labels may repeat. |
| Returned result | A completion predicate checks that three arrays exist. Empty arrays can pass. [J62] | A valid result object does not imply a completed form. |
| Status report | Count distinct intersections against label-array lengths. A filter can remove history, skills and certain file entries. The base finalizer can remove preserved labels. [J63] [J64] [J65] | Reported coverage can differ from visible progress. |
| Timing | Separate rule preparation, request and fill timestamps. Missing values can yield zero. A fill exceeding 30 seconds can trigger a warning and a later end event. [J60] [J61] [J63] | An ending event can follow failure. A submit-time interval may include review. |
| Correction | Compare two snapshots, then move the baseline forward. A failed read can reuse the prior snapshot with a marker. [J66] | Without the marker, missing evidence can look like no change. |

### Worked example • Same label, different destination

Two required rows ask for “City”. One should contain London and the other Toronto. If both rows reach the relevant helpers and only one filled label is recorded, membership can count two out of two. A distinct intersection can count one out of two. Neither calculation checks which city was correct. A per-instance audit credits at most one retained answer in this example.

### Submission and selected feedback

One click path tests for two local error classes. Another records a pending attempt and looks for site-specific confirmation evidence. These are different stages. [J67] [J68] [J69]

A star prompt path on Greenhouse, Lever and Ashby screens for at least 90% required fill and at most 10% modification, plus other conditions. Its high-performing subset cannot estimate overall fill quality. The figures are selection thresholds, never achieved rates. [J70] [J71]

---
# What Simplify measures
## Finishing a pass and completing an application are separate
### Progress arithmetic

For the inspected progress path, eligible rows with terminal statuses count as handled. Skips and errors can contribute to progress. When all are handled, no group is awaiting confirmation, at least one row is filled and there are no counted errors, the final display can be 100%. With counted errors, the branch uses rounded filled divided by fillable with a 1% floor. [S62] [S63]

| Illustrative input | Display under these conditions | Filled share |
|---|---|---|
| 8 filled, 2 skipped | 100% | 8 / 10 = 80% |
| 8 filled, 1 skipped, 1 error | 80% | 8 / 10 = 80% |

Even the 80% figure is an attempted outcome measure. It cannot establish value correctness or a successful save. Do not multiply these examples by install counts or read them as observed rates.

### Timing and corrections

The client can emit a fill event when a segment fills, pauses or errors. A resumed run can create multiple segments. Its engine-time estimate subtracts manual and hidden waits from elapsed time, adds back bounded overlap and floors the result at zero. A 30-second run with 8 seconds manual, 6 hidden and 2 overlapping gives 18 seconds. This is elapsed engine time, which can include network waits. [S58] [S59]

The timing rollup skips some rows without a status and can include group records. A question diagnostic sample stops at 40 eligible tracked questions. The Copilot snapshot logic can treat a differing readback within two seconds as a replacement baseline. An early human edit or a late page reset can mislead a time-only rule. [S60] [S61] [S64] [S65]

### Submission

One submission event family covers page advancement or failure and background tracker outcomes. A returned record or applied flag can lead to a submitted classification. One duplicate check uses a 30-second window. An intermediate page advance, recorded application and confirmed employer receipt must stay separate. [S66] [S67] [S68]

---
# A common completion metric
## Compare both extensions against the same external answer key
> Primary outcome • What fraction of started applications reach review with every required, automatable field correct and retained, without a human repair or an unsafe write?

### Freeze the rules before evaluating a product

A start is one deliberate fill on a preselected application and profile. Group resumed attempts under one application ID. Include timeouts, unsupported layouts, no-field results and cancellations in the primary denominator. Report each separately. A supported-only breakdown is useful as a secondary view.

For each application, an independent reviewer marks the fields expected along the correct branch. Count each question occurrence once. A radio group counts once. A repeated job creates separate field instances. Exclude correct pre-existing values, irrelevant controls, intentional declines, manual-only declarations and facts absent from the profile from the automatable denominator. Report those exclusions, with required unresolved decisions still visible. A missed eligible control stays in the denominator.

| Metric | Calculation and guardrail |
|---|---|
| Correct retained coverage | Correct automatic answers surviving a stable render and the last observable checkpoint divided by all eligible blanks. Report required and optional separately. |
| Wrong-write rate | Distinct targets receiving any incorrect write divided by attempted targets. A later repair does not erase an earlier wrong write. Audit out-of-scope writes separately. |
| No-repair application rate | Starts passing the primary condition divided by all benchmark starts. Require at least one eligible required blank per test case. A missing final check fails this gate. |
| Fully reviewable rate | Starts with all required entries valid and outstanding decisions resolved divided by starts. Report applicant assistance. |
| Persistence loss | Initially verified targets that fail a later check divided by those with a later observation. Report the unobserved count separately. |
| Manual burden | Distinct applicant repairs per start and active review seconds. Do not penalize required applicant-only decisions as repairs. |

On live forms, readback can establish agreement with a proposal. Only an answer key or explicit review can establish semantic correctness. Label production readback as retained, never as independently correct.

---
# Instrumentation inside the extension
## Record decisions and outcomes without recording the answers
**Proposed telemetry.** Keep a temporary run ledger in the extension. Compute comparisons locally. If the applicant opts in, aggregate by site family, rule version, control kind and reason. Keep the applicant’s actual values, documents, full URLs, raw questions and page markup out of analytics.

| Event | Emit once per | Essential data beyond run and sequence |
|---|---|---|
| Run started | Application attempt | Trigger, site family, version, selected scope, monotonic start |
| Inventory changed | New revision | Step, count of added and removed instances, required and excluded counts, cause |
| Proposal resolved | Instance revision | Source class, accepted or withheld, reason, elapsed time, remote call count |
| Write attempted | Operation | Instance ID, control kind, guard result, try number |
| Value checked | Checkpoint | Operation ID, matched, missing, changed or invalid, receipt strength |
| Value changed | Later observed change | Applicant, page, extension or unknown origin, verification revoked, timing |
| Run paused or ended | Segment | Outcome, failure family, elapsed time, wait intervals, outstanding counts |
| Submission observed | Attempt and stage | Click, validation failure, step advance, success page or explicit receipt |

### Aggregation rules

Keep a random run identifier, a child attempt, an opaque instance identifier and a monotonic sequence. Deduplicate the event ID, reject stale revisions and update a field’s final state without deleting its first-write history. A remount changes the binding, not the applicant record. A repeat application to the same employer gets a new run.

Count a started run once even if the user resumes it twice. Union overlapping wait intervals before subtraction. Report wall time, active review time and service latency separately. Classify a change with ambiguous origin as unknown. Preserve missing observations as missing. Discard temporary identifiers and raw local comparisons after review unless the applicant explicitly saves a draft.

---
# One application, counted honestly
## Worked example with synthetic answers
A form has 12 eligible blank controls, eight required and four optional. It also contains an existing email and an applicant-only declaration. The last two are outside the 12. The extension attempts 11 values. Ten initially match their proposals, one is wrong and one optional control is missed entirely.

| Checkpoint | What happens | What the ledger records |
|---|---|---|
| First read | The wrong entry is an optional portfolio address. | 10 initial matches. One wrong write remains in the audit. |
| Stable render | A required location reverts after its option list reloads. | Revoke one match. Seven of eight required answers remain correct. |
| Before review | The other nine matches agree with the independent key. | 9 / 12 = 75% correct retained coverage. 1 / 11 = 9.1% wrong-write rate. |
| Applicant review | The person fixes the location and portfolio, leaves the optional blank and answers the declaration. | Two repairs, one explicit decision. The existing email was preserved. |
| Review closes | Required validation passes. No submission is observed. | No-repair outcome failed. Fully reviewable outcome passed. Submission unobserved. |

### What the panel should say

**Before review.** Seven of eight required profile fields verified. Choose the location again. One optional website needs correction. One declaration needs your decision.

**After review.** Required fields complete with your help. Two corrections made. One optional field remains blank. Review attachments before submitting.

### Why this is useful

A single percentage would conceal three different engineering tasks. Fix the lost entity identity in the picker. Investigate why the wrong website was proposed. Extend discovery to the missed optional field. A team can attribute each failure to a different stage without inspecting the applicant’s personal information.

---
# How to prove an advantage
## Run a paired benchmark with a fixed stopping point
**Proposed pilot.** Use four applicant tracking systems (ATSs), six controlled scenarios per system and five synthetic profiles per scenario. That yields 120 paired cases and 240 competitor runs. A later candidate would add 120 runs. The pilot checks instrumentation and identifies recurring failures. Its results alone may be too imprecise to establish a small advantage.

| Site family | Six scenario families |
|---|---|
| Workday | Country switch, reordered jobs, delayed row addition, missing end date, degree rejection, existing résumé |
| Greenhouse | Lost location ID, two layouts, delayed school, repeated labels, upload failure, new conditional question |
| Ashby | Repeated binary labels, hidden follow-up, school lookup failure, excess existing rows, lost save, late user edit |
| Lever | Straightforward contact fields, missing URL, unavailable choices, empty profile array, file remount, manual-only answer |

Use authorized test tenants or employer-provided test applications that exercise real extension routing. If a fixture cannot trigger either product, mark the method invalid before the scored run. Keep genuine product non-support in the denominator. Never submit to real employers. Use matched browser builds, equivalent plan tiers, the same profile and attachment, separate clean browser profiles and randomized order. Record the extension and active settings where visible.

### Decision rule for a future candidate

Predeclare a target of at least five percentage points more no-repair completions than **each** product. Require a positive lower confidence bound for both paired differences, no increase in observed wrong-write rate and no more than 10% worse p95 review time. Any unauthorized overwrite, deletion, declaration or submission blocks release. These are proposed targets.

Give each site equal weight. Report paired wins and losses, timeouts, unsupported cases and missing checkpoints. Cluster uncertainty by template, retain paired observations and account for both comparisons. Use the pilot’s discordant pairs to size a fresh, held-out comparison. A wider interval means the outcome remains uncertain. A zero-error sample cannot establish zero risk.

---
# Engineering order and release gates
## Sequence the work around the cost of a wrong answer
| Priority | Deliverable for a future implementation | Gate before expanding |
|---|---|---|
| 1. Observe | Read-only inventory, field identities, expected answers and a local event ledger | Every fixture has an independent answer key. Unknowns and skipped fields remain visible. |
| 2. Verify | Shared text and choice controls, user ownership, readback and revocation | A reset cannot retain credit. A manual edit always wins, including when the user clears the field. |
| 3. Recover | Workday rows, country invalidation, site-specific save and upload checks | No duplicate additions after a lost acknowledgment. No existing data removed without permission. |
| 4. Accelerate | Concurrent independent lookups, per-record merges, scoped reuse and targeted retries | Reduce time to review without changing retained accuracy. Test slow and out-of-order replies. |
| 5. Assist | Opt-in drafting, explicit profile corrections and limited suggestions | Each suggestion exposes its source. Missing facts remain missing. Compare marginal benefit with the local baseline. |

### What to fix first when results are poor

**Low detection with strong correctness.** Improve labels, containers and frame ownership. Do not spend a model call on an undiscovered field.

**High initial coverage with weak persistence.** Investigate the writer, remounts and save barriers. A better prompt cannot repair a lost menu selection.

**Strong persistence with many corrections.** Inspect the resolver and scope of stored answers. Distinguish a wrong proposal from a user changing their mind.

**Fast successful forms with many abandoned starts.** Inspect the full denominator. Cap waits, keep failures visible and report time to a terminal outcome alongside successful-run latency.

> The first product milestone is a trustworthy review panel for two difficult layouts. Expand only after the team can explain every discrepancy among proposed, attempted, retained and corrected values.

---
# Evidence and limits
## How to audit a decision in this blueprint
**Evidence keys.** J identifies Jobright 1.29.1 and S identifies Simplify 3.1.20. Search the ID in evidence/locations.csv. Each record gives the original file, a unique literal, a one-based line and a zero-based UTF-8 byte range with the end excluded. The four supporting notes expand the engineering and measurement traces.

### Structural comparisons

**D1 • adapters.csv.** The review followed each factory entry in Jobright’s helper bundle to its named exported class. Acorn parsed module functions without running the client. The table records the immediate parent member and direct instance method declarations. No inherited methods are counted. A name match does not establish active coverage or frequency. [J02]

**D2 • rules.csv.** The review counted each top-level entry under Simplify’s ATS fallback. Mapped entries are outer tuples. Candidates are the strings and objects inside each tuple’s candidate list. Feature counts reflect truthy properties on those objects. Nested child mappings are not expanded. Remote configuration can differ. [S05]

### Analysis boundaries

The research combined original-source reading, direct JSON counts and focused REA 7.2.0 analyses. Four large full-file probes in the earlier study reached an alias-state limit. This follow-up analyzed 73 wrapped function or method extracts in six runs, with zero parse failures. The evidence index contains 147 verified source locations, including 50 from the original comparison. The extracts can overlap and lack original imports and outer scope. A successful parse cannot prove a live path executed. The graph coverage is unknown. Source controls and caveats take precedence over graph counts.

No vendor dashboard, private event stream, employer record or live profile was accessed. The two products expose instrumentation with different triggers and denominators. The correct vendor completion-rate entry is **unavailable** for both. The examples on pages 11, 12 and 15 illustrate arithmetic only. No measured speed or accuracy winner is claimed.

### Scope

This design covers profile use, field handling, post-fill review, corrections and application evidence. The benchmark, thresholds, event contract and proposed architecture are specifications for future work. No browser extension or tracking service was implemented.
