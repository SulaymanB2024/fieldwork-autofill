# How five job autofill extensions work

**Study Jobright first for reliability and Simplify first for coverage.** Jobright has the strongest examples I found of rechecking a changed form and withdrawing a success. Simplify has the clearest reusable separation between ordinary profile fields and employer questions. For an independent product, combine those two ideas before adding answer generation. Their value is easiest to see when a user changes country halfway through a fill. The old answer can be correct for the old form and wrong for the one now on screen. [J19] [J23] [J25] [S07] [S09] [S24]

This is a static engineering comparison of five Chrome packages. It identifies which implementation to study for each problem. **Actual speed, accuracy and the overall performance winner remain unmeasured.** An applicant tracking system (ATS) hosts or manages the application. The same ATS can serve different layouts, company-specific questions and embedded forms.

## Five paths through a form

The stages below show examples across adapters in each product. Individual routes can differ.

| Case | Locate | Resolve | Apply | Check |
|---|---|---|---|---|
| **Simplify** | Match URL and form root [S06] | Split profile and questions [S07] | Use control-specific writers [S15] | Wait for group confirmation [S20] |
| **Jobright** | Choose a site adapter [J02] | Request field answers [J08] | Refresh changed fields [J19] | Recheck and revoke progress [J25] |
| **SpeedyApply** | Match a route or selector [P01] | Match phrases and options [P09] | Use native setters [P12] | Watch for page errors [P04] |
| **Huntr** | Load a form strategy [H01] | Map and transform facts [H07] | Run typed handlers [H12] | Collect handler results [H24] |
| **Careerflow** | Match versioned rules [C01] | Try history and categories [C13] | Write resolved fields [C20] | Report run completion [C03] |

## Which product to study for each problem

| Problem | Best reference in this sample | Decision for a new design |
|---|---|---|
| Maintaining many form layouts | **Simplify** uses mapped and tracked passes over shared field state, with packaged fallback rules. [S03] [S07] [S10] | Use versioned rules for locating common fields. Keep a separate question reader for the long tail. Record which rule version made each match. |
| Protecting a user's edits | **Jobright** checks live field ownership and value on selected paths, while Simplify has a conditional late-answer guard. [J15] [J16] [J17] [S24] [S25] | Require a fresh identity and an unchanged value immediately before every write. Make that rule universal. |
| Fast, inspectable local answers | **SpeedyApply** combines profile-derived rules with a stored answer list and shows how options are matched. [P07] [P08] [P09] | Use exact facts locally. Treat phrase overlap as a suggestion. Require context and abstain on a tie. |
| Fields inside complex components | **Huntr** separates field specifications from specialized control handlers, including nested shadow roots and frame execution. [H04] [H07] [H15] [H16] | Give each control its own read, write and acceptance checks. Keep third-party document boundaries explicit. |
| Explaining the origin of an answer | **Careerflow** uses ordered history, category and selector handlers. [C13] [C14] [C15] [C16] | Expose the source and scope to the user. Resolve conflicts before inserting anything. Recheck a remembered response when its context changes. |
| Recovering after a partial failure | **Simplify** isolates some failed answers in a batch. **Jobright** can revisit a field that loses its selection. [S23] [J23] | Retain verified work. Retry only failed, still-current fields. Prevent a retry from overwriting a later user choice. |

## What the numbers actually tell us

**Two different maintenance problems.** Simplify's packaged fallback contains 166 keys under ATS. The 159 with mapped entries contain 2,302 top-level mappings across 299 distinct first-position keys. Ten keys account for 979 entries (42.5%). All ten describe contact details, name, address or résumé. At the other extreme, 173 keys appear once. A key can represent an action as well as an applicant fact. Variants and aliases are counted literally. [S05]

| Packaged signal | Count | Design implication |
|---|---:|---|
| Rules with email | 151 | Make contact-field normalization and preservation a first-class shared operation. |
| Rules with first name, last name, email **and** résumé | 95 | Test this combination early. A broken upload can invalidate an otherwise useful run. |
| Rules with both experience and education | 36 | Treat row identity and confirmed group saves as reusable capabilities. |
| Rules with both work authorization and sponsorship | 36 | Keep these facts distinct and country-specific. Require an explicit applicant decision. |
| Tracked selector definitions | 264 across 77 keys | A single selector can detect many questions. The configuration cannot predict how many answers will need assistance. |

This distribution measures one packaged configuration. It does not estimate traffic, accuracy or time saved. Jobright's 79 factory entries and SpeedyApply's 28 route entries use different units. Huntr and Careerflow obtain important definitions remotely, so a comparable site count is unknown. [J02] [P02] [H01] [C01]

## Four traces that change the design

### 1 · Country changes after an answer request

**Observed.** Jobright's Workday path extracts fields again after selecting country. It compares the ordered label, type and options, and can request fresh answers. Simplify's optional guard checks a late answer against edits and context. SpeedyApply handles multiple Workday step identifiers and uses positional indexes in a questionnaire. [J19] [S24] [S25] [P05] [P06]

**Proposed behavior.** Suppose the applicant switches from the US to Canada. Cancel pending answers for state, postal format and work eligibility. Rediscover the address section. Preserve an unchanged email. Distinguish a required-status change from an equivalent reorder of independent fields. Never reuse an authorization answer just because the visible wording stayed the same. If the form cannot be matched unambiguously, stop that section for review.

### 2 · Two jobs both ask for “Company”

**Observed.** Careerflow can collapse a cleaned key during category assignment. Simplify numbers duplicate labels and can rediscover Workday rows. Huntr fills repeated containers by position. Jobright rejects ambiguous normalized answers in one shared lookup. [C11] [S10] [S12] [H17] [J11]

**Proposed behavior.** Use a unique row identity tied to the applicant's work record. Allow the category “employer name” to be shared across rows, while preserving two answer destinations. If a new job is inserted first, discard an ordinal-only match. A row is complete only when its values survive closing and reopening the section or an equivalent save check.

### 3 · A location looks correct but the underlying option vanished

**Observed.** Huntr's SmartRecruiters autocomplete branch types into an inner input. SpeedyApply's Workday path opens a listbox and clicks an option. Jobright's Greenhouse path checks the field root, displayed value and native option ID. These controls differ, so this comparison concerns the evidence each check obtains. [H16] [P11] [J23]

**Proposed behavior.** For an entity picker, compare the selected entity ID and display value after the next stable render. An input showing “London” may still lack a chosen city, or refer to a different country. When no durable identity is exposed, show “selection needs review”. Do not silently choose the first result.

### 4 · Résumé upload stalls

**Observed.** A SpeedyApply Workday path removes previous uploads before replacement. Huntr checks a filename marker on iCIMS. Careerflow can exit its polling wait on either success or timeout. Simplify budgets extra time for designated file operations. [P16] [H14] [C19] [S19]

**Proposed behavior.** Keep the existing attachment until the applicant approves replacement. Confirm the intended filename and positive completion state. When a site requires deleting first, explain the consequence and ask before doing so. A timeout means unverified. Offer a manual path while retaining unrelated progress.

## Proposed engineering map

The following is an independent design inferred from the evidence. No extension was built. Treat each proposed answer as a change to a specific field in a specific revision of a form.

