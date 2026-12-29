# Workday first-step observations

**No sign-in, registration, upload, save, step advance or application submission was attempted.** Public forms loaded online in isolated Chromium sessions. The runner blocked network access before exposing any synthetic application values to the form. [Methods and checks](../../bench/workday/README.md) cover the guard, fixed answer key and access rules.

## Frozen 0.2.0

3 of 40 employers displayed **My Information** in a signed-out browser. 37 displayed an account step. The extension retained 21 of 24 expected personal values (87.5%) across guest first steps. **Final application completion is unmeasured.** Progress bars describe multiple steps. Checking the first screen gives no evidence of successful later steps.

| Stratum | Employers | Account | Guest | Other | Retained facts | All eight | All visible required verified |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary | 20 | 18 | 2 | 0 | 14/16 | 0/2 | 0/2 |
| Diagnostic reserve | 20 | 19 | 1 | 0 | 7/8 | 0/1 | 0/1 |
| Combined description | 40 | 37 | 3 | 0 | 21/24 | 0/3 | 0/3 |

The primary and reserve groups came from the same preselected list. The [machine-readable summary](summary.json) retains every employer, failed load and repeat access check. An extra visit never adds an employer to the count. The pooled rate describes these observed guest pages only. The forms share a platform and the guest sample is small.

| Guest screen | Known | Individually required known | Load s | Worker s | Worker through second read s | Blank or unverified required controls |
|---|---:|---:|---:|---:|---:|---|
| [FW003](release-FW003.json) First Financial Bank (primary) | 7/8 | 4/4 | 60.655 | 5.445 | 7.756 | How Did You Hear About Us?, Country Phone Code |
| [FW015](release-FW015.json) Galderma (primary) | 7/8 | 4/5 | 35.274 | 1.334 | 3.624 | How Did You Hear About Us?, State, Phone Device Type, Country Phone Code |
| [FW025](release-FW025.json) Auto-Owners Insurance (reserve) | 7/8 | 7/8 | 16.624 | 0.620 | 2.595 | How Did You Hear About Us?, State, Country Phone Code |

The fixed eight include names, street, city, state, postal code, email and phone. Individually required known fields are a subset explicitly marked as required on the first screen. Radio groups can carry their mandatory marking on a surrounding question, outside the field-level observation. A blank *Country Phone Code* search box can coexist with an existing chip. Its correct selection was not verified. The observer did not count preselected values, infer a specific referral source or answer prior-employment questions.

On the frozen guest runs, the State menu showed **Select One** after the fill. The worker flagged the page change and reported replaced controls. Independent reads verified that the other seven answers persisted. The extension changed 0 observed controls outside the answer key. The browser observed zero new responses, submit attempts or advance attempts during the guarded fill.

The worker median was 1.334 seconds, excluding the employer load and the independent readback waits. Concurrent Chrome jobs and load variation limit comparisons. Times represent one observation per employer. The nearest-rank 95th percentile in the JSON is the sample maximum for this small study.

## Separate diagnostics

[Initial loading failure](guest003.json) and [development pilot](guest003-retry.json) document the first First Financial Bank visit and its retry. The pilot filled 6/8. Its international number failed validation next to a separate country-code control. The frozen adapter used national digits there. This employer informed development. Its later check is a regression result.

[Eight local simulations](controlled-final.json) verified 20/20 expected values, 14/14 protected controls and no submission attempts. They cover reverse-ordered employment records, separate month and year widgets, partially populated dates, education, identity, a login screen and conflicting records. [Four state menu tests](state-final.json) passed with abbreviated, full, duplicate and absent options. These menus did not reproduce the actual employer's first-step behavior. Synthetic results never enter the guest score. [Earlier local checks](dev.json) are retained as development evidence.

## Isolated 0.2.1 Workday follow-up

The [follow-up results](patch-summary.json) cover the same three employers using the original profile, frozen key and two independent readbacks. The isolated build contains the new Workday adapter on top of the 0.2.0 JavaScript. The adapter matches integrated commit `48c4a76`. Other changes in that commit were outside this test. The same employers informed development and were reused to verify the fix, so these observations measure regression performance.

| Guest screen | Personal facts retained | Individually required known | Worker s | Still blank or unverified |
|---|---:|---:|---:|---|
| [First Financial Bank](patch-FW003.json) | 8/8 | 4/4 | 1.984 | Referral source, country phone code |
| [Galderma](patch-FW015.json) | 8/8 | 5/5 | 2.628 | Referral source, phone device type, country phone code |
| [Auto-Owners Insurance](patch-FW025.json) | 8/8 | 8/8 | 1.088 | Referral source, country phone code |

**24/24 known personal facts, 0/3 first screens with all visible required fields verified.** Prior-employment questions remained untouched when present. The worker median was 1.984 seconds, with observed timings affected by concurrent load. The data support no general speedup claim. The browser recorded zero submission attempts, advances, new network responses or changes outside the fixed key. No final review or multi-step completion was tested.

The [empty-menu observation](state-observation.json) revealed an existing selected phone-code chip with its own ARIA listbox. The original adapter treated it as an already-open menu. The patch distinguishes the static list from the new State popup and verifies the button still owns the same popup before clicking its sole matching option. [One diagnostic pilot](patch-pilot.json) verified the change before the three-screen repeat. The new state selection persisted on all three. The extension still warned that seven text inputs per screen had been replaced on redraw. Separate DOM readbacks verified the values. A useful next change would be to verify remounted controls against a unique stable field identity before showing an unnecessary review warning, while preserving manual edits.

All [eight simulated work and education contracts](patch-controlled-final.json) and [four state selection contracts](patch-state-final.json) also passed on the isolated candidate. The simulation results are excluded from the 24 known facts.

All [nine direct browser checks of popup ownership](menu-cases.json) passed. They exercise preselected chips, competing menus, an owner change, missing ownership, a disabled option, a manual edit and cancellation. These checks run locally without employer traffic.

## Integrated 0.2.1 retest

The [integrated record](integrated-summary.json) checks the full extension at 48c4a76. On the same three guest pages, 24/24 known fields and 17/17 required known fields survived both observations. The median worker time was 1.562 seconds. None of the three pages met every mandatory check. The referral source, the unverified preselected phone-country control, and employer-specific decisions remained subject to applicant review. The browser recorded no changes outside the fixed key, no new network responses after sealing, no advancement and no submission.

Keep these data separate from a new-employer accuracy estimate. The isolated Workday change preceded this full-release regression. Verify the three stored pages using `python -B bench/workday/integrated.py`.
