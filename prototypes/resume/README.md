# Résumé import prototype

Reads education and work history from the text positions PDF.js returns. Each field carries a confidence and its source line. Nothing leaves the device.

**Verdict: useful as suggestions the student accepts row by row. Not safe to prefill silently.** On unseen layouts, 6 to 7 of every 10 résumés get at least one wrong value.

## Run

From the repository root:

```bash
PLAYWRIGHT_BROWSERS_PATH=/Users/sulaymanbowles/Projects/fieldwork-autofill/.runtime/browsers /Users/sulaymanbowles/Projects/fieldwork-autofill/.venv/bin/python prototypes/resume/run.py
```

It also runs `check_record.cjs`, which checks the row shape and feeds imported rows to `extension/student.js` (needs `node`). `--diff dev|heldout|fresh` lists the misses. `--keep-pdf DIR` keeps the printed PDFs.

## Scores (December 29, 2026)

Score = (correct − 5 × wrong) / stated fields. 1 is perfect. 0 is the same as importing nothing. "Prefill" means confidence ≥ 0.8.

| Set | When measured | Score | Correct | Blank | Wrong | Precision | Résumés with no wrong value |
|---|---|---|---|---|---|---|---|
| **Held-out, 10** | blind (the task's held-out number) | **0.420** | 209/295 | 76 | 17 | 0.925 | 3/10 |
| **Fresh, 10** | blind, parser frozen at `63fcef3` | **0.371** | 199/267 | 57 | 20 | 0.909 | 4/10 |
| Held-out, 10 | after reading its misses and fixing | 0.868 | 276/295 | 16 | 4 | 0.986 | 7/10 |
| Development, 36 | tuned on | 0.996 | 512/514 | 2 | 0 | 1.000 | 36/36 |

Only the two blind rows predict real use. Fixes for seen layouts did not carry to new ones: the second blind set scored no better than the first.

### Fresh set by field (blind, prefill)

| Field | Stated | Correct | Blank | Wrong | Precision |
|---|---|---|---|---|---|
| Degree | 13 | 12 | 1 | 0 | 1.00 |
| Major | 13 | 12 | 1 | 0 | 1.00 |
| School | 16 | 13 | 2 | 5 | 0.72 |
| Education start | 8 | 4 | 4 | 0 | 1.00 |
| Education end | 14 | 8 | 5 | 2 | 0.80 |
| GPA | 9 | 6 | 3 | 2 | 0.75 |
| GPA scale | 4 | 2 | 2 | 1 | 0.67 |
| Employer | 40 | 30 | 6 | 4 | 0.88 |
| Job title | 40 | 30 | 8 | 2 | 0.94 |
| Location | 38 | 24 | 12 | 2 | 0.92 |
| Work start | 36 | 29 | 7 | 0 | 1.00 |
| Work end | 28 | 22 | 5 | 2 | 0.92 |
| Current role | 8 | 7 | 1 | 0 | 1.00 |

## Known failures

Wrong values (the ones that matter):

- LaTeX-style layout with right-aligned dates: a date ("Aug. 2026", "Present") is read as the employer and the start date as the end date.
- A college, honors program or "High School" line inside an education block becomes a second, false school.
- "University of Nevada, Las Vegas" is cut to "University of Nevada".
- A sidebar layout: a title keeps its trailing "/", a person's surname is read as an employer, a library employer is read as a school.
- Dense comma-separated headers: the job title is swept into the location.
- "Anand Group, University of Wisconsin–Madison" is cut to "Anand Group".
- Bordered tables with wrapped cells can take a location from the next row.

Blanks:

- Places missing from the list (Puerto Rico's "PR" is one) and places with no state or country.
- Coined, letter-spaced sidebar headings can blank the whole sidebar.
- GPA on a 10-point scale, or in a table column with no "GPA" label beside it.
- Year-only and season dates are left blank by design.
- Scanned PDFs (no text layer) return a warning. Role descriptions are not extracted.

Limits of the test:

- All 56 résumés are invented HTML printed by Chromium. No Word, Google Docs or LaTeX producer PDF was tested.
- One author wrote the parser and the development answers. A separate agent wrote both blind sets. Its one-line layout descriptions were visible to the author.
- The held-out set is no longer blind. After the next fix, write a new one.
- Fresh-set misses were read only after its score was recorded. The only later parser change adds `schoolCountry` and `graduationTerm`; all set scores are unchanged.
- The two new fields are checked by `check_record.cjs` only. Neither blind set scores them, so their real-world precision is unknown.

## Wiring it into the extension (for Codex)

Checked against `origin/engineering/0.3.0` at `1f024a2`, which is merged into this branch.

`toProfile` returns the extension's full row shapes: `school schoolCountry degree major startDate endDate graduationTerm gpa gpaScale` and `company jobTitle location startDate endDate current description`. Unknown values are `''`.

- `schoolCountry` comes only from a place written in the education entry, never from the school's name.
- `graduationTerm` is set only when the résumé names a term ("Spring 2028"). `endDate` stays blank then, so `student.js` derives no term answer until the student picks a month.
- `degree` stays as written. `student.js` recognizes common forms only, and otherwise falls back to `degreeLevel`, which import does not set.
- `student.js` treats a row with no dates as possibly current, and acts on the dates it has. A wrong end date can therefore change a screening answer. This is one more reason to make the student accept each row.

1. Copy `parser.js` to `extension/resume_sections.js`, saved as UTF-8. It has no dependencies and no network calls. It sets `globalThis.FWResumeSections`.
2. `panel.html`: load it before `resume.js`.
3. `resume.js`, `extract()`: inside the existing `try`, keep the contact path and add `const sections=FWResumeSections.parse(await FWResumeSections.read(doc));`. Return `{facts:infer(text),sections}`. Keep the current PDF.js options, 12 s timeout and `destroy()`. `read` takes at most 5 pages.
4. `panel.js`, `#pdf` change handler: fill contact facts as now (`facts`). Keep the name and revision staleness check.
5. Do **not** write education or work rows into the editor automatically. Show a review list from `sections.education` and `sections.experience`: each value, its `source.text` and page, and one **Add** button per row. Show `schoolCountry` and `graduationTerm` too. Values under `FWResumeSections.PREFILL` (0.8) start unchecked or visibly marked.
6. **Add** appends through the existing `record(type,row,index)` renderer, sets `dirty`, and leaves saving to the student. Never merge into or overwrite an existing row. `toProfile(sections,threshold)` returns rows already in the profile's shape, latest first; it drops rows with no school or employer, so pass one row at a time if you use it.
7. Escape every value with `esc()`. Résumé text is untrusted.
8. Show `sections.warnings`.
9. Test: add one fixture PDF to the panel test and keep `run.py` as the parser's check.

Next test before any prefill: at least 10 new blind résumés exported from real Word, Google Docs and LaTeX templates, with invented content. Prefill only fields that show no wrong value there.
