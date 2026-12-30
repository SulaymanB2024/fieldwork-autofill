# Handoff, December 29, 2026 (lead Claude)

**Goal, in Sulayman's words:** "We're going to be testing the browser extension, and having you work on engineering and improvements + R&D", alongside a Codex Cloud agent and other Claudes.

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
- The August 2024 university start date used on the Greenhouse forms is inferred; Sulayman has been asked. Skip submissions that need it until they answer.
- Employers, answers, harness (`form.py`) and open questions: `.private/trial/`.

## Open decisions, all Sulayman's
1. Run submissions in Sulayman's own Chrome, with Sulayman passing any human check and clicking Submit. Recommended.
2. Give the résumé work another 250k tokens for Word, Google Docs and LaTeX résumés.
3. Merge or publish any build. Nobody has approved this.
4. SAP SuccessFactors is the best next system (97 employers), but its form sits behind an account he must create.

## Next test
Fill one prepared form in ordinary Chrome and see whether Sulayman can submit it. Then check Codex's next build with wordings it has not seen, including the attach-then-Review case; earlier fixes twice covered only the words reported.

## How to check a build
- Put the commit in a temporary worktree and activate `.venv` with `PLAYWRIGHT_BROWSERS_PATH=.runtime/browsers` (absolute path).
- Review suite: `.runtime/review-suite/run.py` with `FIELDWORK_EXTENSION=<extension folder>`, run from `tests/review/` of the worktree, IDs split into four parallel parts. `fresh*.py` there hold the unseen wordings.
- `make -k unit`, `make -k evidence`, `tests/{records,power,documents,suggestions,student_forms,panel}.py`, `tests/safety/*.cjs`, `tests/safety/{profile,windows}.py --out FILE`.
- Systems benchmark: `bench/ats/run.py` from the systems branch with `PINNED` set to the build. "Outcomes DIFFER" and exit 1 are expected.

## Rules in force
Codex owns `extension/` and its `engineering/*` branches: send findings with a reproduction, do not edit. Held-out listings, keys and scores stay unopened. No GitHub Actions. Running jobs, timers and claims from this chat: none.
