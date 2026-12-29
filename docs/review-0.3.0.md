# Independent review of Fieldwork 0.3.0

Reviewed: `engineering/0.3.0` at `54cd330`, December 29, 2026. Each case loads the real extension in headless Chromium against offline pages with invented people. Nothing in `extension/` was changed.

**20 confirmed findings: 2 critical, 10 high, 7 medium, 1 low.** 30 reproductions cover them, because some findings have several. 23 further attacks failed to break it, and 6 positive controls pass.

## Status on the frozen build, `1eb634b`

`extension/` is identical at `5373b37` and `1eb634b`. 15 of 59 cases still go wrong.

| Finding | Status at `1eb634b` | Checked with |
| --- | --- | --- |
| R01, R02, R03, R14 | Fixed. New layouts also hold, and ordinary forms still fill. | V01, V02, V02b, V03, V14, G32 to G34 |
| R18, R22 | Fixed | R18, R22 |
| R04, R05, R06 | Fixed for the original wording only | R04b, R05b, R06b still go wrong; G31 still fills |
| R07 to R13, R15, R17, R19 to R21 | Open | same ids |

## Run it

```bash
FIELDWORK_EXTENSION=/path/to/extension python tests/review/run.py             # any build: exit 0 once every case is safe
FIELDWORK_EXTENSION=/path/to/1eb634b/extension python tests/review/run.py --confirm   # exit 0: exactly the 15 open cases go wrong
python tests/review/run.py --confirm-original   # on this branch (54cd330): exit 0 if all 30 reproduce
```

Use the project virtual environment and `PLAYWRIGHT_BROWSERS_PATH`. `WRONG` means the unsafe behaviour happened. `HELD` means it did not.

Two tested patches apply cleanly to `1eb634b`, in this order:

1. `tests/review/suggested-fixes.patch` fixes everything still open except R04b.
2. `tests/review/suggested-fix-r04.patch` fixes R04b. It may send some real contact questions to review that fill today, so measure coverage before taking it.

```bash
patch -p1 < tests/review/suggested-fixes.patch
patch -p1 < tests/review/suggested-fix-r04.patch
```

With both applied to a scratch copy, all 59 review cases are safe, all the `tests/*.cjs` unit tests pass, and so do `power.py`, `suggestions.py` and `documents.py` (run with a stand-in PDF). The other project tests were not run.

Line numbers below are for `54cd330`.

## Critical

### R01. A menu showing its answer as text is treated as blank and overwritten
`extension/engine.js:182`, read at `:191`. Also on 0.2.4. Fixed in `60a1718`.

In Material UI and Radix style menus the answer is the text of a `div[role=combobox]`. `comboText` reads only `value` and React Select classes, so it returns an empty string. The scan says "ready" and Canada becomes United States. R01b shows the same happening to a choice the student made after the scan.

Fix: for a combobox that is not an input, read its own text, ignore placeholder wording, and treat any other text as an existing answer.

### R02. One job block mixes facts from different jobs
`extension/engine.js:222`, `:259`. Also on 0.2.4.

`assignRows` treats the nearest `.row`, `[class*=entry]` or `[class*=record]` as a job. Many forms wrap each field in one of these. A single block received the company from job 1, the title from job 2 and the start date from job 3.

Fixed by Codex. Fix proposed here: accept a class-matched box as a record only if it contains fields for at least two different `f.key` values. Otherwise move to the next matching ancestor, then fall back to `f.section`. Explicit `[data-row]`, `[data-index]` and Workday rows stay as they are.

## High

### R03. A past job's Location menu picks the home city and reports another
`extension/engine.js:331`, chosen at `:461-470`, accepted at `:586`. Also on 0.2.4.

The job was in Denver. The page got "Boston, MA" while the panel said "Filled: Denver, CO".

Fixed by Codex. Fix proposed here: at `:331` set `f.geo` only when `!f.record`. At `:586` accept `f.chosen` only if it also matches `f.value`.

### R04. Birthplace, preference and other people's questions get the student's facts
`extension/policy.js:122-128` and `:143-147`. Also on 0.2.4.

Nine of nine were filled: city of birth, state of birth, city you want to work in, city you are most excited about, professor email, landlord phone, mother's last name, how to pronounce your first name, and state license number.

Codex fixed these nine with a list of words to refuse. **R04b** shows the limit of a list: dentist, therapist, neighbor, accountant and coach contacts, plus "City where you were born", "Dream city", "Ideal city" and "City of your dream job", all still fill (9 of 9).

Fix (second patch): turn the rule round. An email, phone or city label fills only if every word in it is on a short list of ordinary words such as "your", "current" or "mobile". Anything else goes to review. All 16 ordinary questions in G31 still fill.

### R05. Phone and Email in a work history section get the student's own
`extension/engine.js:213`. Also on 0.2.4.

These keys are excluded from job rows, so they fall through to the profile. The employer is then recorded with the student's phone.

Codex fixed phone and email. **R05b:** a "Name" box in the same section still gets the student's name.

Fix (first patch): leave name fields blank under work history headings.

### R06. "Previous job" receives the current job
`extension/engine.js:58`, `:213`, `:260`. Also on 0.2.4.

Both "Previous job" and "Previous employment" received the current employer.

Codex fixed those headings. **R06b:** "Prior position", "Second most recent job" and "Job before your current one" still get the current employer.

Fix (first patch): recognise these headings at `engine.js:61` of `5373b37`, count them as past, and never fall back to the current job under them.

