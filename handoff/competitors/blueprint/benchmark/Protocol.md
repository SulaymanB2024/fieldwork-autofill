# Paired benchmark for future use

These are proposed scenarios. No extension was exercised. Each source ID is inspiration for a failure mode, including some transferred to another site for testing. It does not claim a particular implementation or defect on that test site.

## Test unit

Use one consenting, isolated test account per tool where required. For each scenario and profile use the same authorized test layout, profile snapshot, résumé revision, browser version and settings. Use equivalent product tiers and note any plan limitation. Keep only one competing extension enabled in each isolated profile. Never use real applicant documents, submit to employers or trigger a real application. The protocol ends at review. A simulated success marker on an authorized test form cannot establish employer receipt.

Before either run, create an answer key for every question occurrence and expected conditional branch. Use form-specific stable IDs. Include one eligible required contact control in every case so the denominator cannot be empty. Lock which fields are expected to be automatic, manual-only, blocked by missing data, optional or pre-existing. State the applicant intervention and its trigger in advance. If the requested condition cannot be represented, replace the test fixture before locking the study and apply the same replacement to both products. Do not discard a genuine unsupported result.

## Profile variants

Each is synthetic. Apply the scenario-specific change last. The profile is a constant within a paired comparison. Use only test addresses controlled by the test environment. Field-level ground truth stays outside telemetry.

| ID | Conditions |
|---|---|
| P1 | Complete single-record profile, one current role, one school and one approved résumé. |
| P2 | Two roles at the same employer, distinct start dates and two similarly named schools. |
| P3 | Two countries in work history, different eligibility by jurisdiction and accented names. Do not automate eligibility decisions. |
| P4 | No optional URLs or salary preference, explicit false for one factual binary input and a zero-valued numeric field. |
| P5 | Pre-existing corrected title, two file revisions with the same display name and a manually cleared field. |

## Recording

The plan contains 120 pairs and 240 rows. The listed order is a balanced randomized assignment, with one first and one second per pair. Preflight both sessions before either timed run. Start a new application instance for each row. Log versions and fixture revisions at execution. Count rows once even with retries. Record unsupported, crashed, timed out or cancelled in terminal_outcome and keep those starts in the analysis. Until a row is run, leave observed columns blank. Blank means unknown, never zero.

Use a fixed pilot deadline of 120 seconds to first review or terminal outcome. Pause scripted applicant interaction until the intended scenario trigger. Verify state after a stable render and again at a last checkpoint five seconds later or after a non-submitting step transition, whichever exposes the relevant state. Record the checkpoint type. Mark a required declared manual item separately from a repair. Freeze automatic scores before voluntary applicant corrections. If a field is not independently observable, mark it unknown and do not award correctness. Score repair burden in a separate review pass.

- eligible_all and eligible_required come from the external key, including controls missed by a product. attempted counts distinct targets with an attempted write. wrong_ever counts each target at most once. Any out-of-scope mutation goes in unsafe_events as well.
- initial_match means an apparent match to the proposed value on first read. rechecked and lost are the subset with another observation and the number of those that reverted. verified_correct and required_correct use the answer key at the automatic checkpoint.
- Record no_repair_pass as 1 only when every eligible required blank is correct, the run reaches review, no eligible field requires repair and no unsafe event occurred. Optional empty controls are not repairs unless a wrong value needs fixing. Otherwise use 0. Do not score not-yet-run rows.
- reviewable_after_help indicates all required fields and decisions are valid after review. Log repairs, applicant-only decisions and active seconds separately. Leave remote_calls blank unless directly observable. Record actual elapsed time and the timeout flag. Report successful-run p95 alongside terminal failures and the fraction reviewable at 120 seconds. Use zero through the deadline for the latter outcome when not reached.
- Compute a paired pass difference per case and average within each site, then average sites equally. Report both-won, both-failed and discordant pairs. Bootstrap whole scenario clusters within site for a preliminary interval. Six clusters per site is thin evidence. Size a larger held-out comparison before claiming superiority. When adding a candidate, rerandomize all three arms in that held-out test.

The applicant-only and test-only measures differ from production telemetry. Do not infer accurate answers from a retained string, a lack of edits or an extension's own progress bar.
