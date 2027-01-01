# Which application system next

**Recommendation: SAP SuccessFactors.** Start with its "create account" screen.

- **Reach.** 97 employers and 374 listings in the pinned index, the most employers of any system Fieldwork does not cover. iCIMS ties (96 and 383), but none of it could be seen from this Mac.
- **A real gap.** The account screen was identical in ids and controls on the two tenants that reached it. Fieldwork fills 0 of its 5 answerable fields, because a password box marks the whole form as out of scope. With the two password boxes removed from the fixture it fills 5 of 5 and leaves both notification boxes alone.
- **Limits.** That is five fields per employer account. The application behind the account was **not seen**, so the larger saving is unmeasured. Before building anything for those pages, someone with a real account needs to record their structure.

## Results

**Every number below comes from synthetic offline copies, not live forms.** "Seen" pages copy the markup of a public screen viewed on 2026-12-29. "Assumed" pages are guesses: the vendor's markup style with one invented list of 29 internship questions. They show how the engine handles that style, and nothing about how often real forms ask these questions.

"Left" means Fieldwork was right not to touch the control. Times are one scan-preview fill call per page (median of three). `0.3.0` is `extension/` at commit `5e8d3c4`, its last change in `engineering/0.3.0` at `635a792`. The runner extracts that commit, so later changes to the folder do not move these numbers; set `FIELDWORK_EXTENSION=<folder>` to try another build.

| System | Employers / listings | Page | Fields | 0.2.4 right / wrong / missed / left | 0.2.4 ms | 0.3.0 right / wrong / missed / left | 0.3.0 ms |
|---|---|---|---|---|---|---|---|
| SAP SuccessFactors | 97 / 374 | create account (seen) | 9 | 0 / 0 / 5 / 4 | 114 | 0 / 0 / 5 / 4 | 5 |
| SAP SuccessFactors | 97 / 374 | application (assumed) | 29 | 18 / 0 / 1 / 10 | 489 | 19 / 0 / 0 / 10 | 397 |
| iCIMS | 96 / 383 | application (assumed) | 29 | 18 / 0 / 1 / 10 | 483 | 19 / 0 / 0 / 10 | 397 |
| UKG Pro Recruiting | 71 / 118 | sign up (seen) | 2 | 0 / 0 / 1 / 1 | 129 | 0 / 0 / 1 / 1 | 2 |
| UKG Pro Recruiting | 71 / 118 | application (assumed) | 29 | 18 / 0 / 1 / 10 | 486 | 19 / 0 / 0 / 10 | 394 |
| Oracle Recruiting Cloud | 60 / 311 | email and terms (seen) | 3 | 1 / 0 / 0 / 2 | 141 | 1 / 0 / 0 / 2 | 132 |
| Oracle Recruiting Cloud | 60 / 311 | application (assumed) | 29 | 16 / 0 / 3 / 10 | 1517 | 14 / 0 / 5 / 10 | 693 |
| ADP | 48 / 93 | Workforce Now guest (seen) | 5 | 3 / 0 / 2 / 0 | 135 | 3 / 0 / 2 / 0 | 136 |
| ADP | 48 / 93 | MyJobs sign-in (seen) | 1 | 1 / 0 / 0 / 0 | 138 | 1 / 0 / 0 / 0 | 132 |
| ADP | 48 / 93 | application (assumed) | 29 | 18 / 0 / 1 / 10 | 486 | 19 / 0 / 0 / 10 | 394 |
| **Seen screens** |  |  | 20 | 5 / 0 / 8 / 7 | 657 | 5 / 0 / 8 / 7 | 407 |
| **Assumed pages** |  |  | 145 | 88 / 0 / 7 / 50 | 3461 | 90 / 0 / 5 / 50 | 2275 |

No wrong answers in either version. Per-field outcomes and times are in [results.json](results.json). The median filled field was last written 197 ms (0.2.4) and 151 ms (0.3.0) after the fill call began.

## Rerun

```bash
PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/browsers" python -B bench/ats/run.py
```

Run it with the repo's virtual environment active. In a worktree, point `PLAYWRIGHT_BROWSERS_PATH` at the main checkout's `.runtime/browsers`. It is offline, prints the table and fails if any field outcome differs from the recorded one. Times vary.

`python -B bench/ats/count.py` recounts the index. It needs the network, or the path to a local copy, and checks the pinned SHA-256. Fixtures and expected answers come from `bench/ats/build.py`, and were committed (`f79db84`) before the first run.

## Engine changes

Line numbers are at `5e8d3c4`.

1. **SuccessFactors account screen** (`engine.js:146`). Offer name, email, retype-email and country on a form that is clearly creating an account: two new-password boxes plus first and last name. Keep passwords and checkboxes manual, and keep sign-in forms as they are now. The rule exists for safety, so it needs its own tests.
2. **SuccessFactors application pages.** Unknown until seen.

Two faults found on the way, useful whichever system comes next. Each was confirmed by changing one id (`run.py` repeats this):

3. **"login" in an id blocks a normal field** (`policy.js:64`). ADP's real mobile box is `login_view_phone`, so it is refused as a protected field.
4. **A number at the end of an id is read as a row number** (`engine.js:257`). An id of `school-20` makes school the 20th record, and degree, major and GPA go unfilled (3 misses in 0.2.4, 5 in 0.3.0). The `school-20` id was my invention; Oracle's real email screen does number its ids this way (`primary-email-0`). With two or more schools in a profile this might pick the wrong one. Not tested.

## Index count

Active, visible listings at SimplifyJobs commit `617d10d9`: 5,827. Ashby, Greenhouse, Lever and Workday account for 3,021. Ranked by distinct employers:

SuccessFactors 97, iCIMS 96, UKG Pro 71, Oracle Recruiting Cloud 60, ADP 48, SmartRecruiters 44, JazzHR 32, BambooHR 30, Paylocity 29, Workable 28, Dayforce 27, Rippling 22. Full list in [counts.json](counts.json).

A system is counted only when the URL names it, so these are lower bounds. 785 listings from 58 employers name none. Many are large employers' own portals.

## What was seen live

A few openings per system, chosen by seeded hash, viewed headlessly. Nothing was typed, no account was created and nothing was submitted. Writes were blocked, with one exception: to reach the SuccessFactors screen, its own Apply button needs two POSTs that carry job and company ids only.

| System | Public screen | Behind it |
|---|---|---|
| SuccessFactors | Create account: email twice, password twice, first, last, country, two ticked notification boxes | Application, not seen |
| UKG Pro | Sign in, or sign up with email and password | Account |
| Oracle | Email, on some tenants a terms box, and a hidden "honeypot" trap field | Emailed or texted verification |
| ADP | Name, email, country code, mobile; or a single email box in a shadow root | Verification |
| iCIMS | Nothing. `*.icims.com` did not resolve here and the custom domains timed out | Not seen |

Fieldwork left Oracle's honeypot and terms box untouched.