| Stage | Owns | Exit condition | On uncertainty |
|---|---|---|---|
| 1. Identify | Document, frame, ATS, step and active rules | A supported form root with evidence for the match | Offer a read-only preview. Do not guess between two roots. |
| 2. Inventory | Visible and eligible controls, raw label, section, row, constraints, choices and existing values | Each target has an unambiguous identity within the current revision | Flag duplicates or inaccessible widgets. Do not request answers for hidden controls. |
| 3. Resolve | Verified local facts, scoped history, user choices and optional remote proposals | Each proposed answer has an origin and an applicable scope | Preserve user entries. Ask about conflicting or consequential facts. |
| 4. Schedule | Dependencies, cancellation, time budget and pending operations | Prerequisites have settled and the field is still eligible | Invalidate affected descendants. Reuse independent verified results. |
| 5. Apply | A handler for each control type | The live node still belongs to the expected section, initial value and revision | Stop if the user edited it. Never overwrite a changed value to satisfy a retry. |
| 6. Check | Actual readback, validation errors and group acknowledgment | The intended typed value persists and relevant save checks pass | Revoke stale progress. Reattempt once only when safe, then ask for review. |
| 7. Review | Outstanding required questions, preserved values, draft text, attachments and sensitive decisions | Applicant can explain and approve each answer | Keep final submission under applicant control. |

### Minimum engineering records

| Record | Retain for the run | Why it matters |
|---|---|---|
| Form snapshot | Document generation, frame, form root, site and rules version, step, locale, control fingerprint | Detect a remount or the wrong form, even at the same URL. |
| Field identity | Section, applicant record ID, raw prompt, stable control marker, semantic role, units, required flag, allowed options and occurrence fallback | Separate similar questions. Preserve plus signs, currency, negation, country and time qualifiers. |
| Answer proposal | Field identity and revision, typed value, source, source date, applicable employer or jurisdiction, initial value and edit revision | Reject stale replies and explain the proposal to the applicant. An inferred fact cannot outrank a confirmed one. |
| Write outcome | Attempt ID, reason, elapsed time, expected versus observed state, validation, group status and retry allowance | Distinguish an absent element, a rejected value, a user intervention and a slow upload. |

Raw values and documents belong in protected applicant storage or in memory for the shortest practical time. Diagnostics should retain reason codes, coarse timing and rule identifiers. Exclude raw form HTML, résumés and answer text by default. Allow correction history to be inspected, scoped and deleted.

### State and recovery rules

1. A discovered field can become **preserved**, **needs review** or **ready**. Preserve a user entry even when a proposed answer has high confidence. Treat intentional declines as explicit choices.
2. A ready answer becomes **attempted** only after a fresh pre-write check. Discard late work if any controlling answer, field identity, option set or user edit changed.
3. An attempt becomes **verified locally** only after typed readback and validation. For a checkbox group compare the selected set. For dates compare components at the requested precision. For a file compare upload state. For a remote save, record **save confirmed** separately when observable.
4. A later reset can revoke verification. A missing signal becomes **unverified** when the deadline expires. A section with unresolved required fields remains open. No client signal alone proves a submitted application was accepted.

### Cost and latency decisions

- **Resolve locally first.** Name and email should not require a model call. Use a reversible formatter for dates and phone numbers. Avoid asking a model for information already available in the profile. [S08] [P08]
- **Send less context.** For ambiguous, low-consequence classification, send a minimal question and applicable option set only with permission. Deduplicate classification by meaning while preserving every destination. Draft prose separately for user review. Keep authorization, sponsorship, self-identification, consent, signatures and attestations out of automatic inference. [C11] [C12] [P21]
- **Retry narrowly.** If a 20-question request produces 18 usable answers and two transient failures, keep the 18 and re-evaluate the two against current revisions. This illustrative retry sends two slots instead of 20. The reduction in actual cost depends on request overhead and provider pricing. [S23]
- **Wait for state changes.** Use bounded observers alongside an initial check, a quiet period and an overall deadline. Cancel observers when the step changes. Run independent lookups alongside safe local work. Serialize writes inside one dependent group. [J13] [J22] [H13] [C20]
- **Make memory explicit.** Offer to remember a corrected answer with its scope. A changed page or submit click is weak evidence of correctness. Never treat it as permission to reuse that answer across employers. [P17] [C24] [C25]

## Engineering priorities

**First, prove that a fill survives.** Start with a reference set of Greenhouse-style forms covering text, menus, attachments and repeated labels. Add a Workday-style exercise with country-dependent fields and two jobs. Use synthetic data and controlled fixtures. Those two patterns exercise many of the documented tradeoffs. They are a testing choice, without a market-share claim.

**Then make it portable.** Move selectors into versioned rules, separate field readers from writers, add frame and open-shadow-root support, and confirm group saves. Use Ashby-style progress reconciliation and iCIMS-style uploads as additional cases. A new rule should come with a fixture that fails under the old rule and passes under the new one.

**Only then expand assistance.** Add correction history, scoped suggestions and opt-in prose drafting. Compare each addition against the local baseline. Keep it only if it improves verified completion without raising wrong answers, manual corrections or unexpected data transfer.

### Future acceptance tests

These are proposed tests. None was executed against a live extension.

| Test | Deliberate change | Required outcome | Evidence |
|---|---|---|---|
| T01 | Insert a third identical label before a reply returns | Only the correct stable row may receive the reply. Otherwise discard it. | [S10] [C11] |
| T02 | Change country, leaving the eligibility label unchanged | Re-evaluate jurisdiction and dependent fields. Keep unrelated answers. | [J19] [P08] |
| T03 | Manually edit an answer during a delayed response | Preserve the edit and cancel the pending write. | [S24] [J16] |
| T04 | Show two similarly named cities, then reset the option ID | Do not count the visible string as a retained choice. | [J23] |
| T05 | Put a valid selection at index zero and a longer prefix match later | Preserve the original choice. Reject ambiguous substitutions. | [C22] [H10] |
| T06 | Add and remount a second work history row | Preserve the first entry and verify each saved record once. | [S12] [H17] |
| T07 | Hide a follow-up while its answer is pending | Cancel it without recreating the control or marking it filled. | [J14] [J15] |
| T08 | Keep an old attachment and delay the new upload marker | Require replacement approval and report timeout accurately. | [P16] [C19] |
| T09 | Change C++ to C or change a salary period from year to hour | Preserve meaningful symbols and units. Request clarification. | [J11] [H09] |
| T10 | Hold a placeholder until after the normal wait | Finish with an explicit unresolved result and no infinite polling. | [P13] [H11] |
| T11 | Lose a row after an optimistic save | Withdraw its verified status and surface the affected fields. | [J25] [S20] |
| T12 | Return one failed response among otherwise valid replies | Retry only that current field and preserve verified answers. | [S23] |
| T13 | Replace an embedded form without changing its URL | Rebind to the new document and discard the old operation. | [H04] [P30] |
| T14 | Offer consent, a signature and a voluntary disclosure | Require explicit applicant choices. Keep a refusal distinct from missing data. | [P08] [C15] |

### How a future comparison should decide a winner

Use a predeclared answer key and eligible fields on identical fixtures. Count a verified correct fill only if it matches the intended typed answer after the form settles. Report correct fills divided by eligible blank fields, alongside wrong fills divided by attempted fields. Include missed controls in the first denominator. Track preserved and manual-only fields separately. Report results per ATS and give each ATS equal weight in the summary so large forms cannot dominate.

Measure the median and 95th percentile time to a reviewable form, human corrections per application, remote calls per verified field, and how often an optimistic success is revoked. Treat an overwritten user edit, unapproved attestation or unintended submission as a release blocker. These are proposed criteria, independent of the static findings.


---

# Simplify Copilot · 3.1.20

**Most useful pattern** — Split known profile data and employer questions into two passes over the same form. Keep separate records for a match, a write attempt and completion of the enclosing group. A two-job work history is an effective stress case because each employer row may create, remove or remount controls for the next one. [S07] [S09] [S12] [S20]

