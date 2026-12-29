# Academic facts and visible options

The resolver answers narrow academic questions from reviewed profile facts. A degree completion date uses the saved graduation date. A general student flag cannot establish enrollment in a particular program, accreditation, full-time attendance or eligibility. Official conferral dates and compound questions remain for the applicant.

[Resolver checks](checks.json) · [Historical labels](history.json) · [Intermediate browser run](browser.json) · [Source](../../extension/academic.js)

## Historical opportunity

The earlier 0.2.1 study on 127 public forms had 82 missed known facts. Education accounted for 47. Four academic items were on a run without valid observations. The other 43 included 39 mandatory items across 26 forms. The full 43 appeared on 29 forms. Only historical data were used here.

The replay compared a frozen 0.2.4 policy with the same policy plus this resolver. We reconstructed the visible label and control type from the historical inventory. Indexed start and end date prompts used an Education section. Other optional context, original menus and dynamic state were unavailable. A type match means that the classifier produced a compatible profile key. It cannot establish a successful fill.

| Historical group | Fields | Prior type matches | Revised type matches | Revised value candidates | Candidates needing live choices |
| --- | ---: | ---: | ---: | ---: | ---: |
| All observed academic fields | 187 | 174 | 176 | 127 | 102 |
| Originally correct | 144 | 142 | 142 | 93 | 71 |
| Originally missed | 43 | 32 | 34 | 34 | 31 |
| Originally blank | 40 | 29 | 31 | 31 | 30 |
| Graduation or GPA blanks | 17 | 17 | 17 | 17 | 16 |

The resolver continues to use the preexisting record logic for another 49 type matches among the observed fields. Three additional prompts matched a school or enrollment key. One broad discipline checkbox was withheld. No previously matching type was lost among the 144 originally correct fields. Of 546 mandatory review items, 45 labels contained academic terms. None received a value from the academic resolver when tested as a text input.

The main opportunity is **matching choices**. The previous classifier already identified the broad type of every GPA or graduation blank, but 11 were comboboxes, three were radio groups and two were native selects. The replay has no menu contents and supplies no count of recovered answers. The historical profile had an unqualified GPA of 3.8. A user would need to confirm the denominator before any range could be used.

## Matching behavior

* A graduation prompt can ask for a year, month or both. The resolver parses explicit numeric or English month formats and unambiguous intervals. It avoids semester conversion, two-digit years and fabricated calendar days.
* GPA uses the score as entered. A reviewed scale can be a separate GPA scale or part of the score, such as 3.80/4.0. An explicit target scale must agree. Selecting a band requires a known profile denominator plus a compatible displayed scale or matching maximum. Overlaps at the target abstain. No rescaling or rounding is performed.
* School and major options require one matching visible name. A broad degree level cannot identify a particular specialty. Multiple school records require a bound record for row-specific questions. Enrollment needs an explicit profile answer and a straightforward question.
* The helper returns one of the offered option objects. The engine retains responsibility for ownership, rechecking the list, writing once and reading the result back. The indexed Greenhouse adapter remains separate.

## Verification

The [synthetic resolver suite](../../bench/academic/check.cjs) passed 345 assertions, including 138 positive and 207 negative trials. Counts include reverse-order tests and different widget types for the same wording. These are deterministic regressions using invented facts. They are not independent employers.

**The [browser evidence](browser.json) covers intermediate source 56affd5, version 0.3.0.** The fixture used Chromium 151 with one offline extension context, a temporary localhost permission and one in-memory page. It exercised the installed service worker and isolated content scripts. It inspected the DOM and the menu's committed option IDs separately from the worker report.

Ten of 19 questions received expected answers. Seven unsupported or stale questions stayed blank. Two existing or manually edited GPAs stayed intact. The date selector committed May 2028, the GPA picker selected 3.50 or higher, and the number input retained 12025550148 from a formatted international phone number. There were zero observed Submit events and zero clicks on the unrelated list. Undo restored seven unchanged native answers, preserved a later phone edit and left both custom menu selections in place. No employer or production upload was involved.

## Replay

Run the first two commands from the repository root with Node 20 or later and unzip. The optional final command uses Python, Playwright and installed Chromium. It prints a fresh JSON observation and leaves the archived browser evidence intact.

```sh
node bench/academic/check.cjs --verify
node bench/academic/history.cjs --verify
python -B scripts/reap.py python -B bench/academic/browser.py
```

The [prior design review](../../docs/design-evidence.json) informed the treatment of indexed education rows, owned menus and general versus specific degrees. Relevant projects include jaypakdevkr/job-autofill, vesaias/JobNavigator and kledawson/job-autofill. The resolver and fixtures were written for Fieldwork.
