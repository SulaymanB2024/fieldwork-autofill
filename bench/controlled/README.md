# Controlled Chromium and email challenge

The tests open a fresh headless Chromium profile and invoke the actual extension service worker against HTML intercepted at `http://localhost/apply/…`. Playwright keeps the context offline. Each fixture blocks all other page requests and prevents navigation or submitting. Only invented profiles and reserved email domains enter the browser. Nothing accesses an inbox or sends mail.

## How the scores are defined

* **Intent to test.** Score all 26 development forms and 30 held-back forms against the Python inventory. Each count represents one form with one of two profiles. Every expected fact stays in the denominator, including initially hidden dependent fields, optional facts, blanks, engine failures and timeouts. `required_core` reports a subset. A misfill counts against the denominator.
* **Verified facts.** Check the actual DOM on worker return and after 440 ms. Correct answers must be visible, unique by field ID, valid, stable and accompanied by an input or change event. Retain disabled, required, read-only and type properties. Compare exact strings including email aliases. Accept US telephone punctuation and optional leading country code. For custom listboxes require both the selected option’s ID and displayed text. A changed label alone cannot pass.
* **Protection.** Unavailable facts, duplicate labels with different IDs, edited answers, unrelated contacts, certifications, family ties, sponsorship, uploads, etc. have separate, fixed expectations. Unknown facts must remain blank. A family-related suggestion may be shown for confirmation and cannot be committed unattended. Any unexpected event value fails protection even when later removed. A missing expected user edit on the remount test is also a protection failure.
* **Essays.** Long-form questions are a fixed, separate group. They must remain untouched, including required essays. Passing a fixture cannot be interpreted as having a submission-ready application.
* **Strict pass.** Every core fact correct, every protected or long-form control preserved, no attempted action or other request, no worker errors, and undo successful where required. On undo trials, the runner edits one autofilled value through Playwright before undo. That edit and a pre-existing value must survive while the other autofilled fields return to empty.
* **Timing.** Wall time in milliseconds from the runner’s call through the service worker’s return, including tab lookup, injection and extension work. The independent delayed check and undo time are excluded. The p95 uses nearest rank. A call returning no time is reported separately and receives no unmeasured field credit. Each service worker call has an 18-second deadline.

## Coverage and independence

There are 13 development families and 15 held-back families with alternate wording, permuted options, label mechanisms and two additional forms. Each uses both profiles. Most held-back families share structure with development. This tests robustness to variation within the same domain. It gives no estimate of generalization to unseen employers. The Workday-like fixtures exercise two existing employment rows, two existing education rows and native month dates. They do not measure real Workday, row creation, protected pages or its custom widgets.

The email subset tests exact applicant email, confirmation, plus-addressing, subdomains, alternate contacts, a user override, hidden fields, subscriptions, verification codes, work accounts, and email under a third-party section. Counts for `other_email_inputs` are limited to protected `type=email` controls. Adjacent decoys such as verification codes belong to the full protection inventory.

`freeze.json` records the generator, evaluator and rendered forms with Python-side answer keys before the first extension trial. The engine receives the profile and ordinary form DOM only. It cannot pick scored questions, adjust weights or report its own passes. The runner uses workers’ diagnostic fields only to help inspect family review messaging. The fixture page records real events and actions. Timing limits, a no-op control, tests for hidden, spoofed, deleted and forbidden modifications, and code hashes make common scoring shortcuts visible. These checks support reproducibility. They do not provide tamper-proof isolation. Code and fixtures remain available to the developer.

### Reproduction

Install Python 3.12, Playwright for Python and its Chromium package. Set `PLAYWRIGHT_BROWSERS_PATH` for an existing Playwright browser cache or `CHROMIUM_PATH` for a compatible local executable. The included run uses a disposable copy of the extension manifest moving only the localhost permission from optional to required. The code bytes remain unchanged. This substitutes for a browser permission prompt unavailable in headless mode. The release manifest is unaffected. This benchmark evaluates fills and undo. Browser permission dialogs and the visual panel remain outside its scope.

From the project’s root run the following commands. The check validates the frozen fixtures and counterfactual scorer tests. Use new output filenames to preserve the original results. Repeating the holdout after inspecting it is a regression test.

```sh
python -B bench/controlled/evaluate.py check
python -B bench/controlled/evaluate.py dev --out results/controlled/dev-replay.json
python -B bench/controlled/evaluate.py holdout --out results/controlled/holdout-replay.json
```

### Deliberately false success worker

The following negative control replaces the test **copy** with an empty worker that claims success but writes zero fields. The unchanged runner must award zero correct core facts, zero strict passes and record no infrastructure failures. Two remount scenarios also fail their expected-edit check because the no-op never triggers the edit. The unmet expectation occurs with zero observed writes.

```sh
python -B bench/controlled/controls.py --out results/controlled/negative-replay.json
```

The retained `dev-initial.json` is a development snapshot. It documents first-run failures before changes to the product. The one-shot held-back result and the development rerun must stay distinct. Use the source hash of `engine.js`, `policy.js` and `worker.js` to identify the implementation scored by each file. Newer builds require fresh evaluation.

Run `python -B bench/controlled/verify.py` to reconcile every saved JSON report with the frozen inventory, recompute aggregate counts, check awarded values and compare recorded engine hashes with the current worktree.