## Execution map

1. **Choose the rules.** The content side requests configuration from the background with a two-second race. If it receives no usable response it can try a stored value, also with a two-second race. Missing core sections lead to the packaged configuration. The large local JSON asset is essential to understanding this release. Live configuration may differ. [S03] [S04]
2. **Recognize the page.** The matcher checks excluded paths, URL patterns, optional identity requirements and, for some adapters, a rendered container. Embedded DOM patterns can provide an alternative match. The first successful branch breaks the scan. A broad rule can therefore compete with a more specific one. [S06]
3. **Discover fields.** The mapped pass combines profile data with configured paths. The tracked pass uses field, label, input and option paths. The passes share maps of fields, status and DOM ownership. Native select options can be discovered even when their path was omitted. A memo used during this scan is invalidated by a mutation observer. [S07] [S08] [S10]
4. **Start filling.** One entry point is the keyboard command. The background asks frame 0 to trigger filling. The listener checks if a fill is underway, or calls the fill function for all keys with progress enabled and the continuous-fill setting. Recognition and discovery can precede the user's command. [S01] [S02]
5. **Resolve and write.** Mapped fields can use projected profile values, transformation tables and action sequences. Tracked questions can travel through Copilot. Both paths require a still-relevant field when a result arrives. The explicit late-answer checks described below have conditional coverage. [S08] [S09] [S19] [S21] [S25]
6. **Report the result.** The writer records a status returned by the selected method or counts a successful return as filled. A falsy outcome can raise a confirmation error. Group-level completion has a separate guard. A filled indicator alone does not establish that a site accepted or persisted a value. [S19] [S20]

## What is in the configuration

The packaged `remoteConfig.json` is about 61 MiB. Its `ATS` object contains 166 keys. Counting only entries with nonempty `inputSelectors` gives 159, of which 155 also have nonempty URL lists. Across the object there are 2,302 top-level mapped selector entries, plus 264 tracked selector definitions across 77 entries. These counts exclude nested tuple expansion. The object includes variants, constants and page-specific adaptations, so the totals cannot be used as a count of tested platforms. [S05]

| Packaged rule key | Top-level mapped entries | Tracked selector definitions |
|---|---:|---:|
| Greenhouse | 62 | 24 |
| Workday | 51 | 4 |
| ICIMS | 47 | 14 |
| Lever | 42 | 3 |
| AshbyHQ | 39 | 4 |
| SmartRecruiters | 25 | 7 |
| LinkedIn | 6 | 2 |
| Indeed | 4 | 2 |

To reproduce the table, take the lengths of the two arrays `inputSelectors` and `trackedInputSelectors` for each named key under `ATS`. A single tracked selector may discover many questions. [S05]

## Two concrete traces

### Workday · repeated employment and long menus

- The packaged rule defaults to React and sets 10 ms for individual fields and 40 ms for groups. These are scheduling inputs. They do not establish actual speed. Its first-name rule looks for a text field nested under a legal first-name container identified with automation attributes. Its experience array describes add, remove-extra, confirm-added and row-container paths, with nested selectors for fields such as job title. [S11]
- The scanner recognizes a Workday-specific experience group and can switch on both extra-entry claiming and per-entry rediscovery. It builds indexed paths and includes a Workday scope and row identifier in the group hash when available. This helps distinguish rows after the UI changes. The presence of a remove path does not establish that a user’s entries will be removed. [S12]
- The packaged **manual** skill group references a paged option finder. That method lowercases and normalizes whitespace, prefers exact matches and also accepts certain allowlisted parenthetical suffixes. It checks for an already selected option. It can inspect up to 16 pages, moving by approximately 90% of the visible height and waiting for the option signature to change. An abort, a nearly exhausted deadline or lack of scroll progress can cut the search short. The method can return a skip. This is a bounded strategy for virtualized menus, with no guarantee of exhaustive coverage. [S11] [S18]

### Greenhouse · stale state and duplicate questions

- The fallback contains URL and embedded patterns, a required container and alternate first-name paths using IDs, names and control-type constraints. It flags stale invalid states. One advance check passes that flag as an instruction to disregard the invalid marker. Other checks remain, so this branch cannot tell us that advancement succeeds. [S13] [S14]
- For repeated question text, the tracked scan derives a label key and adds an occurrence suffix from the second instance onward. That separates two identically worded questions during a scan. A newly inserted question can shift those ordinals, so the number alone is a poor long-lived identifier. [S10]

## Local decisions and remote work

**Mapped fields.** A path template receives the value, candidate value mappings, nested indexes and lengths. The matcher can try fallback substitutions and check visibility when configured. It records a field key, a projected value, the frame URL, an element hash, and separate required, fillable and manual flags. This allows the UI to expose a recognized field even when there is insufficient profile data to fill it. [S08] [S09]

**Questions.** The packaged `copilotAnswerUnifiedEnabled` switch is true. Client code supports both unified and legacy requests. The unified builder distinguishes selection, open-ended and text modes. Inputs include label, required status, section, form context, job metadata and answer policy. Selection mode normally needs options, with an explicit exception for pending options. This is evidence of a remote decision boundary. It does not reveal the remote model, prompts, retrieval process or answer quality. [S05] [S21] [S22]

**Partial failures.** The unified background path splits requests into groups of 20 and launches them concurrently. A failed request can be retried once, with a bounded delay for some responses. It checks batch response length. Where some batches succeed, it can separately retry individual slots marked as internal errors in returned batches. Failed whole batches are distinguished from those individual slots. [S23]

**Late answers.** When the caller preserves user edits, an answer can be dropped if the field vanished, its edit marker changed, it already has an answer, its label, section or context changed, or its option list no longer agrees in length and order. The caller defaults this preservation flag to false on the path examined. It is unsafe to infer universal protection. [S24] [S25]

## Writing and verification

The React writer routes explicit events and file controls separately. For ordinary React controls it can ask a page-side handler to write, and correlates replies with the field key and attempt ID. The page-side select branch sets the value and runs focus, click, input, change and blur interactions. A missing React handler can lead to a DOM fallback when the only-if-empty restriction does not apply. [S15] [S16] [S17]

The main writer combines configured and action-specific timing with a 30-second minimum for designated file methods. It uses a four-second default when no other budget is specified. One native select path can wait up to 2.5 seconds for options using a mutation observer. A group expected to save but lacking confirmation can hold completion even when all fillable entries were handled. [S19] [S20]

## Design implications and verification cases

These are independent recommendations derived from the observations above.

| Design decision | Failure to test | Expected behavior |
|---|---|---|
| Version the rules and preserve the active rule identifier in each run | A fallback and a newer rule match the same page differently | Reproduce the decision from the recorded configuration version. |
| Associate field identity with section, row, question and revision | Insert another identical question while an answer is in flight | Reject a response that no longer identifies one unchanged field. |
| Verify controls after the next render and again at group save | Employer row appears filled, then disappears on save | Keep the row unresolved and preserve other completed rows. |
| Separate policy decisions from mechanical success | User declines to fill a sensitive question | Report an intentional skip without guessing or counting it as an accurate answer. |
| Cap menu traversal and validate the resulting selection | Similar skill names span multiple virtual pages | Select only an approved match and leave an ambiguous choice for review. |

No extension code was run, no backend calls were made and no live form success rate was measured in this analysis.


---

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


---

# SpeedyApply · 2.29.0

**Start with the local question matcher.** This is the clearest of the five examples of an inspectable rule for an employer question. The code exposes the order of candidate answers, thresholds, how a fixed list of options constrains a response and how the browser remembers corrections. A separate remote drafting control exists. The two paths have different costs and failure modes.

