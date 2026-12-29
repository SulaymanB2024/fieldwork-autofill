# Remember a student's subject choice

**Try the static shortcuts first.** When ordinary matching leaves a required native education menu blank, show the complete wording of up to four plausible live choices beside the saved fact. Let the student select one with a single click. Keep the ordinary Fill command unchanged. The personal shortcut earns its place only if the list becomes costly to review.

For an interdisciplinary major, a student may repeatedly select “Mathematics” from menus offering both “Mathematics” and “Economics”. After a settled manual selection, offer “Remember this choice” and a second explicit approval showing the choice, program and 30-day lifetime. On later eligible menus, put the approved option first. Show the **current** wording and require a fresh click every time. An unambiguous school abbreviation only needs the static shortcut.

## Why this experiment

The earlier time-and-learning note counts 64 required school, degree or major selectors across 30 of 127 employers. Eleven were observed blank and three unobserved. That includes degrees, controls outside this prototype and potentially one-off misses. There is no estimate of how often the same unresolved choice recurs. The earlier label model admitted zero cases in its historical routing exercise. A personal choice among live subjects gives the student information that an improved subject dictionary cannot recover. This is explicit preference learning with a small lookup table. No general text model is needed.

## Reproduce offline

Run `node test.cjs` and `node study.cjs` here with Node 22 or newer. Only the neighboring 0.3.1 policy, learning and intelligence modules are imported. The cases and targets are authored in this directory. No browser actions, time measurements, site data or production writes occur.

Four hypothetical students each have the same interdisciplinary program and a different consistent preference among the same four live choices. Each encounters eight unresolved menus, with changing field labels, order, value IDs and synthetic scope. Equal weights balance the four possible ranks. This is a stress test of an opportunity, with no claim about prevalence.

| Method | Mean gestures | Mean alternatives preceding the target |
| --- | ---: | ---: |
| Fast native selection | 16 | N/A |
| One static shortcut | 14 | 6 |
| One personal shortcut | 10.25 | 0.75 |
| One personal shortcut after two distinct approvals | 12.5 | 1.5 |
| Three static shortcuts | 10 | 12 |
| Three shortcuts with personal ranking | 8.75 | 6.75 |
| All four eligible shortcuts | 8 | 12 |

The static rule ranks intact profile phrases by length, then position. The simulated student takes the correct shortcut if visible, otherwise opens the native menu and selects the answer in two actions. They pay two additional gestures to teach after a missed shortcut, with local learning already enabled. Ordinary matches cost zero incremental actions. There is no charge for opening the panel, scanning or typing a search. Every ranking is generated before the target is used for selection. Both current 0.3.1 learners reject the constructed input type.

When the student always wants the fourth option, learning one chip costs 11 vs 16 native, ties at visit three and first saves at four. Two separate approvals cost 14 and first save at seven. Three setup actions raise 11 to 14. Adding one review click per shortcut raises 11 to 18. A one-action native path costs 8 vs 10 personal. Two misses among eight otherwise resolved applications cost 4 native vs 5 personal. Repeatedly teaching after 30-day gaps costs 32 vs 16. A preference reversal costs 15 with rejection and deletion, or 17 with a mistaken click and repair.

The strongest fixed comparison costs 8 actions. One learned chip costs 2.25 extra on average and removes 11.25 earlier panel choices if the student reads left to right until finding the target. Each avoided choice would have to be worth **more than 0.20 of an action** to break even under a linear cost assumption. Native menu search and setup time would raise that bar. Reading behavior and relative costs remain unmeasured.

## Scope and safeguards

The adapter must verify an initially blank, visible, required, complete native single-select, one current education row, a clean academic context and no ordinary match. Only exact contiguous major words in the profile are eligible. The narrow English parser excludes many legitimate cases. School choices require all school tokens, allowing a short abbreviation and vetoing sibling campuses. Skip unknown context, conflicting ownership, duplicate options, dynamic menus, declarations and unsupported records.

The saved preference contains profile word positions for the choice and alternatives, revision, count and expiry. Only the two-scope comparison tracks a temporary integer scope. Live snapshots and option IDs are ephemeral. The profile revision must change on every profile edit or switch. Bind preview, approval and commit to the same document, element, ordered options and active profile. A missing choice or an unseen eligible rival suspends reuse and replacement. Alternating menus cost 35 actions with naive replacement and 15 with this guard, against 16 native. A correction, Undo or deletion must revoke the preference. Opt-out, reset or profile change clears the table. Prediction acceptance earns no votes or renewal.

The prototype trusts synthetic adapter flags and returns a target on a verified click. A real adapter still needs independent native interaction tracking, locked state edits, a fresh check after focus, and delayed validation of the selected node, label, value and form errors. Before shipping, compare native, all eligible static shortcuts and the same panel with personalization across a fixed sequence of eligible and ineligible forms. Include every teaching action, setup, correction, false click and unresolved case. Measure total student time and settled correctness separately.

The complete traces and sensitivity checks are in [comparison.json](../../results/subject_choices/comparison.json). Run `node report.cjs --verify` in this directory to check them against the exact source.
