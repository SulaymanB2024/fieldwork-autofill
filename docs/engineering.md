# Fieldwork engineering map

## The useful unit of work

The atomic result is a correct fact committed to an identifiable control and still present after the site re-renders. A keystroke, an HTTP 200 or a worker success message can all occur without a committed answer. Keep one result for every independently listed control. Count wrong guesses, withheld answers, ambiguous options and missing access separately.

## Execution path

1. The user opens the side panel. The panel loads an approved profile and at most 100 remembered associations from Chrome local storage. Chrome restricts storage access to trusted extension contexts. The optional PDF stays out of the page unless an attachment action explicitly selects it.
2. The worker binds a command to an active tab, target URL and document IDs. A per-tab busy flag serializes fills. Stop can interrupt a pending run. Isolated scripts are injected for the current action. The extension does not grant itself access to a signed-in session, call an ATS API directly or advance an application.
3. The engine walks accessible documents and open shadow roots. Labels, ARIA relationships, fieldsets, autocomplete metadata, input kinds, hints, and repeated sections inform the policy. Passwords, declarations and third-party questions have priority over personal contact matches. Existing answers and trusted user changes stay intact. Unsupported frames and closed shadow roots can hide questions.
4. The policy resolves scalar facts or binds an education or work record. Existing anchors constrain each record. A unique forced assignment wins. Ambiguity goes to review. A blank set can use profile order. Greenhouse school, degree, discipline and month/year segments share an indexed row. Missing rows must be added by a person. Current jobs never imply an end date.
5. The panel submits the preview's document and field identifiers to the worker. A fresh snapshot verifies question identity and blank state. Country and dependent controls precede general text, then geography. Up to four passes handle newly exposed controls within the time budget. A new or changed question can require another scan. The benchmark exercises a cold worker fill without the human preview delay. The panel has a separate full-browser test.
6. Standard controls use native property setters and input/change events. Selection is based on a unique matching label. Geography and education use site-owned menus. They check the candidate twice, require a committed selection, and clean up their own filter text when safe. Workday matches the popup launched by its own state control and excludes the persistent phone-code chip. Name, address and date fields use distinct rules.
7. Readback checks validity, document connectivity and selected values. Undo is a document-local stack for native controls that have not been edited. It cannot recall network transmissions, uploaded files or server autosaves. No background job attempts submission. The final build adds a temporary capture listener around each write, attach and undo operation. A submit event cancels pending work and warns the panel. The listener is removed in a finally block. Network calls, silent saves, direct form.submit() calls and events captured earlier by site code are outside this guarantee.

## Power user lifecycle

Assume an existing résumé plus a reviewed structured profile. A PDF alone is insufficient to establish a correct profile. PDF.js is loaded only on import. The first ten text pages can supply unambiguous email, North American phone and GitHub or LinkedIn profile links into empty editor fields. Image OCR, employment dates, education dates and GPA extraction are outside that parser. The user reviews the result and saves. The structured profile is authoritative. A replacement PDF does not overwrite an existing answer.

For a new, simple contact question, open Answer here and choose Link to profile. Confirm the first answer with the automatic-fill checkbox selected. A second independent document with the same context and unchanged fact must receive the same confirmation. On a later visit the normal Fill action may then use that profile field. Matching requires exact prompt context, input type, section, site or tenant scope, the unchanged profile value and a live 30-day record. Distinct documents count once each. A reload is a new document and is weaker evidence than a genuinely new posting. Corrections, mismatches and Undo prevent automatic reuse until confirmed again. Forget deletes the mapping. No predicted answer ever votes for itself.

A family-employment question can show a tentative No when both choices are unambiguous. It remains an unanswered question until a person confirms it, including on return visits. The same caution applies to declarations about visas, authorization and personal status. Repeated prompts about a supervisor or relative should never become personal contact fields. The policy uses conservative language rules, so manually inspect unfamiliar wording and languages. Review is required before using answers in a real application.

## Where the designs came from

[Design evidence](design-evidence.json) preserves the original research links and pinned revisions for 25 public projects. These are sources of ideas. They are not measurements of competitor success. No competitor runtime or third-party autofill source is bundled into the product.

| Evidence | Decision in this repo | Challenge to maintain |
| --- | --- | --- |
| Simplify S24 and S28 | Check option identity and document changes, serialize writes | Edit during a delayed lookup and reorder options |
| Jobright J19 and J74 | Re-scan dependent controls and abstain on conflicting mappings | Country changes the address layout, duplicated labels |
| vesaias/JobNavigator and ShahaanK/workday-autopilot | Require an owned, stable menu before committing a result | Two visible listboxes and a stale phone chip |
| nusyislam/application-autofill | Match existing rows before using positional fallback | Two jobs at one company in reverse order |
| kledawson/job-autofill and offlyn-ai/offlyn-apply | Confirm and scope evidence, expire it and recheck current facts | Identical question on a different tenant, changed profile |
| rockbenben/form-pilot and aprameyak/applyfill | Protect corrections, demote learned entries on undo | Undo after an applicant edits a value |
| superfill-ai/superfill.ai and averatec0773/offeros | Separate page evidence from worker claims | Value visible with no committed option, missing field |
| arnavpodichetty/getmeajobpls | Treat online forms as capable of instant saving | Block all writes to remote services during evaluation |

## Engineering priorities

* Measure page access independently. A legitimate authenticated test tenant with permission to enter synthetic data is the next dependency for Workday's later screens. A login page cannot yield a completion time.
* Keep academic lists and employer-specific menus separate from local static aliases. Add a new domain to the research network gate only after documenting the precise read-only operation. European education hosts are outside this run's education gate.
* Reduce the long tail by waiting for an owned option-list mutation and handling definitive no-result states. Avoid blind retries across a changed page. Never cache campus IDs or city IDs across employers.
* Expand the test profiles across countries, addresses, schools, degree types and non-English labels. Add unseen employers before claiming an improvement. Record false writes per employer, the minutes of human review, and a separate upload verification rate on a consenting sandbox.
* For learning, measure interventions saved and accuracy on the next distinct application. Keep test and training employers disjoint when reporting generalization. Reusing a previous answer on exactly the same page is a regression check.
