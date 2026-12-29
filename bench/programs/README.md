# Choose one saved program for an education section

**Give students who keep two schools one explicit choice per ambiguous section.** Show each school, degree, major, dates and exact answers. Clicking a program stages those answers in the preview. The student can change the selection or clear it before the ordinary Fill action. Forget the choice on every new scan. No extra learning feature is warranted here.

An applicant who transferred may need the earlier program on one form and the current one on another. “School”, “Degree” and “Field of study” can be identical on both. The existing academic resolver asks the student to choose a record, while the panel currently displays the reason with no way to make that choice. The existing learner targets unknown fields. Repeating the wording provides no evidence about which program the student means.

## Conditional action estimate

Run `node test.cjs` and `node study.cjs` from this directory. The fixture imports the neighboring policy, student and academic source. It calls those resolvers directly. All records, form groups and targets are invented. No pages or student timings were measured.

Eight synthetic applications include two without education prompts, two indexed forms asking for both programs, two groups of explicitly current facts and two generic groups. The latter two require different student choices. Four sections leave 12 of 26 education controls unresolved with both programs saved. The count includes eight ordinary Fill clicks for shared profile facts. A prepared text entry costs focus plus insertion, a native menu costs open plus select, and each section choice costs one click.

| Path | Gestures |
| --- | ---: |
| Current panel with both programs | 32 |
| Save only the current program | 28 |
| Hypothetical free match for every provably current group | 22 |
| Separate one-click answer for each unresolved fact | 20 |
| One explicit choice per section | 12 |
| Free current matches plus explicit generic choices | 10 |

The one-program workaround gets free detection of three wrong previews. The student supplies those answers first so Fill respects them. If the prior program is never needed in this fixture, one saved program wins 8 to 11. If every manual field costs one gesture, the two-program comparison becomes 20 to 12. Requiring an extra review click per group makes the proposed path cost 16. A changed selection before Fill adds one click. A successful native Undo, reselection and refill after a mistake add three clicks. Undo can affect other native fields and cannot retract website autosaves.

The useful estimate is per affected section. For two to four blank fields, the choice avoids three to seven gestures against two actions per manual field, or one to three against one each. The historical selector counts do not establish how often a student has multiple programs or an eligible section. Setup, scrolling, reading, browser autofill and site delays are outside this model.

## Implementation boundary

Start with one fully observed, unnumbered education fieldset containing two to four blank required native controls. Require School plus unique Major, Degree or explicitly scaled GPA. Offer only programs for which every value and exact available menu choice checks out. Explicitly current groups require an unambiguous current program and consistent enrollment. Skip mixed time frames, dates, declarations, existing edits, other people, partial records and dynamic controls. Leave numbered rows and all ordinary matches alone.

The experiment expects trusted adapter metadata. In the engine, stage against the reviewed document, fieldset, field identities, ordered options, scan and saved profile. Refresh the bound preview on selection because the engine signature includes the row. Keep any binding inside the selected academic resolvers. Changing the global profile or marking the entire section numbered would affect unrelated fields. Recheck ownership, label and signature after focus even for plain text. Clear on a stale scan, edit, navigation, profile change, timeout or use. Keep ordinary delayed readback and native Undo. The prototype returns authorized values without operating a browser.

## Check against real application structures

The [estimate](../../results/programs/estimate.json) uses the pinned 0.3.1 interpreters for the authored examples. On the 573 reachable blank applications, only 12 had a required school plus one other supported required fact in plain text or native selection controls. The calculation ignores placement, eligibility, program count, ownership, unambiguous menu choices and current enrollment. It is a generous screen within the inventory. Allowing any type of control on the same page raises this to 146. This second calculation includes interactive menus and multiple numbered records the proposed shortcut cannot safely combine.

For this sample, the native-only feature has limited reach. Keep it experimental. An earlier priority is reducing lost work on the actual required controls and maintaining the selected program through a safe, user-confirmed preview. A learner must not choose an institution by repeated label alone.

To reproduce, run `python -B bench/programs/exposure.py --verify`. The simulation uses no live user profiles or learned labels.
