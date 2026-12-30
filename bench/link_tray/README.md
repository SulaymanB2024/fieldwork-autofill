# Fill once from saved links

**Recommendation.** Try the unranked tray first for students who switch windows to find a link. Keep paste and the current answer editor available. A student who already has the right URL on the clipboard may be faster on the application itself.

[Inspect the patch](link-tray.patch) · [Inspect the tests](tests.cjs)

The patch changes only `extension/engine.js`, `extension/panel.js`, and `extension/panel.css`. The source checkout is unchanged.

## What the student does

Read the question, then activate one button with the source and complete URL. The buttons use the same fixed order as the profile editor. Each shows the path, including when multiple links share a host. One to four valid links may appear. No answer is selected or recommended. The student can also skip the field or open **More answer options**. The tray warns that the site can save a choice immediately. Undo cannot retract a site save.

## When this could save time

The comparison starts with an unfamiliar, empty question in view and the profile already set up. Counts are modeled actions, excluding scrolling, scanning the page, finding the correct URL, and any mistakes.

| Route | Actions | What happens |
| --- | ---: | --- |
| Current link selector | 4 | Open editor, open selector, choose key, confirm. Choosing a key turns on Remember. |
| Current selector with no saving | 5 | Uncheck Remember before confirming. |
| Visible link tray | 1 | Activate the full URL once. The normal verification still runs. |
| Clipboard ready, field focused | 1 | Paste. |
| Clipboard ready, field unfocused | 2 | Focus, paste. |
| Fetch from another window, then paste | 5–6 | Switch, select, copy, return, focus if needed, paste. |

The tray removes four gestures compared with the current no-save route. Against paste, define T as the time to reach, inspect, and activate the button. Let V cover the remaining command, verification, and rescan time beyond the existing nominal 270 ms settle. Let P be time to focus and paste on the page and R be retrieval time. For that field, the tray saves time if **R > T + 0.270 s + V − P**. Include any extra scrolling or opening the panel in T. A student who relies on Tab may traverse several options. Reusing a single URL across applications can make R close to zero.

For illustration only, T of 0.70 s, V of 0.15 s and P of 0.50 s require more than 0.62 s of retrieval to break even. If the field is already focused and P is 0.20 s, that threshold rises to 0.92 s. None of these input times are measured. The 270 ms comes from the existing application code. No ranking or learning is needed to reach one deliberate activation.

## Boundaries

- A complete single-frame result, a visible labeled native URL input in a top-level HTTPS form, an unchanged blank field and a current draft token are required. The existing field policy, learning eligibility, and closed-vocabulary context checks must agree. Calling the context parser does not fit a model. Existing exact answers and active model proposals keep their own paths.
- Only saved LinkedIn, GitHub, Website and Portfolio strings are considered. URLs must fit the control and be short, canonical HTTPS addresses with ordinary hostnames and simple paths. Duplicate canonical addresses suppress the tray. Query strings, fragments, credentials, and noncanonical paths stay out. A simple path can still be private. The student must recognize the displayed link and recipient.
- Each activation requires a trusted primary click or native keyboard activation on the current card. Changed profiles, drafts, conflicting checkboxes, stale bindings, or changed prompts prevent a shortcut. A single-use key travels through the regular apply path. A successful receipt requires the same field and write proof on the independent rescan. An unverified attempt can still have reached the site.
- The shortcut bypasses preference editing, teaching, and automatic-fill approval. Undo does not demote preferences for a one-time use. The normal in-document undo history still exists. The separate manual editor keeps its controls. Selecting a link on a card with a visible tray leaves Remember unchecked unless the student opted in.

## Reproduce offline

Run `python -B bench/link_tray/stage.py link-tray` from the repository root. Use Node, Python 3 and GNU patch. The script unpacks the 0.3.3 ZIP in a temporary directory, checks the base and overlaid digests against `sources.json`, then executes the original and new contracts. Pass `--base extension` to use the exact unpacked a4b55ba snapshot.

The patch applied with zero fuzz. All 115 existing draft assertions and 453 tray assertions passed. The latter cover 183 eligibility assertions including 96 authored phrasings, 96 successful interaction assertions, 73 panel refusal assertions, 73 engine checks, and 28 readback assertions. These are assertions on synthetic inputs, not independent applications or user trials.

The fixture executes the extension's panel and application scripts with a small simulated DOM, synthetic event properties, stubbed Chrome APIs and immediate timers. It cannot establish browser trust, timing, layout, assistive technology behavior or how many applications qualify. The field context checks cannot guarantee ownership on arbitrary pages.

## Installed comparison

Four fictional URL tasks run four times each in each of four conditions. The balanced order rotates all four approaches within each task. The old editor uses type-ahead in its native menu and unchecks Remember. The tray uses one deliberate click. The ready-paste case receives a seeded, synthetic URL. The retrieval case opens a second local tab and copies the correct URL before returning. Nothing is sent to an employer.

The panel clock runs from a trusted confirmation click until a verified result. Native timing starts at the paste event and ends at input. It omits retrieval and the extension's readback work. The separate driver clock includes focusing, page operations, Playwright waits and browser overhead. Neither clock measures a student's reading, decision or switching time. Check both the early and late answer, the neighboring answer, storage and Undo. Reject a witness with an unstable result, a saved preference or an unexpected submission event.

```sh
python -B scripts/reap.py python -B bench/link_tray/paired.py --out .tmp/links.json
python -B bench/link_tray/paired.py --verify .tmp/links.json
```

The offline fault check mutates copies in memory. Each trial must fail on an online observation, a submission event or extra input events that match at both readbacks. It checks the untouched series before and after the mutations.

```sh
python -B bench/link_tray/faults.py .tmp/links.json .tmp/programs.json
```
