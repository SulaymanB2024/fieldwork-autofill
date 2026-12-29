# New public application sample, 29 December 2026

The main estimate gives each of **318 previously unseen employer groups** one opening. A second group of **266 additional openings** tests variation within these employers. A separate sample of **60 Workday openings** measures access under the Workday protocol. Every URL was selected before the first public form was visited. An inaccessible URL stays in its original group, with no substitute.

## Population and exclusions

The [pinned SimplifyJobs source](https://github.com/SimplifyJobs/Summer2027-Internships/blob/d46b89e4f17c057e2ae88a3600ce8d2804ddab9c/.github/scripts/listings.json) contained 19,036 records. The active and visible flags retained 5,818. This sample uses the internship repository as a whole. Only 142 primary and 134 repeat openings explicitly list Summer 2027 as a term. Some have unspecified or past terms and a listing can have several terms. The repository's activity flag cannot guarantee a posting is still open. Two of the 644 rows are community contributions in this repository. Both returned 404 before any fill. All other draws carry the source tag Simplify.

| Board | Eligible URLs | Eligible groups on board | Primary | Repeat | Workday access |
| --- | ---: | ---: | ---: | ---: | ---: |
| Greenhouse | 407 | 148 | 148 | 156 | 0 |
| Ashby | 311 | 156 | 155 | 103 | 0 |
| Lever | 55 | 15 | 15 | 7 | 0 |
| Workday | 1,520 | 381 | 0 | 0 | 60 |

1. `sample.py` recognizes a fixed set of direct HTTPS application and posting paths. It removes tracking parameters and uses the standard application path on Lever and Ashby. It deduplicates the resulting URLs.
2. Names, ATS tenants and Simplify company URL slugs are normalized by case folding, accent and punctuation removal, and removal of common corporate suffixes. Identifiers linked by a record belong to one group, including indirect links across all source records, active or inactive. Any link to an employer or tenant in `bench/live/panel.json`, `bench/fresh/sample.json` or `bench/workday/panel.json` excludes that group. The 24 URLs of the earlier live comparison are all represented in the 29-page live panel. Unvisited historical reserves also count for exclusion. The resulting 256 excluded identifiers are in `sources.json`.
3. Every remaining employer group with public forms gets up to four distinct openings, ordered by SHA-256 of a fixed seed and listing ID. This produces waves of 318, 146, 70 and 50 openings. The first is the primary draw. Waves two through four form the repeat group. Within each wave, employers are ranked separately by platform using the same seed with a distinct input and interleaved in platform order. One employer spans public platforms. SG026 and SA203 share a group, leaving 318 distinct primary employers across the three boards.
4. Workday groups already represented in the public draw are excluded. A separate seeded ranking chooses the first 60 remaining Workday groups and one opening per group. This preflight and key do not access those pages.

This method can merge unrelated companies using the same board or name, or miss aliases absent from the source. The primary group covers these recognized, previously unused employers. It does not estimate the whole labor market. The repeat group gives employers with more listings more weight, and its openings are correlated. Keep the primary and repeat rates separate. The small number of unseen Lever employers limits platform comparisons.

## Read-only public access

Before each block was released for fills, a separate observer used headless Chromium 151.0.7922.34, at most two simultaneous tabs, fresh contexts, a 1440 × 1040 viewport, disabled downloads, blocked service workers and WebSockets, and the submission guard in `bench/live/guard.js`. Documents had to be GET requests to recognized HTTPS boards. Image, media and font requests were blocked. The board could load its remaining startup dependencies. The observer supplied no profile to the browser, typed nothing, clicked nothing and attached nothing. No sign-in or form submission was performed. The observer excluded any page that triggered the guard during startup. Startup signals are distinct from attempted activity during a fill.

`preflight-rule.json` fixes the access check and the retry policy. The first visit allowed 36 seconds for DOM readiness, 18 seconds for a visible text or email control and a 1.05 second settling interval. A qualifying page had a successful page response on a recognized host, at least three observed controls, a visible submit action matching a predeclared label and a clean guard. The label list in `preflight.py` includes English and common translations. Unsupported labels may be missed.

Exactly one additional read was allowed for an unconfirmed or errored page with zero observed controls, using 60 seconds, 45 seconds and 2.2 seconds for the same intervals. Only a qualifying second observation can supply the answer key. HTTP failures, sign-in prompts, redirects, closed postings, nonempty unconfirmed forms, guard failures and rate limits get no such retry. The first visit, any retries and the resolved observations are recorded separately. These are access checks. They contain no fill measurements.

The primary draw yielded 310 qualifying first observations. SA087 rendered on its eligible second observation. Of the 318 original draws, 311 qualified after this check. Three Ashby pages returned 404, SG097 redirected, and three Lever pages triggered one blocked submission signal each on load. The observer stopped at each of SL005, SL011 and SL012, retained the outcome and resumed with unrecorded pages. If another page was loading at shutdown, the observer could reload it before recording its first completed observation.

| Group | Draws | Initial | Resolved | Controls | Known | Required known |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primary Greenhouse | 148 | 147 | 147 | 3,268 | 1,683 | 1,290 |
| Primary Ashby | 155 | 151 | 152 | 2,062 | 669 | 518 |
| Primary Lever | 15 | 12 | 12 | 209 | 102 | 49 |
| **Primary total** | **318** | **310** | **311** | **5,539** | **2,454** | **1,857** |
| Repeat Greenhouse | 156 | 153 | 153 | 3,651 | 1,928 | 1,539 |
| Repeat Ashby | 103 | 102 | 102 | 1,674 | 553 | 387 |
| Repeat Lever | 7 | 7 | 7 | 122 | 61 | 31 |
| **Repeat total** | **266** | **262** | **262** | **5,447** | **2,542** | **1,957** |

SA181 returned 404. SG202, SG258 and SG294 redirected, as had the same employer's primary posting. Pairing each repeat draw with its primary gives 261 pairs with both accessible, one with only the repeat accessible and four with neither accessible. SA159 remained a repeat even though its primary SA019 failed. The 573 qualifying pages across both cohorts all had English submit labels. No claim about multilingual performance follows.

## Answer key

The key author worked from the synthetic `bench/fresh/profile.json` and blank inventories. The shared direct-label rules from `bench/fresh/key.py` and the new structured mappings in `key.py` supply defaults. The earlier study's prompt overrides are excluded. New adjudications are recorded by page and control in `cohorts/*.review.json`. Known controls remain in the denominator if a needed choice is absent or the widget is hard to operate. An answer key is evidence of the expected fact. It cannot establish whether the board will accept that answer.

* **Known** covers explicit profile facts and unambiguous combinations. Phone country is distinct from residence. A requested school, degree level, field of study, start or expected graduation date is distinct from a completed credential, planned return to study or permission to work. A direct yes/no question about the current program may be answered from the stated undergraduate enrollment. Class standing, unlisted qualifications and future availability generally need review.
* **Review** covers missing, conditional or ambiguous facts, legal declarations, eligibility, consent, relationships, demographics and preferences. Multiple interchangeable links and compound answers without a unique canonical value also need review. An affirmative confirmation of policy is never inferred from a profile.
* **Essay** covers creative and narrative prompts. **File** covers an attachment surface, even when the underlying file input is visually hidden inside a visible upload control. **Preserve** applies to an already populated input or selection.
* **Required** means a visible or programmatic indicator was detected. `requiredEvidence` distinguishes native, ARIA, fieldset, label and class signals. Greenhouse often exposes both ARIA and labels. Lever uses stars and sometimes native constraints. Ashby can rely on CSS classes, especially for custom controls. Group markers can overstate the requiredness of individual subfields. Unlabeled radio options and conditional controls can understate it. Some evidence conflicts. For example, SA068 calls LinkedIn optional in its label but sets both a native requirement and a required class. The fixed rule counts the observed requirement. No requiredness assertion was verified by submitting a form.

The inventory groups controls when a common wrapper or group name is available. The UID combines type, a cleaned visible label and an ordinal for duplicates. Repeated labels require context. For instance, SA023 uses the same education label for the institution, degree, field and dates. Its degree and study IDs plus month and year choices identify the separate controls. Current-student status makes completed-study end controls conditional. SA120 and SA195 expose only one unlabeled month/year pair next to the current-student checkbox. The key leaves its interpretation for review. SG023 instead has employment dates and a current-role checkbox. SA022's GPA and degree radio controls expose first-option labels, so the key uses the option sets and adjacent prompts. An unlabeled set of dates alone does not establish whether it asks about graduation or availability. SG053 asks about hometown before its state and country controls. The profile supplies current residence only, so the three hometown controls require review. On SA043 the displayed first-name label and a separate last-name control override the generic name ID.

File controls also record `fileKind` and whether a visible manual-entry alternative was detected. The required indicator may apply to the response as a whole when manual entry is offered. The observer did not exercise alternative modes. An attached résumé alone cannot satisfy cover letters, transcripts, combined requests or other files. Option evidence is capped at 12 labels. Person-selector choices are suppressed in published observations. The inventory can split a group into separate options or miss hidden or newly revealed fields. The scope is the initial public form.

For the 578 file prompts marked required, the signal on all 300 Greenhouse prompts was the visible label. All 259 Ashby prompts showed a native requirement plus a class. All 19 Lever prompts showed a class and label, with one also showing a native requirement. Overall, 258 required résumé and 16 required cover letter prompts offered a manual alternative. On 289 of 573 forms at least one required file prompt had no such alternative detected.

The 311 primary inventories contain 5,539 controls. The 2,454 known fields include 1,857 marked required. Of the 471 file prompts, 312 carry required indicators and 136 of these also offer manual entry. At least one file prompt is marked required on 284 pages. On 283 pages this includes a résumé, while SA075 requests a presentation. Ten pages have at least one required control and only known required fields. In the repeat group, 238 of 262 pages have a required file control and eight have entirely known required controls. All of these counts precede filling.

Across both groups, 4,996 of 10,986 controls have known answers, 4,692 require review, 892 are files and 406 are essays. No pre-existing values were observed. Requirements were detected on 3,814 known, 2,319 review, 578 file and 297 essay controls. The detailed breakdown by group and board is in [the access summary](../../results/scale/access-summary.json).

## Timing and evidence

The ordered public sample was split into 19 consecutive blocks of 30 and one block of 14. The first 18 positions of block 11 are primary and its final 12 are repeats. Each block was sealed from blank inventories and reviewed independently of fill outcomes. A sealed block could move to the runner during observation of later blocks. Each `cohorts/*.lock.json` binds the sample, sources, observer, guard, key code, synthetic profile, per-block adjudications, observations and answers. The timestamps and digests provide a consistency trail. They are local records, without independent timestamp attestation. A future run informed by these prompts is a regression study.

## Reproduction

Run from the repository root with Python 3.10 or newer and assertions enabled. The first two commands use only local artifacts. The third also regenerates the draw from the immutable listing file, which may instead be fetched from the pinned public URL by invoking `sample.py` without arguments.

```sh
python -B bench/scale/verify_sample.py
python -B bench/scale/key.py
python -B bench/scale/verify_sample.py --source /path/to/listings.json
```

A new live preflight requires a separate clean evidence directory and a new, outcome-blind draw. Use Playwright Chromium and a dedicated temporary directory for `FIELDWORK_TEMP`. `python -B bench/scale/access.py` starts read-only discovery. A startup guard signal halts the process after recording that page. After inspecting the signal, restarting with the same scratch directory resumes at unrecorded pages. Previously recorded guard failures stay excluded. For each complete block, review blank controls, record only the adjudications for that block, and call `python -B bench/scale/key.py 1 --live-inventory --review /path/to/review.json` with the corresponding block number. Verify new locks with `--rolling`. The final `key.py` invocation checks each frozen block and assembles the union. `python -B bench/scale/access_summary.py` then verifies the union, writes the access summary and binds its inputs in `freeze.json`. Existing outputs must match byte for byte.
