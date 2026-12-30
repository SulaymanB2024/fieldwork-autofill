# Handoff, December 30, 2026 (lead Claude)

## STOPPED December 30, 2026, 3:20 PM
Sulayman: "Commit all to git then stop". Start no trials, fixes or submissions until they say so.

**Newest work:** `claude/fw-lab-53c8d4`, commit `6fae08f` (version 0.4.0, unfinished), pushed. Not merged or published. The chat building it was interrupted. By commit, against the six priorities below:
- Persona `5b9adcd`; answers `d308e20`, `328bbd0`; speed `0e907e0`; cover letter `e4916c9`; popup `6fae08f`. No commit names the redesign.
- **Checked at the stop:** all 12 `tests/*.cjs`, `tests/popup.py` and `tests/misses.py` pass.
- **Not checked:** the 59-case review suite, the other browser tests, live sites, seconds saved, and the 18 wrong and 13 "should be left" answers.
- `6fae08f` makes the extension run by itself on 17 job-site patterns (new `host_permissions`). Review that before merging.

**Next test on resuming:** the review suite on `6fae08f` (must stay 0 wrong), then Brex in the test browser.
**Only on this Mac:** `.private/` and `.runtime/lab` (sampled forms, labels, scratch scripts).

## Earlier handoff, December 30, 2026 (second lead chat recycled at its limit)
**Goal, in Sulayman's words:** "You need to be testing and sampling more stuff on the real world, logging ample telemetry so you can keep continuously improving." "Just ask the student once... auto-declare no and then allow the student to check it at the end." "Stop hedging. Take bets. Actually, make a good product."

**Branch:** `claude/fw-lab-53c8d4`, commit `c78c43f`, pushed. Worktree `.claude/worktrees/fw-lab-53c8d4`. Not merged or published. Helpers' notes: `~/Library/Application Support/Claude/side-session-notes/local_a733f1a0-f40a-468d-9642-3db27fe587b7`.

**Done, with proof**
- Sample: 9,366 questions from 505 real forms (324 `tune`, 181 `unseen`), rebuilt as local pages. 420 `unseen` questions labelled blind before scoring, in `.runtime/lab/gold`. Do not rerun `gold.py`; it replaces them.
- New `extension/facts.js` answers school, graduation, degree, GPA, home and similar questions from saved facts. Unseen score, `e664728` to `c78c43f`: right 169 to 190, missed 86 to 64, wrong 15 to 18, answered but should be left 8 to 13. Coverage 62.6% to 69.9%; precision 88.0% to 86.0%.
- Live forms, made-up student, sending blocked: School fills on Affirm, Airbnb, Coinbase and Databricks. Left for the student: Databricks 25 to 8, Affirm 6 to 3, Abridge 6 to 3.
- On `c78c43f`: `check.sh` 60 of 60, review 59 cases with 0 wrong, panel, misses and choices_ui pass.

**Uncertain**
- Nobody has checked the 18 wrong and 13 "should be left" answers. Some may be label or scoring mistakes.
- records and documents passed just before a one-line guard in `selectedText()`. power, suggestions, student_forms, academic_context, drafts and guided passed on earlier code. Rerun these eight. `reader` and `study_browser` need files this checkout lacks. `verify_release.py` not checked separately.
- Browser tests time out when the Mac is very busy (load over 100); rerun two at a time before suspecting the code.
- Scan speed was only measured with other jobs running (median 65 to 126 ms).

**Next, in order: Sulayman's new priorities (December 30) come first.** Full wording: `~/Library/Application Support/Claude/side-session-notes/local_a733f1a0-f40a-468d-9642-3db27fe587b7/priorities-from-sulayman.md`. "Whenever there's a decision, tell me."
1. **Persona:** `load_person` in `tools/lab/open.py` returns early once a résumé is saved. Always load a complete made-up profile: usual answers confirmed, identity set, fake website and GitHub. Never invent links for real students.
2. **Answers (`extension/bank.js`):** source is Internships.com, else the job board or "Other" option with Internships.com in the follow-up; never another named site. Referral is No, with one ask-once "Do you know someone who works there?". Work permission for a "stated location" uses the job's place; none given means the student's own country, listed in "Check these"; a foreign or unrecognised place goes to the student. Then judge the 18 wrong and 13 "should be left" answers blind and fix real mistakes from `tune` rows.
3. **Popup:** appears by itself on known job systems only (Sulayman chose "Known job sites"); toolbar button elsewhere. One card, one button that fills everything with the résumé, progress, a short check list. Dismissible, shadow root, never over the site's submit button.
4. **Redesign** popup and side panel together: `sully-design`, three logged references, 390/1440 before/after.
5. **Speed:** measure Brex and two others first, then one Sonnet helper as the only writer of `extension/engine.js`. Seconds before and after, review suite still 0 wrong.
6. **Cover letter:** drafted on the device from real facts only, quick edit, PDF, attached. No server or paid AI.
**Done means:** Brex opens with the popup unprompted, one press fills it with résumé and cover letter, seconds and pictures before/after, all checks pass, new recording sent to Sulayman. Status: see the stop note above.

