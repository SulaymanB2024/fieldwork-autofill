# Choose one saved education program

**Recommendation. Keep the prototype in the lab.** It demonstrates a safe way to ask an applicant which record to use on a deliberately narrow synthetic form. The available evidence cannot establish how often a real application would qualify, whether the interaction is easier, or whether real browser events and framework updates preserve ownership. I would defer production adoption.

The patch lives in `program-select.patch`. It covers the isolated engine, worker, side panel and panel stylesheet. The source extension is unchanged. The prototype adds no storage keys, host permissions, network calls or preference learning.

## Run the synthetic tests

Run `python -B bench/link_tray/stage.py program-select` from the repo root. Use Node with Web Crypto, Python 3 and GNU patch. Pass `--base extension` when working from the exact unpacked a4b55ba snapshot. Source digests and the resulting prototype tree must match `sources.json`.

The loader unpacks 0.3.3 into a temporary directory, checks the original file inventory, applies the patch with zero fuzz and executes the isolated engine through `fieldwork.run`. The form model simulates native controls, time, visibility and events. A worker stub covers the operation receipt and an Undo for all four fields. Panel checks exercise markup, selection and proof logic.

## What the student sees

A single review card shows both saved programs, the school, degree, field of study, start and end months, and the exact proposed answer for each required prompt. Neither radio is selected initially. Choosing a program enables a separate button labeled with the number of education fields. A trusted click applies only that choice. The main Fill action still handles the existing ready fields separately.

For example, the synthetic student has a current program at Brookvale University and an earlier program at Alder College. Selecting Alder fills School with Alder College, Field of study with Statistics, Degree with Associate of Science, and GPA out of 4.0 with 3.45. The stored university, global expected graduation month and ordering of both records stay unchanged. This is a demonstration of an explicit choice. No applicant preference is inferred.

## Admission and verification

- The saved profile must mark the applicant as a student and contain exactly two distinguishable, complete programs with coherent calendar months. At least one must be active. Current-only prompts continue through the production resolver. A generic section can present concurrent degrees when the displayed non-GPA answers distinguish them.
- The document must be a single visible top-level application with one form and one plain unnumbered education fieldset. The fieldset must have an exact legend and two to four required, untouched, blank native controls. The allowed keys are school, major, degree and explicitly scaled text GPA. School plus major or degree is mandatory. All fields must already be blocked solely by education-record ambiguity. Both programs must safely answer every prompt. The adapter also checks the raw labels, hints, form, fieldset and concrete controls.
- The narrow structural rules accept direct labels with either nested or adjacent controls. A few unrelated contact inputs can sit beside the section. Extra education fields, dates, repeaters, instructions, custom menus, ambiguous ownership, hidden inputs, unrelated controls, frames and most decorated layouts suppress the offer. This makes practical reach a significant open question.
- The original academic resolver receives a temporary one-record projection for each allowed fact only. It never runs the general form engine with a reordered or reduced profile. A native option must have exactly the saved display label. The first empty option must be a placeholder. The remaining choices must be enabled and uniquely named with unique submitted values. GPA scales must be explicit and equal. There is no rounding or conversion.
- The document keeps a single one-use, two-minute ticket bound to a digest of the complete saved profile and the exact preview. The panel uses its existing profile edit lock, checks the saved profile before dispatch and targets the original document. The worker rejects an unbound request and strips supplied answer text. A fresh scan, changed page, changed profile or expired ticket requires a new choice.
- The engine checks the section before each write, after focus, after each write and after settling. Exact object identities cover the form, fieldset, legend, labels, controls and menu options. A later read with the full profile must bind all fields to the chosen record. The panel independently checks each proof before displaying success.
- The unchanged native controls share one Undo operation separate from ordinary fills. Later edits, replacement labels, changed option ownership and moved controls are preserved. If the site changes a later question during filling, the engine stops. Earlier answers can remain on the page and may already have been saved by the site. A failed batch receives no success receipt. Undo cannot retract a site save.

## Verification and remaining work

All 19 synthetic test groups passed. They include 49 distinct no-offer cases and 21 changes that invalidate a preview. Other checks cover both transfer orders, choices of either program, concurrent degrees at the same school, exact native options, mismatched GPA scales, two independent Undo transactions, manual edits, interrupted writes, submit prevention, profile changes and changed ownership during focus. Six comparisons exercised ordinary current, indexed, date, mixed, prefilled and contact flows against the unmodified engine. The suite also checks the second record's proof on an independent rescan.

Before any rollout, verify the full panel in a real browser with synthetic forms, keyboard and pointer activation, rerenders, framework-controlled selects, multi-window profile changes, pagination and Undo. Measure the fraction of sections that meet these rules and how much effort the two actions save. A two-field section offers little interaction savings. The strongest candidate is a three- or four-field section with both records genuinely plausible.

## Installed checks

The installed experiment runs 15 authored tasks in offline Chromium. It tries both education records, keyboard input, two to four questions, a wrapped label, a native select, manual editing and Undo. Four unsuitable forms must have no chooser. Two stale previews must not write. A selection reset by the site and a relabeling triggered by an earlier write must prevent any further changes and any receipt of success. Count all observed input events, including a transient write that the page resets. Check unchanged profile storage and both early and delayed page state.

```sh
python -B scripts/reap.py python -B bench/program_select/installed.py --out .tmp/programs.json
python -B bench/program_select/installed.py --verify .tmp/programs.json
```