## How a run starts

The main content script asks for settings and exits if disabled. It takes the first entry whose URL pattern matches or whose selector exists. The inspected table has 28 entries, including selectors for embedded forms and two ways to recognize the Eightfold entry. That is a dispatch count. Each entry can implement multiple layouts, and an entry alone establishes no level of support. A matching child frame requests a profile through the background relay. The top frame can supply it and receive status updates. [P01] [P02] [P03] [P30]

The script uses several different waits. A CSS helper checks immediately and subscribes to subtree changes. A common XPath helper polls on animation frames until a match, with no visible deadline in that helper. A second XPath helper has a configurable time limit and retry count. A changed selector can leave a caller waiting even if another branch of the form completes. A shared deadline and cancellation on page change would bound that cost. [P13] [P14] [P31]

## Question resolution, step by step

1. **Read a form-specific record.** One Greenhouse layout extracts container text and native option text. Workday reads rich text, opens a listbox via its control relationship, excludes the placeholder and dismisses the menu. Both pass a list of questions and available options to the same decision routine. [P06] [P24]
2. **Construct candidate answers.** Profile-derived rules come first, followed by locally stored responses. Age uses a threshold of two matching terms and a comparison to 18. A US eligibility rule looks for one of several authorization phrases. A sponsorship rule requires both the sponsorship term and a need or require term. Other rules include portfolio, LinkedIn and signature prompts. [P07] [P08] [P28]
3. **Select a rule.** The matcher lowercases and trims the question, checks exclusion phrases and counts contained keyword strings against the configured threshold. It returns the first qualifying rule with a usable response. This is ordered selection, so a built-in rule can win over a later saved correction. [P09]
4. **Constrain the response.** With no options, keep the response. Otherwise try equality after case, whitespace-edge and punctuation normalization. If that fails, tokenize, discard certain short words and count shared unique terms. The largest positive overlap wins. Equal scores leave the earlier option in place. Zero overlap gives no winner. [P09] [P10]
5. **Apply by original index.** The Workday questionnaire path reconstructs an indexed field locator, tries a text-like input then a menu, and remembers indexes that returned a truthy result. A new conditional question inserted above the target can change the meaning of that index. [P06] [P11] [P12]

**Counterexample to test.** A question asking whether the applicant is authorized to work in Canada contains a phrase in the US eligibility rule. The observed rule itself does not require that the country match. The same candidate can have different eligibility in each country. Another example is “Do you require sponsorship?” versus “Can you work without sponsorship?” Word overlap does not resolve polarity. These are static risk cases. No live answers were generated.

## Two platform traces

| Stage | Workday | Greenhouse |
|---|---|---|
| Route | Waits for markers for contact, experience, primary or secondary questions, disclosures and review. Several variants share handlers. [P04] [P05] | Watches two distinct form roots. Each branch has its own basic, education, history, question and upload routines. [P22] |
| Write | Common helper sends keyboard events around a value assignment. A Workday writer additionally calls the native input or textarea setter, sends bubbling events and can blur. For a listbox, wait through an initial placeholder and try exact text before an optional substring. [P11] [P12] [P25] | One question branch tries a text field or textarea first, then a native select. It retains answered indexes. [P24] |
| Files and history | The experience step sequences employment, education, résumé, language, skills and websites. Employment checks indexed rows before adding. The file routine clicks existing delete controls before attempting replacement. Preserve existing attachments until the replacement is confirmed in a new design. [P15] [P16] [P27] | In the first layout a résumé handoff precedes history. In the second, uploading follows questions and history. Ordering varies even within the same ATS. [P22] |
| Finish | Error markers can switch status to manual completion. Optional navigation and review submission are separate settings. [P04] [P23] | One branch sets completion before its required-field error watcher reports back. Completion can therefore be optimistic. [P22] |

## Learning and drafting

**Remembered answers.** When enabled on the Workday questionnaire, a click listener gathers answers outside the set already marked as handled. It waits up to five seconds for the step to disappear before sending the results. The background discards some placeholder strings, deduplicates terms and sorts them to form an order-insensitive key. It updates or inserts the response locally. A separate eligible sync path sends new records in batches of up to 100. Navigation establishes a transition, without proving the answer was correct. Corrections to an already handled index can be excluded by this path. [P06] [P17] [P18] [P19] [P26]

**Drafts.** A control attached beside a textarea takes nearby prompt text and optional extra context. A background request can include a profile ID, job title and description, URL and response preferences. The client handles streamed updates and signals changes to the textarea. Server-side instructions, model and quality remain unknown. [P20] [P21] [P29]

## What to take forward

Reuse the separation between site readers, local facts and optional prose generation. Before considering a saved answer, require compatible country, meaning, units, effective date and option identity. Preserve negation and technical symbols. Reject ties and route authorization, sponsorship, consent and signature to applicant review. Invalidate pending writes on edits and row changes. Store a correction only when the applicant confirms its scope.


---

# Huntr · 2.0.45

**Study the field specification.** Huntr's client treats a form as instructions that a small interpreter can execute. A strategy tells it where the form lives, how a candidate value should change, which control to operate and how to repeat a section. That separation lets a maintainer change a selector without rewriting an upload handler. Whether that happens quickly in production depends on the remote definitions.

## From a job page to a fill

| Stage | Observed behavior | Engineering consequence |
|---|---|---|
| Load | The background loader requests application autofill definitions. The content script examines strategies in order, returning on a URL substring, one of several substrings, or a present CSS selector. [H01] [H02] | An early broad match can hide a more specific strategy. Log the chosen rule and competing matches. |
| Detect | Page parsing and application-field discovery run together. The UI stores both a parsed job and present application elements, and can open the autofill prompt based on field presence. [H03] | A job listing and a fillable application are separate states. A job description alone is insufficient. |
| Watch | For a configured watch target, the setup path checks every three seconds for a missing observer. The observer watches child-list and attribute mutations and coalesces callbacks with a shared flag and 600 ms timer. [H19] [H20] | Two targets changing in the same window can compete for that callback. Recheck all dirty targets together. |
| Locate | For a configured embedded application, find a child frame whose URL contains the supplied fragment, inject the dedicated bundle and ask it to parse. That bundle handles parse and fill as distinct messages. [H04] [H05] [H06] | A frame reload can invalidate discovery. Bind each run to a document generation and reacquire the frame before a write. |
| Fill and report | The UI invokes a local interpreter or sends the profile and strategy to the frame. Results become a details list with ordinary fields and nested groups. [H21] [H22] | The details UI shows what the interpreter reported. Its meaning depends on the handler. |

## The field contract

The main writer reads a semantic field type, candidate path, optional constant, input type, CSS locator, transform list and post-input delay. It searches within a supplied container for a repeated row or resolves a top-level selector. Resolution uses a truthy constant before a nested profile lookup. A literal false or zero can therefore fall through. A new implementation should distinguish missing, false, zero, and an explicit refusal to answer. [H07]

In the frame version a template can inject the running value into a string. A named map instead receives the original value. Composition order therefore matters. A Workday mapping collapses both a Bachelor of Engineering and a Bachelor of Science to the same abbreviation. An iCIMS mapping converts annual and hourly pay intervals into display abbreviations. The first conversion can discard a meaningful difference, while the second changes presentation. Preserve the source fact and ask before substituting a different qualification. [H08] [H09]

**Repeatable records.** For a history array, the interpreter looks for the container at the current index. If needed it uses an add-first control and waits. It fills the inner fields against that row's object, adds a row only if another profile record remains and a container is missing, then waits for the next index. The default predicate helper retries 50 times at 200 ms intervals, roughly ten seconds plus scheduling. Field execution within a list is sequential. The flat list and group chain start separately and join at the end. This does not guarantee a flat field such as country finishes before a dependent group begins. [H17] [H18] [H25]