**Paused until then**
- Leftover misses: Databricks "What is your graduation date?" ("New or changed question": `signature()` or `before` differs between scan and fill), its degree-programme menu and checkbox groups; Airbnb French fluency "None"; Ashby radios that show an option as the question; résumé boxes in embedded frames (not looked at).
- Compare rules, a small model or embeddings trained on `tune`, and an answer bank on `unseen`; build in the winner. Then a local decision log and dashboard. Then about five Workday sign-up pages in `open.sh --real` for one sitting; Sulayman does passwords, terms and codes.

**Tools:** `tools/lab/replay.py tune|unseen --tag NAME` (about 15 s when the Mac is quiet), `score.py TAG...`. In `.runtime/lab/scratch`: `ready.py NEW OLD WIDTH` (changed `tune` answers), `miss.py`, `bt.sh NAMES` (browser tests) and `one.sh TAG URL` (live form); the last two still call helpers and folders in `/tmp`. Python: `.venv/bin/python`.

**Limits:** never guess an answer; identity is asked, never assumed. Read only `tune` rows; `unseen` is for scoring. Never touch passwords, human checks or codes. Never type an application in by hand. Rippling returned 403: leave it. No GitHub Actions. Three helpers were used; the speed engineer Sulayman asked for may be a fourth (global cap five). The job's budget was 300k tokens; what is left was not measured.
**Open decision, Sulayman's:** merge and publish. **Running:** the visible demo browser only, reloaded on `c78c43f`. No timers or mail role.

**Goal, in Sulayman's words:** "We're going to be testing the browser extension, and having you work on engineering and improvements + R&D". Later: **"Codex is off, it's only you"**, so Claude now owns fixes to `extension/`.

## Resumed December 30, 2026
The pause below is over. Sulayman wants real-world sampling, Workday, telemetry, new approaches and a test browser they can watch. The new lead chat owns all of it.

## Paused December 29, 2026 (over)
Sulayman: "Push all changes to git, and pause this project". Do not start trials, fixes or submissions until they say to resume. This replaces "Always be running trials" for now.

**Start here on resuming:** branch `claude/fw-autofill-misses-97ec5b`, commit `1cd04fc`, based on 0.3.3 (`0ea8deb`). It is the best version so far: not merged, not published, no version bump or ZIP.
- Its chat reported 14 of 14 in `tests/misses.py`, 59 review cases with 0 wrong, and every other check passing except `verify_release.py`, which needs a new frozen archive.
- On the ten real forms, the commit before it (`0b78816`) got 75 right, 0 wrong, 88 blank.
- **Not checked:** `1cd04fc` on real forms. It should fill the one Greenhouse School menu `0b78816` missed.
- **First step:** rerun that form, then the ten, with `tools/trial/`. Then follow "Next test" below, using this branch.

**Do not use:** 0.3.3 puts the applicant's job title into other questions, such as a manager's or spouse's title. `claude/fix-0.3.3` fills their details under a manager heading. `main` is still 0.2.4 with six serious bugs. Whether 0.3.1 shares the job title fault was not checked.

