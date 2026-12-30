# Review speed experiment

**Recommendation.** Keep the fast batch as a lab experiment. Try a paced keyboard group first on dynamic forms. Let the student read the next full question while the previous answer is being verified. Accept a fresh, deliberate key when verification completes and the prompt is still current. Never save a keystroke intended for one question to use on another. If the user gets ahead of verification, show that the answer was not taken. Preserve the existing single-question and pointer paths.

## What was tested

Run `node check.cjs` and `node economics.cjs` from this directory. No package installation is needed.

The first script exercises the actual engine, policy and panel eligibility predicate in a Node VM with mocked DOM nodes. It adds one research-only route in memory. The positive fixture uses the select, radio and toggle order of the three-question keyboard benchmark, with a separate consent toggle intentionally excluded. The simulation uses one document and one form. The background worker, browser events, real site timing, visual behavior, screen-reader output and storage were not exercised. All timer arguments are logged and resolved by microtask. Milliseconds below are scheduled delays or algebraic thresholds. They are not observed time savings.

| Three answers after preview | Gestures | Full inventories | Requested timer delays |
|---|---:|---:|---:|
| Current keyboard panel | 6 | 6 | 3 × 270 ms |
| Staged group | 5 | 2 | 2 × 0 ms and 1 × 270 ms |
| Native keyboard on the benchmark | 6 or 7 | 0 extension inventories | 0 extension waits |

The staged group uses Tab, three distinct Y or N keys and Enter. A single Enter after all questions applies only explicit choices. Space deliberately skips a question, Backspace removes the previous choice and Escape discards the group. There is no default or propagation between prompts. Review each verbatim question and display all selected answers for correction before applying. Every added activation gesture must count. Starting with an extra click or Enter to activate the mode can erase the advantage on short forms.

The simulation checks all eight answer patterns, skips, edits, held keys, modifiers, untrusted inputs, cancellation, repeat attempts and 61 changes before writing, after the first write, during settling and between the result and independent read. With the tested changes before writing, it made zero writes. With a change after the first write it stopped before the second. With a late change, all three writes could already have happened, and the prototype denied group confirmation. One test initially accepted a hidden document between the result and independent scan. It now checks visibility there as well. No receipt should ever imply that an earlier autosave was rolled back. The existing native undo mechanism excludes toggles.

## What limits the speedup

Both arms start one Tab before the task. The native route from `bench/choices_ui/interactions.py` uses six keys for Y/N/Y or seven for N/Y/N. Direct site entry incurs no extension wait. On a three-question task, a staged group must save more than 270 ms in one key or in two keys combined, before scanning, rendering, scheduling, travel or correction costs. The short task is a weak target for fast keyboard users. Do not infer adoption, prevalence or actual time saved from the fixture.

For N direct questions and K native keys, the staged model saves (K − N − 2) key gestures and spends the shared wait. With six artificially eligible questions requiring 12 native keys, the zero-overhead break-even is 67.5 ms per key. This is a sensitivity case only. The current eligibility checks may admit fewer questions. Never expand eligibility to improve a timing result.

The paced alternative needs N + 1 gestures if entry is one Tab and the focused group accepts each answer directly. Keep explicit help that each answer goes to the site and may autosave. It still needs N decisions and independent scans, with the next unchanged prompt available to read during verification. If the same reading time per prompt is R and each verification takes W, unhidden wait is W + (N − 1) × max(0, W − R). For a 270 ms wait fully overlapped by reading after each answer except the last, the three-question minimum is 135 or 90 ms per key. With zero reading time it rises to 405 or 270 ms. These figures assume equal reading time, no early extra keys, and no recognition cost for the changing panel. `economics.cjs` checks the algebra. This route has not been implemented in the VM.

## Requirements for any live experiment

- Reuse the direct eligibility predicate and engine policy together. Never group consents, signatures, declarations, default suggestions or ambiguous context. Show each complete prompt without truncation. No learning or persistence. Keep unrelated text drafts governed by their existing tokens.
- Hold the reviewed group in the isolated document. The VM keeps the original plan in the shared test harness for comparing observations. A real panel should receive only opaque per-document generations, field identities, displayed prompts and readback proofs. Authorize only the original tab, URL, frame and document with unchanged profile and route. Drop the draft on rescan, blur, navigation, filter change, interruption, lost visibility or a new render. No background retry.
- Bind IDs to exact order, prompt, help, owner, option node identities, ordered option labels and values. Refuse stale whole groups before the first write. Re-evaluate each affected group after focus, before each later write and at proof time. Never remap by position, label or a newly issued binding. Keep the write-time submit and interruption guards from the single-answer path. In production the worker must require an exact document and whitelist the options for any new write mode.
- Preserve one independent post-write inventory and match each proof, status and choice in the same current document. Fail closed on hidden tabs, duplicate targets, errors, blocked frames, cancellation or changed questions. Surface newly required dependents, unverifiable prior answers and partial writes. The small VM cannot prove correctness for arbitrary page mutations, transient changes that revert between observations, or delayed server reconciliation. Repeated local checks scale quadratically in group size, so count them in real timings.
- The two zero-delay yields do not protect against an asynchronous response that arrives after the next write. A form can autosave a later answer before a prior choice changes the question. Never treat receipt rejection as prevention. Keep such cases on the sequential path. No general independence detector was established here.

For a future browser comparison, include direct keyboard, single decisions, staged and paced review with identical starting focus and task. Record first action through the last correct independent read, including verification overlap, corrections, early rejected keys and fallback work. Include conditional fields, delayed updates, partial writes, consent controls, and edits made between writes. Keep failed trials visible. A wrong or unintended write invalidates the safety result even when the final scan catches it.
