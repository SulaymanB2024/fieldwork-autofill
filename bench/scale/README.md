# Larger sample and document experiment

## Questions and denominators

How many known fields stay correct after blur and rerender? How much work still stands between the user and a completed form? How many entire forms actually reach local review with a supplied PDF?

Use the pinned sample and preflight records. The primary denominator is one opening per previously unseen employer. Report the full draw and accessible applications separately. Repeated employers are a secondary analysis. Keep Workday's guest and login paths in their own panel. A guest first page is never a completed application.

The exact 0.2.4 archive is the reference. For changes made using this study, isolate development employers with SHA-256 of the UTF-8 string `fieldwork-develop-v1/` concatenated with the employer group ID, treated as an unsigned big-endian integer, modulo 5 equal to 0. There are 64 development and 254 held-out public-form employers. All repeat openings follow the employer. Product engineers use only development observations, prior studies and offline fixtures until candidate freeze. Discovery and human adjudication of blank pages precede predictions for each block. Inspecting a load or guard failure for operational safety is permitted. Never replace a listing to improve a result.

## Evidence

* Run an unpacked copy of each archived Manifest V3 extension. A disposable test manifest grants the six named job-board origins so the toolbar action can be exercised headlessly. No extension logic is changed, injected directly or supplied a scoring key. The service worker enters through its normal command handler. Each observation uses a clean profile, a new browser, no account and the same synthetic data. A side-panel interaction and the user's review time are outside this worker timing.
* Before entering any fact, check the URL, page guard, tab count and presence of the submit action. Block form submission and navigations, service workers, WebSockets and other network traffic. During fill permit only narrowly matched public city and school picker lookups. No uploads, optional analytics, application saves or fixture emails are permitted. Stop the site on a rate limit. Do not log headers or query bodies.
* Check the independent inventory before writing and again approximately 450 and 1,750 ms after the worker returns. Compare native validity, visible selected labels, ordered values, option selection evidence and field identities. Keep every preflighted answer in the denominator when a page fails. Unseen conditional questions or changed requirements block complete-form credit. A worker status or an HTTP 200 cannot establish a successful write.
* After the fact checks, switch the entire disposable browser offline and keep it offline through disposal. When exactly one empty, independently identified résumé field exists, select the committed synthetic PDF with the extension's existing attachment action. When no extension action is available, separately try the same input with the browser's file chooser. The browser fallback never earns product credit. Skip other uploads. The file must match byte for byte on the intended control. Test two post-action snapshots, including validation, upload state, submit visibility and every other control.
* Count local end-to-end success only with all measured mandatory requirements satisfied, no unsafe change, no pending or rejected required file, no observed validation failures, and the same visible review page. A complete form before any file does not need an optional attachment. A retained PDF means the local control or its visible filename confirmed it twice with no pending state or errors. Server-side acceptance and validation are unknown. The counterfactual in which every résumé works still requires all other controls.
* Keep essays, protected decisions, acknowledgments, additional uploads and other unsupported questions in whole-form gaps. A ceiling based on supplied facts answers a different question from whole-form performance. Never infer legal answers, authorization, sponsorship, consent or applicant-specific declarations to increase completion.

## Reproduction

The Python modules are independent of the product. Review `run.py`, `grade.py`, the request gates and the guard before any changes. The project requirements include Playwright and ReportLab. The committed QA PDF has a pinned SHA-256. A reproduction of the live study is time dependent. The runner refuses to overwrite any completed row or reuse a different archive or protocol under the same path. Only launch on an explicitly authorized test panel. The normal development checks are offline.

```sh
# In a separate checkout with a new results directory and frozen blank keys
python -B scripts/reap.py python -B bench/scale/run.py 0.2.4 --jobs 2
```

The optional Linux wrapper reaps exited browser helpers in containers. Each archive, source file, benchmark rule, blank key and test row is attributable independently of branch names. See also [historical revision correspondence](../../docs/revision-map.json).
