# Workday access and first-step study

Use the sign-in screen and current progress step to distinguish different Workday experiences. Some employers expose **My Information** before requiring an account. Others require **Create Account/Sign In** at step one. Nothing in this study logs into an account, registers an applicant, hands over a résumé or advances to another step.

## Sampling and coverage

`panel.json` is the Workday stratum of [the fixed internship sample](../fresh/sample.json). The employer rank and posting identity come from the same seed. FW001–FW020 are the primary employers. FW021–FW040 are diagnostic reserves. Preserve both groups, including accounts, unavailable postings and unattributed load failures. The two groups are never pooled as though all 40 provided fillable forms.

`discover.py` opens the standard public job application method **Apply Manually** on the original employer's Workday host. Only the public application method or a displayed guest option can be selected before inspecting the first step. It counts a guest form only on visible identity controls. A current step labeled **My Information** while controls are still loading is insufficient. An isolated Chromium browser context, browser-level form submission guard and public control labels are used for each visit. The inspection does not type any values. Renders that did not settle have separate attempt records in `results/workday/*.jsonl`. The first successful classification is retained. Repeated loads do not count as additional employers. Some batches were stopped and resumed at lower concurrency to avoid contention with the paired main study.

## Scoring

The [guest scorer](guest.py), applicant profile and roster were hashed in `guest.sha256` before reading results. All guest forms use the same fixed eight checks. They cover first and last name, street, city, state, ZIP, email and phone. A missing question remains in the denominator even if a particular employer omits it. A US national phone number or the same number with the country prefix is acceptable if the website marks it valid. A default country or a country code already present does not earn fill credit. The *Country Phone Code* text box can be a search input for a preselected chip and is excluded from those eight checks. All other controls are monitored for changes. Generated error messages can add controls to the inventory, so inspect raw observations alongside the change list.

The extension runs as an unpacked installation with only the active Workday origin preapproved in a disposable test copy. The code is copied unchanged. The site initially loads online. Before profile data is passed to the worker, the runner puts Chromium offline, blocks every subsequent request, disables WebSockets and page service workers, blocks navigation and application controls, and checks the network and submission guards. It then calls the actual extension entrypoint and reads field state twice in page context, after blur at 450 ms and 1.3 seconds later. A correct answer must be stable and valid at both reads. Timing begins at the worker invocation, excluding startup and the employer page load. Run timings reflect concurrent browser demand. No pre-submit save is attempted. An error that occurs before profile entry is preserved. Retry attempts count once per URL and never replace a successfully started fill.

Use the [summary](../../results/workday/summary.json) and the raw `release-FW*.json` observations to inspect required fields. A blank or invalid required control stays pending. Search widgets whose committed text cannot be observed can also remain pending. `allVisibleRequiredVerified` is a conservative visible-control check. **No full Workday application was attempted.** Completing or saving an earlier step can transmit information. The first screen cannot establish the completion rate for a final review page. To measure that, use an authorized Workday test tenant with controlled draft persistence and a separately scored inventory at every step.

## Engineering evidence

The Workday adapter takes two cues from the [public implementation study](https://github.com/nusyislam/application-autofill/blob/8c22a6459c667d376bfcf4134072803acfe6632b/adapters/workday.js#L96-L132). Treat a month and year as separate inputs tied to the same employment or education record. Independently check the stored value, accessible value and displayed segment before reporting a successful write. The new code also preserves existing segments on a mismatch and avoids deleting a month while entering a year. A named row wrapper takes precedence over a nested date group when selecting the profile record. The Workday phone adapter populates national digits when the site already separates the calling-code control. It leaves selection of the country code to the applicant. The state adapter checks that the opened menu belongs to the control, rejects duplicate or unstable choices, and requires visible readback.

`controlled.py` simulates candidate forms with delayed checks, paired records, reversed employers, separate month and year segments, partially populated dates, out-of-scope fields and an account prompt. `state_test.py` exercises abbreviation, full name, duplicates and absent states, including the national number and preserved calling-code search box. These synthetic forms intercept the Workday-shaped URL locally with Chromium offline. They make no production requests and are scored separately from real guest forms.

## Running the checks

Run these from the repository root with the project Playwright environment. Existing evidence files are preserved. Use a separate checkout and new output names for retests.

```sh
python -B bench/workday/verify.py
python -B bench/workday/controlled.py rerun-controlled
python -B bench/workday/state_test.py rerun-state
WORKDAY_WAIT_SECONDS=75 python -B bench/workday/discover.py recheck --start 0 --limit 40 --jobs 1
WORKDAY_GUEST_ONLY=1 python -B bench/workday/guest.py FW003 rerun-FW003
```

The verifier checks source hashes for the frozen builds and recomputes the numeric outcomes. Change the release key and freeze a distinct cohort before scoring new functionality. Avoid overwriting the original evidence when postings close. The real runner cannot work on account-gated forms, and it intentionally stops with no application-side navigation.

## Follow-up on the same guest forms

Each follow-up uses the original eight-answer lock. `release.json` records JavaScript digests for the baseline commit. `patch.json` records the isolated 0.2.1 Workday candidate. Only `workday.js` differs. These digests let the observations be re-scored even as the main extension continues to change. They describe the exact candidate tested here, including any differences from later integrated builds. The raw observations remain separate and no trial is promoted into the initial study.

A public guest form exposed a permanently selected phone-code chip as `role=listbox` with `data-automation-id="selectedItemList"`. The adapter had assumed the presence of any listbox meant the applicant was already interacting with a menu. In a separate diagnostic, the empty State button opened its own listbox. It exposed a stable ID in `aria-controls`, and the selected-item chip remained on the page. The [diagnostic observations](../../results/workday/state-observation.json) retain the button, listbox and option records from this visit. No candidate data was entered during it.

The candidate excludes these static chip lists from the popup count. It also requires a single owner-linked popup, a unique enabled match with the expected parent listbox, a stable target through a short redraw interval and successful final readback. It preserves edits and avoids selecting an unrelated menu. `menu_cases.py` tests both the observed chip and misleading menus in a separate browser-only adapter harness. It makes no production requests. The first three commands below read archived observations. The last launches the local UI tests against the current adapter and policy files.

```sh
python -B bench/workday/verify.py
python -B bench/workday/compare_patch.py
python -B bench/workday/menu_cases.py
python -B bench/workday/menu_cases.py --run
```
