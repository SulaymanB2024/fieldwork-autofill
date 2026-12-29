# Which improvements to test next

## 1. Recover the slowest controls without guessing

Greenhouse was the slowest of the three fully measured families. Its median was 7.33 s, compared with Lever at 2.48 s and Ashby at 1.39 s. The mobile and computer networks used by actual applicants may behave differently. The Greenhouse worker frequently waits for education menus in sequence. Deleting those waits can turn a slow correct answer into a quick blank.

Instrument focus to first option, first option to stable matching option, selection to settled value, and a separate no-result timeout. Use an observer scoped to the owned popup while retaining a bounded deadline. First handle suggestions that exist already. Permit debounced searching only after the underlying widget is ready. Cache candidate vocabulary with a platform and version, recheck all live options, and discard the cache after a mismatch. Never persist a site's internal location ID for reuse. Test dropped and reordered responses, multiple regions with identical city names, two fieldsets open together and a late human edit.

## 2. Education and eligibility are different problems

Known misses on the 0.2.1 draw included 9/19 expected graduation dates, 8/35 school prompts, 8/8 student prompts and 7/11 GPAs. Some misses reflect a mismatch between the expected type and the actual question. A label asking if a student is pursuing a specific discipline can require a degree, subject and enrollment level. A boolean by itself cannot answer it. FL021 requested a year, but the frozen evaluator wanted a month and year. Version 0.2.2 corrected two direct student radio prompts on later regression tests. Keep those outcomes distinct.

Define separate fact types for graduation month, academic term, enrollment status, subject and degree level. Conversion to Spring/Fall requires an agreed calendar and hemisphere. A 3.8 GPA is not interchangeable with a 10-point grade. For a closed list of schools with no exact match, let the applicant decide whether to use Other or skip. Include accents, equivalent names, campuses, cross-country transfers and more than one enrollment record in the next challenge.

## 3. Treat mixed prompts as a source of errors

The baseline read portions of a prompt as separate facts. On the broad release, an address-duration question received an address and an ordering question mentioning mobile engineering received a phone number. The patch adds priority rules for these cases. Additional partial-answer problems to track include an availability and location field (FA036) and a broad website/other-links prompt (FA044). A valid-looking URL in an unexpected control still trips the strict key. An abstention is preferable when the profile is insufficient. Track the unexpected-edit count, latency and usable coverage on new employers together.

## 4. Learn from corrections without amplifying them

The present model stores one explicit association after confirmation, then requires a second confirmation for automation and future agreement with the reviewed profile. Evaluate it in a longitudinal opt-in study. For each proposed association, measure confirmations, later manual corrections, avoided re-entry, revoked links, days since confirmation, and the time spent reviewing. Keep the evaluation on future documents distinct from training clicks. Include a new profile version and a changed employer tenant as negative controls. The four-visit local test demonstrates the mechanism only. It supplies no population estimate of saved time.

## 5. Start-to-finish needs an authorized testing environment

The maximum visible completeness in this study was bounded by files and individual decisions. Even assuming every remaining résumé succeeded, only 18/127 forms would have had no other outstanding mandatory requirement under this rubric. Treat the rest as document or decision handoff. A writing feature belongs in a separate queue with applicant approval. No credits should be added for drafts the user did not accept.

Use an employer-provided sandbox with test accounts and a harmless synthetic PDF for later screens. Count a file only if the page shows the intended document after validation. Maintain an external egress block, no final submission and explicit review for any new commitment. Track time to the last review screen, remaining required controls, changed user edits, steps reached, accessible accounts and approvals. Workday gates remain part of the reachable-employer denominator. No account bypass, silent saving or invented eligibility is needed.