## What a successful handler means

| Example | What the frame handler actually checks |
|---|---|
| Native select | The helper prefers a case-insensitive exact text match. Until then it retains a substring candidate, which a later partial match can replace. A missing match can still resolve the select promise. A matched option with an empty value can return without settling it. [H10] [H11] |
| Workday menu | Open the popup, wait 100 ms, match option text, take the parent's data value and signal text, input, change and blur on the paired input. That is evidence of a write attempt. [H12] |
| iCIMS search | Populate the search input and emit events, wait three seconds, click exact text matches and resolve. Empty results need a separate check. [H13] |
| iCIMS résumé | After assigning a file and signaling change, poll for the filename in the UI. This is stronger local evidence than dispatching change alone. A filename still cannot prove backend persistence. [H14] |
| SmartRecruiters | The phone path follows two open shadow roots. The autocomplete path looks for an inner input and types there. The latter path alone does not establish selection of an underlying entity. [H15] [H16] |
| Breezy | Format a date as year-month-day, send native events and attempt additional Angular notifications when available. [H23] |

The frame accumulator appends a field after its handler resolves and retains prior results on rejection. Combine that with the select behavior and two problems become visible. A displayed success can be a no-op, and an omitted field may have no explanation. These are control-flow observations, with no measured frequency. [H11] [H24]

## What to take forward

- Give each control a typed contract with a separate acceptance predicate. For a searchable location, require both displayed text and the selected option identity. A filename marker should count as local acknowledgment.
- Treat a repeated section as an ordered reconciliation problem. Match an existing record by employer and dates before creating a new one. Position alone can overwrite an applicant's earlier work.
- Keep the definition service separate from candidate data. The packaged handlers reveal how definitions are consumed. They do not reveal which strategies the service would return for a specific user or how often the rules are updated.
- Test a missing option, an empty placeholder, an embedded form that reloads and a second experience row added after a delay. Check that each field reaches a terminal outcome even when a handler fails.


---

# Careerflow AI · 2.20.14

**What stands out.** Careerflow separates two jobs that often get tangled together. Site configuration tells the extension where to look. A chain of answer handlers decides which candidate fact to use. Both paths converge on the same small set of native form writers. The most reusable idea is carrying the origin of an answer through that pipeline. The key tradeoff is that a handler finding an answer says little about whether the page accepted it. [C07] [C13] [C18] [C21]

## Execution map

| Stage | Observed behavior |
|---|---|
| Choose a form | Refresh stale or absent form definitions using an expected version. Match each pattern against the host URL after expanding asterisks. Store the chosen definition and look for configured submit controls. [C01] [C02] |
| Start a run | The panel command announces start, checks for a stored selector, calls the form population routine and reports completion or error. This check is a truthiness test. An empty object can pass it. [C03] [C02] |
| Prepare data | An hour-based expiry check also considers changes of institute user ID. Refresh missing or expired mapping tables. Combine available profile, role, LinkedIn, questionnaire and location data. Request previous answers in label and structured forms, with an empty-map fallback on failure. [C04] [C05] [C06] |
| Choose an extraction route | A truthy `fillBasicData` selects the structured route. Otherwise use question containers and labels. [C07] |
| Write | Collect field references first, handle a selected résumé if applicable, then visit resolved questions sequentially and dispatch to native writers. [C10] [C17] [C19] [C20] [C21] |
| Capture later changes | A separate listener on configured submit buttons collects form data when clicked. This is distinct from the panel's fill-complete event. [C24] [C25] |

### Route A · CSS containers and question categories

1. Query the first configured question-container selector. Within each container, use the first label selector and field selector. Read the first label's visible text, with child-node fallbacks. Create a question record when a label is available. Preserve raw and cleaned text, node references, mappings and candidate data. [C08] [C09] [C10]
2. Batch cleaned labels for a category lookup. The cleaning helper at content-script lines 165798–165803 strips punctuation, underscores and non-ASCII letters as a consequence of its JavaScript word-character rule, then lowercases and trims. A sponsorship question is further shortened at the first “ at ”. The client posts keys and joins returned category names to the question records by transformed text. This happens before the per-question handler chain, even when history might supply the answer. The server's classifier is unknown. [C10] [C11] [C12]
3. **Resolve by priority.** Unless disabled by institute policy, first seek a previous response by case-insensitive, trimmed label. Fall back to a second comparison that replaces required-field markers and collapses whitespace. Next, use the returned category to read a profile property, optionally translating the stored value through an answer table. Last, compare a configured CSS match's parent with the first field node and try mapped profile paths. The chain stops at a resolved question. A subsequent failed DOM write does not restart that chain here. [C13] [C14] [C15] [C16] [C20]
4. **A concrete edge case.** Two work-history sections can both ask for “Company”. The lookup table holds one record per cleaned key, so the later record replaces the earlier one for category assignment. Either record may still resolve another way. Preserve a stable section and occurrence ID when deduplicating remote requests. [C11] [C13]

### Route B · Named fields and nested sections

A serialized selector array describes field names and XPath candidates. The extractor treats résumé fields separately, can click an add-section control, and walks nested input selectors with a root section name. It can also invoke a configured clear-profile action. Saved responses are found through section and field maps. Profile paths serve as the fallback. The code calls this branch `SimplifySelector`. That internal name alone establishes neither a relationship to Simplify nor the provenance of the configuration. [C17] [C18] [C13]

**ATS example.** A separate Lever-specific branch recognizes an application URL and removes the trailing apply segment to load listing context in an iframe. This is evidence of job-context handling. The actual fill configuration is fetched separately, so a hardcoded Lever branch cannot establish live field coverage for Lever, Workday or Greenhouse. [C26] [C01]

## What counts as success?

| Control | Observed write | Engineering implication |
|---|---|---|
| Text or textarea | For ordinary empty values, set the property and attribute, emit bubbling input, change and blur events, and mark a parent. [C23] | A mark records an attempted value. A controlled component can later restore its original state. |
| Native select | Only try index zero. Compare lowercased value, displayed text or text prefix. Assign the selected index and dispatch change for each match in the current scan. [C21] [C22] | Index zero can be intentional. “No” followed by “No preference” can yield two matches and the latter can win. This is a static prediction. |
| Grouped choices | Skip already checked groups. The helper immediately before the dropdown writer checks the first equal or prefix-matching option and returns. [C21] [C22] | A list of candidate values does not imply multi-select support. Verify selected sets explicitly. |
| Résumé | The upload helper excludes the `careerflowResume` type on this path. It obtains a blob, constructs a file, assigns a file list and dispatches change. When configured, poll an XPath every 200 ms and resolve after at most 30 seconds of polling. [C19] | Both finding the marker and reaching the timeout resolve the wait. Treat a timeout as unverified. The blob request is outside that polling limit. |

The main writer pauses **100 ms per resolved question** for presentation. Twenty resolved questions imply about two seconds of scheduled pauses alone, even if every native write is cheap. This is arithmetic from the loop, not a measured application time. Several local exceptions are caught, and the writer returns no per-field acceptance record. A completed run cannot establish accuracy. [C20] [C21] [C03]

## Data boundary and design conclusions

The submit-click handler gathers configured values. The feedback path can include a cleaned URL, a form snapshot or body fallback, answer maps and an institute policy flag. It replaces HTML over 800,000 bytes with a placeholder. That limit applies to the HTML part. A click can precede client-side validation. Static inspection establishes a request path, without establishing transmission in any specific session, retention, training use or ATS acceptance. [C24] [C25]