### R07. A degree that ended still answers "current student"
`extension/academic.js:172-173`. Also on 0.2.4.

If the student box stays ticked after graduation, "Are you a current student?" gets Yes and "What university do you currently attend?" gets the old school. "Are you currently a student?" correctly stays blank, because the new rules in `student.js` check dates and this path does not.

Fix (first patch): if every education record ended before this month, leave current-study questions blank.

### R08. A current certificate is reported as a bachelor's degree
`extension/student.js:46-48`. New in 0.3.0.

A record such as "Certificate in Data Science" has no recognised level, so the rule falls back to the profile's general degree level. "Are you currently pursuing a bachelor's degree?" becomes Yes.

Fix (first patch): `const degree=named||(clean(r.degree)?'':primary)`.

### R10, R11. A learned answer crosses employers
`extension/engine.js:200-205`. Also on 0.2.4.

`scope()` ignores the query string. Greenhouse embeds (`/embed/job_app?for=alpha`) and ADP (`?cid=alpha`) name the employer only there. After two confirmations at one employer, Fill wrote the answer at another. This is one cause with two reproductions.

Fix (first patch): add known tenant parameters to the scope. Any other site that names the employer in an unlisted parameter still shares a scope.

### R12. Switching profiles keeps the previous person's PDF
`extension/panel.js:90-92`. New in 0.3.0.

Saving a different name and email clears learned answers but not the résumé. "Fill and attach" then puts the previous person's PDF beside the new name. The panel shows the file name, but the site can receive the file immediately.

Fix (first patch): ask whether to keep the PDF, and remove it if not.

### R13. "Fill and attach" replaces a résumé already uploaded
`extension/engine.js:79`. New in 0.3.0.

Many upload boxes clear the input and show the file name with a visible "Remove" button. Only `aria-label` and `data-testid` are checked, so the field looks empty. A résumé tailored for this job was followed by the saved one.

Fix (first patch): also treat visible Remove, Delete, Replace, Change or Clear buttons, or a visible document file name, as an existing upload.

### R19. Typing during a fill is lost or lands in another field
`extension/engine.js:489`, and the same focus call in text writes. Also on 0.2.4.

Each write moves focus and then drops it. While a student typed an essay, "I l" stayed, one letter went into Country and the rest vanished.

Fix (first patch): on the first real key press during a fill, return focus to the student's field and stop the fill. The full sentence then survives.

## Medium

| ID | What happens | Where | Fix (first patch) |
| --- | --- | --- | --- |
| R09 | "What year did you graduate?" gets a future year when the student box is unset. Also on 0.2.4. | `academic.js:184` | Answer past questions only with a date before this month. |
| R15 | A second window's panel fills an old profile after it was corrected elsewhere. Also on 0.2.4. | `panel.js:377-381` | Listen to `storage.onChanged`, reload and require a new scan. |
| R17 | Switching tabs mid-fill removes Stop while the fill carries on. Also on 0.2.4. | `panel.js:372-376` | Cancel the old tab's fill when the tab changes. |
| R18 | After the student edits a field, answering another question makes the panel show the old value as Filled. Also on 0.2.4. Fixed by Codex. | `panel.js:281-285` | Do not carry "Filled" over for fields the student edited. |
| R20 | A menu that reorders on press selects nothing but keeps the search text. A rescan calls it "Kept". Also on 0.2.4. | `engine.js:528`, `:548` | If the menu is still open and only the search text shows, clear it. |
| R21 | Stop during a Workday year leaves "20". Also on 0.2.4. | `workday.js:165-178` | Write each date part whole. Stop applies before the next field. |
| R22 | With no jobs in the profile, a job block's City and Location get the home city. Also on 0.2.4. Fixed by Codex. | `engine.js:280` | Leave place fields blank in job sections without a job record. |

## Low

**R14.** Radio buttons that share one value are verified by value, so the page can end on No while the panel says Yes. `extension/engine.js:589`. Also on 0.2.4. Fixed in `60a1718`: compare the selected control itself.

## What held

- **Learned answers:** no crossing between Greenhouse employers named in the path, or between origins. Reuse within one employer works.
- **Stop:** a slow open menu, before the PDF step, and an idle Stop that must not cancel the next fill.
- **PDF:** never attached by plain Fill, and not attached if the saved file changed after the scan.
- **Menus:** constant reordering while open, and an option relabelled just before the click.
- **Academic:** two current records, a different major or level, conflicting profile and record, shared range boundaries, high school and parent schools, `student = No`, and a degree in progress asked about as completed.
- **Ordinary questions:** 16 common contact and location questions still fill.
- **Edits:** a field edited during the fill, and a field typed in and then cleared.
- **Wrong page:** a reused input with a new question, a move to another job mid-fill, a reloaded page, Fill pressed right after switching tabs, and a submit triggered by filling.

## Unconfirmed

These come from reading the code. None was reproduced.

- R03 may also affect the Greenhouse, Lever and Ashby location pickers in job rows, since `FWGeo.pick` uses the same `f.geo`.
- R13 may also affect drag-and-drop upload boxes that `fileOwner` does not recognise. The patches do not cover those.
- After "Forget", a second window may write its old learned answers back. R15's fix covers this path too.

## Limits

- All pages are synthetic. They copy known patterns, but no live employer site was tested, so these results do not say how often each bug occurs.
- "New in 0.3.0" means the case held on `main` (0.2.4). For R12 and R13 the saved-PDF action did not exist there.