**Only on this Mac:** `.private/` (relay keys, Sulayman's profile, résumé and real answers), kept out of git on purpose. The relay Worker is still deployed on Cloudflare, idle.

## Before the pause
- **Do not merge `claude/fix-0.3.3`:** under a "Your manager's details" heading it answers full employer and country questions with the applicant's own. Found by another Claude and confirmed. Its patch (`claude/fw-autofill-misses-97ec5b`, `0b78816`) does not, and scored 75 / 0 / 88 on the ten forms; it still misses one Greenhouse School menu.
- **Fix branch:** `claude/fix-0.3.3`, commit `3ac1656`, pushed. Based on 0.3.3 (`0ea8deb`). Not merged, not published, version number not bumped, no ZIP. Worktree `.runtime/fix`; built copy `.runtime/fieldwork-fix`.
- Fixes: Greenhouse education menus fill again; an unanswered dropdown stays in Review after attach; plain employer, title, country and city/state questions fill.
- **Proof:** `make -k unit` exit 0; records, power, documents, suggestions, student_forms, panel, academic_context, choices_ui and safety checks pass; review suite 59 cases, 0 wrong; `tests/menu_review.py` passes, and each half fails without its fix.

| Made-up profile, fill-only, nothing sent | 0.3.1 right / wrong / blank | 0.3.3 | fix |
|---|---|---|---|
| Same ten real forms | 72 / 0 / 90 | 68 / 0 / 94 | 75 / 0 / 87 |
| Five forms not seen before (3 Greenhouse, 2 Ashby) | 51 / 0 / 67 | not all run | 49 / 0 / 69 |

## Uncertain
- On two new forms the fix leaves blank a field 0.3.1 filled (SoFi home zip code, Affirm state/province). 0.3.3 also leaves both blank ("Check ... address"), so it is 0.3.3 caution, not these changes.
- One run of one Greenhouse form filled nothing while twelve browsers were running; alone it filled 11. Treat as load until seen again.
- `make -k evidence` and the systems benchmark were not run on the fix.
- No real application has been confirmed as submitted.

## Next test
The bare-prompt skip is in `1cd04fc`. Rerun the forms, decide on the two address blanks, then bump the version, build the ZIP and run `make -k evidence` and `bench/ats/run.py` before any merge.

## Open decisions, all Sulayman's
1. Merge or publish the fix. Nobody has approved this.
2. Run submissions in Sulayman's own Chrome, with Sulayman passing any human check and clicking Submit. Recommended.
3. Give the résumé work another 250k tokens for Word, Google Docs and LaTeX résumés.
4. SAP SuccessFactors is the best next system (97 employers), but its form sits behind an account Sulayman must create.

Running jobs, timers, relay watch and claims: none. No successor chat was started.

---

# Earlier record from the same day

## Done, with proof
- **Live mailbox** with Codex: `tools/relay/` (README there), https://fieldwork-relay.sulayman-bowles.workers.dev. Last message read: see `relay.py read --after 38`. Keys are in `.private/`; never print them.
- **0.3.1 checked** at `dbc073c`, `versions/0.3.1.zip`, SHA-256 `77010dc82e1e849b7ae1cdde1cfcb92a8b87c666a4d57f9160b05ba703c1d8b7`. The ZIP equals the source. 59 of 59 review cases safe; every suite listed under "How to check a build" passes; application-system benchmark 0 wrong.
- **Trial copy** of that build: `.runtime/fieldwork-0.3.1` (gitignored).
- Three finished Claude branches, pushed and not merged: `claude/fw-review-030-6bfa85` (review), `claude/fw-ats-coverage-e9ca00` (systems), `claude/fw-resume-import-b8d552` (résumé import, not good enough to ship). Their worktrees are in `.claude/worktrees/`.

## Uncertain or wrong
- 0.3.1 puts the current employer under "Penultimate employer". Codex has it for the next version.
- Real forms tried: two, neither submitted. Other results come from synthetic or recorded pages.
- `main` is still 0.2.4 and has all six serious review bugs (R01 to R06). Do not use it on real applications.
- Unconfirmed: location pickers in job rows, drag-and-drop uploads, a second window writing back old memory.
- `git fetch` over SSH warned that the key agent failed to sign. Not diagnosed.

## Trial on real forms (December 29)
- Sulayman asked in chat for submissions without asking first ("Submit without asking"). Limits kept: no new accounts, CAPTCHAs or verification codes, ID numbers, signatures or terms acknowledgements; no guessed facts.
- **Submissions: 0 confirmed.** Every system tried stopped at a human check; do not work around them.

| System | Real forms tried | Extension, real profile (right / wrong) | What blocked Submit |
|---|---|---|---|
| Greenhouse | 2 | 28 / 0 (21 blank) | HTTP 428 and an emailed code |
| Lever | 1 | 8 / 0 | hCaptcha picture challenge |
| Ashby | 1 | 5 / 0 | picture CAPTCHA |

- **Fill-only, 10 real forms, made-up profile, never sent** (non-GET requests aborted after load): 72 right, 0 wrong, 90 blank.

| System | Forms | Right | Wrong | Blank |
|---|---|---|---|---|
| Greenhouse | 4 | 34 | 0 | 56 |
| Lever | 3 | 24 | 0 | 15 |
| Ashby | 3 | 14 | 0 | 19 |

- "Blank" includes essays, demographic and other questions the profile cannot answer. The send block also stops Greenhouse résumé uploads and Ashby location lookups, so those blanks say nothing about the extension. Workable and BambooHR listings returned 403 from this Mac and were not tried.
- New findings, sent to Codex with synthetic reproductions (relay 43): after "Attach to this page" an empty required dropdown leaves Review; employer, city-and-state and country-of-residence wordings are left blank although the profile has them.
- Sulayman has since confirmed the university start date used on the Greenhouse forms (relayed by the previous lead), so it no longer blocks a submission.
- Employers, answers, harness (`form.py`) and open questions: `.private/trial/`.

## 0.3.1 against 0.3.3 on the same ten forms (December 29)
0.3.3 is commit `0ea8deb` on `engineering/student-time`; `versions/0.3.3.zip` (SHA-256 `175bf7ce...ff88c0b`) equals its `extension/`. Review suite: 59 cases, 0 wrong. Same made-up profile and send block; all ten listings were still open; nothing was sent.

| Form | 0.3.1 right / wrong / blank | 0.3.3 right / wrong / blank | Blank although the profile has it (0.3.1, 0.3.3) |
|---|---|---|---|
| Greenhouse 1 | 8 / 0 / 20 | 6 / 0 / 22 | 8, 10 |
| Greenhouse 2 | 7 / 0 / 8 | 7 / 0 / 8 | 0, 0 |
| Greenhouse 3 | 11 / 0 / 12 | 9 / 0 / 14 | 0, 2 |
| Greenhouse 4 | 8 / 0 / 16 | 8 / 0 / 16 | 1, 1 |
| Lever 1 | 8 / 0 / 7 | 8 / 0 / 7 | 1, 1 |
| Lever 2 | 7 / 0 / 4 | 7 / 0 / 4 | 0, 0 |
| Lever 3 | 9 / 0 / 4 | 9 / 0 / 4 | 0, 0 |
| Ashby 1 | 5 / 0 / 10 | 5 / 0 / 10 | 0, 0 |
| Ashby 2 | 5 / 0 / 3 | 5 / 0 / 3 | 0, 0 |
| Ashby 3 | 4 / 0 / 6 | 4 / 0 / 6 | 0, 0 |
| **Total** | **72 / 0 / 90** | **68 / 0 / 94** | **10, 14** |

- The rest of the blanks: 76 the profile cannot answer (essays, demographics, authorization, preferences), 4 the send block makes untestable (2 résumé uploads, 2 Ashby location lookups).
- **0.3.3 regression:** Greenhouse School, Degree and Discipline no longer fill when `aria-describedby` names an element that is not on the page. Reproduced synthetically; adding the empty element restores the fill.
- **Still in 0.3.3:** on the synthetic page an empty required dropdown leaves Review after "Attach to this page". On the real forms School stayed in Review only because 0.3.3 no longer tries that menu.
- New wordings: 10 that must stay blank did, on both. Of 6 ordinary ones, both filled 2.
- Both findings are with Codex (relay 47 or later).

## How to check a build
- Put the commit in a temporary worktree and activate `.venv` with `PLAYWRIGHT_BROWSERS_PATH=.runtime/browsers` (absolute path).
- Review suite: `.runtime/review-suite/run.py` with `FIELDWORK_EXTENSION=<extension folder>`, run from `tests/review/` of the worktree, IDs split into four parallel parts. `fresh*.py` there hold the unseen wordings.
- `make -k unit`, `make -k evidence`, `tests/{records,power,documents,suggestions,student_forms,panel}.py`, `tests/safety/*.cjs`, `tests/safety/{profile,windows}.py --out FILE`.
- Systems benchmark: `bench/ats/run.py` from the systems branch with `PINNED` set to the build. "Outcomes DIFFER" and exit 1 are expected.

## Rules in force
Held-out listings, keys and scores stay unopened. No GitHub Actions. Never submit a made-up application.