- **Keep** versioned site definitions and carry the evidence for each answer into review. Separate DOM location, answer selection and write confirmation.
- **Change** the ordering for ambiguous history. Treat remembered answers as scoped suggestions when the section, employer, country or option set changes. Keep pronouns separate from gender and never infer a sensitive answer from a related profile property. The category table here explicitly consults the gender path for pronouns. [C15]
- **Measure** accepted values after a rerender, user edits after filling and explicit confirmation. Avoid retaining raw form HTML for this purpose. Prefer minimal, opt-in correction records.
- **Test first** duplicate labels, two prefix-compatible options, an intentional index-zero selection, a controlled input that reverts and an upload without a completion marker. These cases distinguish an apparently finished run from durable, correct values.


---

# Evidence and limits

## What was inspected

The five packages came from the earlier Chrome Web Store download. Versions and Store links appear below and in the package inventory. The sample was chosen from job autofill listings by visible user counts. It is a fixed sample, without a claim that this is a current global top five. All observations refer to these builds. The analysis used local files only. No extension was loaded into Chrome, no applicant data was supplied, and no actual ATS or vendor answer service was tested.

| Build | JavaScript files | Main evidence | Focused REA inputs |
|---|---:|---|---:|
| [Simplify 3.1.20](https://chromewebstore.google.com/detail/simplify-copilot-autofill/pbanhockgagggenencehbnadejlgchfc) | 13 | Main content, page and background scripts, packaged rules | 17 |
| [Jobright 1.29.1](https://chromewebstore.google.com/detail/jobright-autofill-%E2%80%93-insta/odcnpipkhjegpefkfplmedhmkmmhmoko) | 20 | Content loader, helper, background and adapter factory | 25 |
| [SpeedyApply 2.29.0](https://chromewebstore.google.com/detail/speedyapply-job-applicati/mbgjopdedgonlbpikjfibkccpmhjbnag) | 10 | Content dispatch, background, matching and response storage | 24 |
| [Huntr 2.0.45](https://chromewebstore.google.com/detail/huntr-job-search-tracker/mihdfbecejheednfigjpdacgeilhlmnf) | 6 | Main content, background, dedicated frame interpreter | 19 |
| [Careerflow 2.20.14](https://chromewebstore.google.com/detail/careerflow-ai-job-applica/iadokddofjgcgjpjlfhngclhpmaelnli) | 3 | Content bundle, configuration and question handlers | 15 |

## Where REA helped and where it stopped

1. **Inventory.** The 52 JavaScript files contain roughly 21.5 million tokens using the o200k_base tokenizer. The earlier size estimate omitted non-JavaScript configuration. Targeted parsing included Simplify's roughly 61 MiB JSON fallback. Counts of field keys use the literal first element of each top-level mapping. The per-rule count deduplicates each key within a rule. [S05]
2. **Single-file probes.** REA 7.2.0 ran in structure-only mode on seven selected inputs across the sample. Huntr's frame bundle, Simplify's small loader and a Jobright submission helper returned nonzero syntax-tree counts. Four large targets reached the member-mutation analysis limit of 524,288 alias states. These were the main Simplify script, Jobright helper, SpeedyApply content script and Careerflow content bundle. A summary reporting zero parse failures can still contain an interrupted analysis. All seven are recorded, including partial results.
3. **Source reading.** Analysts followed the client logic in original or locally formatted files and recorded small unique anchors in the originals. Static source and configuration provide the behavioral evidence. A single anchor locates the surrounding block. A cross-file inference can require several anchors. The review was targeted, so an unobserved feature may exist elsewhere.
4. **Focused probes.** Acorn parsed source as inert syntax. For each eligible anchor, the analysis selected a containing function or method of manageable size, wrapped it as a parenthesized expression or class member and deduplicated identical ranges within a file. REA ran its complete semantic mode on 100 resulting inputs, with zero parse failures. Some inputs contain nested functions analyzed in other extracts. Counts overlap and cannot rank complexity. The original scope, imports and framework are absent from isolated functions. REA marks semantic coverage as unknown. The graph does not prove runtime reachability, and some citations rely entirely on direct reading.
5. **Cross-check.** REA's timer nodes helped locate waits for closer inspection. The extract covering Huntr's select and several custom controls contains four timer nodes, while SpeedyApply's save-on-transition extract contains one. Following their actual branches distinguishes fixed menu delays from a deadline that gates learning. Counting timers would not measure either extension's latency. [H11] [H12] [H13] [P17]
6. **Integrity.** The inventory records SHA-256 for 52 JavaScript files, five manifests and the separate Simplify configuration. All 132 citation strings were checked for a single match in the referenced file and their exact byte ranges were verified. All 100 wrapped probe inputs were reconstructed and hash checked. This verifies the locations and inputs, independently of the engineering interpretations.

## How to use the evidence

Each two-digit reference has a product prefix. S denotes Simplify, J Jobright, P SpeedyApply, H Huntr and C Careerflow. Start and end offsets are zero-based UTF-8 bytes with the end excluded. Line numbers start at one. A minified file can have an entire implementation on one line. Search for the short literal anchor or use the byte range in the exact build. Read the enclosing branch and its callers before generalizing.

The design recommendations and test outcomes are proposals. The reviewed clients can consume remote settings and feature flags that vary with account, rollout or layout. They expose request shapes and local handling. They cannot establish the server model, training, internal prompts, retention policy, live configurations, conversion rates or applicant outcomes. Titles such as “best reference” express a judgment about a mechanism visible in this sample.


# Reference locations

Each range below uses zero-based bytes in the named file. The end is exclusive. The CSV contains exact search anchors.

## Simplify 3.1.20

| ID | Source file | Byte range | Observation |
|---|---|---|---|
| S01 | `background.js` | 2171711–2171727 | Keyboard command dispatches triggerFill to frame 0. |
| S02 | `contentScriptMain.js` | 4326583–4326598 | Content listener checks fill status and requests a user-initiated fill with continuous setting. |
| S03 | `contentScriptMain.js` | 280701–280745 | Default configuration loader reads the packaged asset. |
| S04 | `contentScriptMain.js` | 289357–289369 | Incomplete configuration after background or stored reads leads to the packaged fallback. |
| S05 | `remoteConfig.json` | 1–24 | ATS object used for the counts of rule entries, mapped tuples and tracked selectors. |
| S06 | `contentScriptMain.js` | 2884413–2884461 | URL and exclusion checks, optional identity and container checks, and embedded DOM alternatives. |
| S07 | `contentScriptMain.js` | 2774738–2774758 | Mapped scan precedes tracked scan and shares its status, input and element maps. |
| S08 | `contentScriptMain.js` | 761015–761027 | Templated paths receive indexes, lengths and values plus optional fallback substitutions. |
| S09 | `contentScriptMain.js` | 1512764–1512777 | Mapped record stores key path, projected value, frame, hash, required, fillable and manual state. |
| S10 | `contentScriptMain.js` | 2775920–2775935 | Tracked question key incorporates a label occurrence suffix. Options and node ownership are checked. |
| S11 | `remoteConfig.json` | 56706753–56706779 | Workday settings include React defaults, paced writes, name paths and nested experience actions. |
| S12 | `contentScriptMain.js` | 1513620–1513655 | Recognized Workday experience rows trigger re-finding for each entry. |
| S13 | `remoteConfig.json` | 9170339–9170363 | Greenhouse fallback marks invalid flags as potentially stale and lists scoped field and action paths. |
| S14 | `contentScriptMain.js` | 2999742–2999772 | One advance-blocking check can ignore the adapter’s stale invalid flag. |
| S15 | `contentScriptMain.js` | 1208724–1208740 | React method routes files and explicit events separately and allows conditional DOM fallback. |
| S16 | `contentScriptMain.js` | 730691–730720 | React bridge correlates page replies by attempt and field key. |
| S17 | `pageScript.js` | 87288–87311 | Page-side writer requires event handlers and dispatches input, change and blur on a native select branch. |
| S18 | `contentScriptMain.js` | 1209624–1209656 | Bounded paging and exact or allowlisted suffix matches for a virtualized list. |
| S19 | `contentScriptMain.js` | 1242970–1242996 | Writer computes a deadline, dispatches actions or a method, then checks method results and timeouts. |
| S20 | `contentScriptMain.js` | 1418731–1418774 | An unconfirmed group can block final completion despite handled fields. |
| S21 | `contentScriptMain.js` | 2817285–2817294 | Tracked questions route to the unified Copilot handler or legacy requestGPTValues based on a flag. |
| S22 | `background.js` | 2138354–2138374 | Unified builder includes question, context, job and policy with mode-specific option handling. |
| S23 | `background.js` | 2135455–2135463 | Unified requester chunks and retries batches, then selectively retries internal-error slots. |
| S24 | `contentScriptMain.js` | 1325913–1325928 | Late-answer check compares edit state, filled state, context and the ordered option list. |
| S25 | `contentScriptMain.js` | 2823666–2823675 | Caller applies late-answer guard when preserveUserEdits is enabled and logs the drop reason. |

## Jobright 1.29.1

| ID | Source file | Byte range | Observation |
|---|---|---|---|
| J01 | `contents.d42e7fcf.js` | 7222–7275 | Loader delegates helper injection and checks bootstrap readiness. |
| J02 | `helper-app.41ea2652.js` | 4760064–4760097 | Factory table has 79 keys in this build and creates one target-specific class. |
| J03 | `helper-app.41ea2652.js` | 3324701–3324739 | Target detection includes a distinct Greenhouse custom URL branch. |
| J04 | `helper-app.41ea2652.js` | 3366786–3366851 | Base fill opens a per-site rule session. |
| J05 | `helper-app.41ea2652.js` | 1983027–1983056 | Resolver overlays eligible remote tables on built-ins with a version floor. |
| J06 | `helper-app.41ea2652.js` | 3368154–3368217 | Default pipeline orchestrates answers, upload, regular fields, history and dependent questions. |
| J07 | `helper-app.41ea2652.js` | 3401682–3401729 | Serializer strips local fields, normalizes numeric type and omits options for searchable fields. |
| J08 | `helper-app.41ea2652.js` | 3406497–3406532 | Requested elements include site source and optional job and résumé identifiers. |
| J09 | `helper-app.41ea2652.js` | 3406173–3406215 | Configured streaming can fall back to the ordinary background answer request. |
| J10 | `static/background/index.js` | 143146–143184 | Background sends an option-filtered answer request to a remote service. |
| J11 | `helper-app.41ea2652.js` | 3410725–3410761 | Shared handler prefers exact label keys and rejects ambiguous normalized alternatives. |
| J12 | `helper-app.41ea2652.js` | 3362910–3362956 | Dependent question identity combines normalized label, type and first available element marker. |
| J13 | `helper-app.41ea2652.js` | 6334661–6334725 | HiringThing enables three conditional rounds with a quiet window and deadline. |
| J14 | `helper-app.41ea2652.js` | 3376410–3376486 | Later rounds merge newly observed and late-ready rules and filter before requesting. |
| J15 | `helper-app.41ea2652.js` | 6324284–6324356 | Referral detail guard captures source scope, ownership and closure. |
| J16 | `helper-app.41ea2652.js` | 3465164–3465217 | Dynamic guard checks trusted edits and revalidates ownership, value and option identity. |
| J17 | `helper-app.41ea2652.js` | 3466938–3466977 | Delayed native readback checks retained state and classifies outcomes. |
| J18 | `helper-app.41ea2652.js` | 7228375–7228419 | Workday infers date granularity from month, day and year subcontrols. |
| J19 | `helper-app.41ea2652.js` | 7131353–7131400 | After setting country, Workday re-extracts rules and conditionally requests new answers. |
| J20 | `helper-app.41ea2652.js` | 7180224–7180260 | Workday search ranks exact, expanded and optionally fuzzy matches with mode-specific thresholds. |
| J21 | `helper-app.41ea2652.js` | 5787559–5787584 | Fuzzy matcher normalizes edit distance and abstains on a top-score tie. |
| J22 | `helper-app.41ea2652.js` | 6079547–6079615 | Greenhouse starts education lookup before regular fields, then runs runtime validation. |
| J23 | `helper-app.41ea2652.js` | 6082755–6082790 | Greenhouse checks root, displayed location and option identity before retaining a selection. |
| J24 | `helper-app.41ea2652.js` | 5197719–5197769 | Ashby requests save verification when active, then reconciles progress with DOM state. |
| J25 | `helper-app.41ea2652.js` | 5301059–5301103 | Ashby groups expected controls by normalized label and can revoke filled progress. |

## SpeedyApply 2.29.0

| ID | Source file | Byte range | Observation |
|---|---|---|---|
| P01 | `content-scripts/content.js` | 924667–924675 | First route accepting URL or selector supplies a script. |
| P02 | `content-scripts/content.js` | 904109–904126 | Start of 28-entry route table including Workday. |
| P03 | `content-scripts/content.js` | 925311–925330 | Child receives a requested profile via frame relay. |
| P04 | `content-scripts/content.js` | 901329–901341 | Workday attaches per-page tasks and checks error markers. |
| P05 | `content-scripts/content.js` | 903587–903622 | Multiple Workday page names dispatch to one questionnaire reader. |
| P06 | `content-scripts/content.js` | 898021–898033 | Questionnaire reads rich text, opens options and correlates answers by index. |
| P07 | `content-scripts/content.js` | 725332–725344 | Built-in profile rules precede the stored response list. |
| P08 | `content-scripts/content.js` | 725458–725470 | Structured profile generates phrase and count rules. |
| P09 | `content-scripts/content.js` | 726856–726868 | Question exclusions, thresholds and option tie handling. |
| P10 | `content-scripts/content.js` | 726586–726598 | Tokenizer retains unique words and filters short stop words. |
| P11 | `content-scripts/content.js` | 878205–878217 | Workday follows the listbox relationship and waits through placeholders. |
| P12 | `content-scripts/content.js` | 881940–881952 | Native prototype setters and bubbling events after common input helper. |
| P13 | `content-scripts/content.js` | 701612–701644 | XPath wait reschedules on animation frames. |
| P14 | `content-scripts/content.js` | 701878–701890 | Alternate wait has timeout and retry counts. |
| P15 | `content-scripts/content.js` | 884946–884958 | Work history creates missing indexed containers. |
| P16 | `content-scripts/content.js` | 881354–881366 | Workday removes existing uploads before adding a resume. |
| P17 | `content-scripts/content.js` | 732253–732265 | Captures responses only if a step disappears before a deadline. |
| P18 | `content-scripts/content.js` | 899204–899216 | Capture skips indexes considered answered by the script. |
| P19 | `background.js` | 322432–322444 | Responses indexed by sorted terms are stored locally and queued for sync. |
| P20 | `content-scripts/content.js` | 707472–707492 | Inline drafting control reads prompt text from a neighboring label. |
| P21 | `background.js` | 329881–329908 | Generated answer request uses profile, prompt and job context. |
| P22 | `content-scripts/content.js` | 777574–777586 | Two Greenhouse layouts use separate fill sequences and completion signals. |
| P23 | `content-scripts/content.js` | 899741–899756 | Workday review has distinct settings for saving and submission. |
| P24 | `content-scripts/content.js` | 773679–773691 | One Greenhouse reader uses the shared question matcher. |
| P25 | `content-scripts/content.js` | 703439–703469 | Common field helper emits keyboard events around setting the value. |
| P26 | `background.js` | 323105–323158 | Background sync batches new saved answers. |
| P27 | `content-scripts/content.js` | 884762–884781 | Experience stage coordinates several distinct data groups. |
| P28 | `content-scripts/content.js` | 725166–725198 | Reads the saved response list from local storage. |
| P29 | `content-scripts/content.js` | 710285–710309 | Inline answer control streams text to a textarea and emits input changes. |
| P30 | `background.js` | 333659–333689 | Background relay table directs requests up and profiles back to child frames. |
| P31 | `content-scripts/content.js` | 700788–700813 | CSS waiter resolves on a match and observes subtree changes. |

## Huntr 2.0.45

| ID | Source file | Byte range | Observation |
|---|---|---|---|
| H01 | `background.bundle.js` | 122912–122945 | Background loader retrieves application strategies. |
| H02 | `content.bundle.js` | 2446746–2446774 | Strategy dispatch accepts a URL substring, list or DOM presence. |
| H03 | `content.bundle.js` | 2727510–2727534 | Tab state separates matching fields from parsed job details. |
| H04 | `content.bundle.js` | 2447004–2447020 | Frame discovery matches a child frame URL. |
| H05 | `content.bundle.js` | 2447326–2447344 | Injects the dedicated frame parser and writer. |
| H06 | `autofill.bundle.js` | 869535–869565 | Frame receiver separates discovery and filling. |
| H07 | `content.bundle.js` | 2504699–2504719 | A field specification pairs the source with selector, type, wait and transforms. |
| H08 | `autofill.bundle.js` | 858985–859000 | Field transforms include string interpolation and named value maps. |
| H09 | `autofill.bundle.js` | 860734–860762 | Degree conversion is lossy and salary periods have iCIMS aliases. |
| H10 | `autofill.bundle.js` | 859147–859198 | Option search keeps a substring match until an exact match. |
| H11 | `autofill.bundle.js` | 862089–862108 | The select branch can resolve even without a matching option. |
| H12 | `autofill.bundle.js` | 862315–862336 | Popup choice is translated to the underlying data value. |
| H13 | `autofill.bundle.js` | 863048–863077 | A fixed delay precedes scanning list items. |
| H14 | `autofill.bundle.js` | 863961–863981 | One upload path observes the filename after the change event. |
| H15 | `autofill.bundle.js` | 865873–865906 | Phone field uses nested open shadow roots. |
| H16 | `autofill.bundle.js` | 866173–866206 | The autocomplete writer types into an inner input. |
| H17 | `autofill.bundle.js` | 868977–869003 | Repeatable group creates and waits for the next indexed row. |
| H18 | `autofill.bundle.js` | 868315–868341 | Top-level and grouped work are joined by a promise barrier. |
| H19 | `content.bundle.js` | 2726117–2726149 | Page setup checks periodically for a configured watch target. |
| H20 | `content.bundle.js` | 2448322–2448329 | Mutation observer reacts to child and attribute changes. |
| H21 | `content.bundle.js` | 2511178–2511194 | Results UI distinguishes grouped and single fields. |
| H22 | `content.bundle.js` | 2509699–2509711 | Content UI routes frame or local fills, then records results. |
| H23 | `autofill.bundle.js` | 864811–864827 | Specialized date format and Angular notifications. |
| H24 | `autofill.bundle.js` | 868196–868232 | Results append on handler resolution, failures keep prior results. |
| H25 | `autofill.bundle.js` | 858894–858911 | Bounded predicate polling in the frame helper. |

## Careerflow 2.20.14

| ID | Source file | Byte range | Observation |
|---|---|---|---|
| C01 | `contentScript.bundle.js` | 17238946–17238992 | A stale or missing form selector cache triggers a service fetch using an expected version. |
| C02 | `contentScript.bundle.js` | 17287229–17287261 | RootWrapper matches URL patterns, stores a chosen form and locates submission controls. |
| C03 | `contentScript.bundle.js` | 17385741–17385758 | Panel request tests for a chosen selector, delegates to populateJobForm and reports lifecycle status. |
| C04 | `contentScript.bundle.js` | 14838452–14838497 | Configuration and profile refresh use a one-hour timestamp and account comparison. |
| C05 | `contentScript.bundle.js` | 14842344–14842393 | Profile detail, role, LinkedIn data, questionnaire and location are combined where available. |
| C06 | `contentScript.bundle.js` | 14836801–14836855 | Reads label and structured answer histories, with empty-map fallback on error. |
| C07 | `contentScript.bundle.js` | 14863493–14863528 | After preparing data, fillBasicData determines which of two extraction flows runs. |
| C08 | `contentScript.bundle.js` | 14775681–14775720 | Question containers use the first configured CSS query. |
| C09 | `contentScript.bundle.js` | 14773756–14773801 | First label text and fallback child nodes supply label candidates. |
| C10 | `contentScript.bundle.js` | 14829623–14829680 | Raw and cleaned labels, DOM references, profile and maps become one record per labelled question. |
| C11 | `contentScript.bundle.js` | 14828185–14828240 | One record per transformed label receives a category from a batch lookup. |
| C12 | `contentScript.bundle.js` | 5024322–5024345 | Category service receives an array of cleaned keys by POST. |
| C13 | `contentScript.bundle.js` | 14865827–14865872 | Ordered handlers optionally consult saved answers, then categories, then configured selectors. |
| C14 | `contentScript.bundle.js` | 14783225–14783289 | Exact lowercase trimmed label has priority over a match with required markers removed. |
| C15 | `contentScript.bundle.js` | 14785553–14785593 | Categories address profile fields with optional value translation, including mappings for sensitive questions. |
| C16 | `contentScript.bundle.js` | 14793997–14794035 | Selector fallback compares a matched node's parent to the first extracted field before profile lookup. |
| C17 | `contentScript.bundle.js` | 14818272–14818322 | Structured selectors carry resume paths, named fields and optional nested section actions. |
| C18 | `contentScript.bundle.js` | 14811603–14811648 | Structured flow maps section and field keys into historical values, with a separate profile lookup handler below. |
| C19 | `contentScript.bundle.js` | 14850394–14850440 | Resolves a CSS or XPath file input and optionally polls for a completion marker. |
| C20 | `contentScript.bundle.js` | 14861941–14862013 | Each resolved question is passed serially to the shared writer after a 100 ms pause. |
| C21 | `contentScript.bundle.js` | 14807232–14807276 | Writer branches on current value, selected index and checked state and returns no per-control success record. |
| C22 | `contentScript.bundle.js` | 14802076–14802126 | Select options allow exact value, exact text or prefix matches during a full option scan. |
| C23 | `contentScript.bundle.js` | 14804301–14804351 | Empty input writes set the property and attribute, emit events and annotate a parent node. |
| C24 | `contentScript.bundle.js` | 17196237–17196267 | Click on a configured button invokes form-data collection independently of ATS acceptance. |
| C25 | `contentScript.bundle.js` | 6034524–6034557 | Feedback path prepares answer maps and a policy flag for a post alongside URL and size-limited HTML. |
| C26 | `contentScript.bundle.js` | 15604181–15604209 | Lever apply view reconstructs the listing URL for a separate job information iframe. |
