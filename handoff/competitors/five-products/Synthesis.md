# How five job autofill extensions work

**Study Jobright first for reliability and Simplify first for coverage.** Jobright has the strongest examples I found of rechecking a changed form and withdrawing a success. Simplify has the clearest reusable separation between ordinary profile fields and employer questions. For an independent product, combine those two ideas before adding answer generation. Their value is easiest to see when a user changes country halfway through a fill. The old answer can be correct for the old form and wrong for the one now on screen. [J19] [J23] [J25] [S07] [S09] [S24]

This is a static engineering comparison of five Chrome packages. It identifies which implementation to study for each problem. **Actual speed, accuracy and the overall performance winner remain unmeasured.** An applicant tracking system (ATS) hosts or manages the application. The same ATS can serve different layouts, company-specific questions and embedded forms.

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
