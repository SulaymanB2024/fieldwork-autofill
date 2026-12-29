# Independent education check

The bank contains 240 prompts authored by a separate reviewer without access to extension behavior. Its SHA-256 was locked in advance at commit b103eed. The active implementation was developed on the authored academic context exercises. This bank is the separate evaluation.

Both archived builds run in disposable Chromium contexts at an offline localhost fixture. The only change to the staged manifest grants access to the fixture. The test uses one synthetic current degree. Native number controls allow decimals. Select options use arbitrary underlying IDs and are evaluated by visible label. A trial does one scan and one ordinary Fill. The grader checks DOM state before and after scanning, at the first readback and after an additional 180 ms. There is no additional human decision, learning, file or submission.

- A correct answer needs the expected string or an explicitly accepted alternative, stable native validity, one input and one change, and no write during the preview.
- An unrequested write includes any observed insertion or edit event on a control expected to remain blank. Clearing a wrong answer cannot rescue it. A healthy blank on such a control is a correct abstention.
- A false receipt is a filled claim without an independently supported result. The preview and verification columns are distinct diagnostics.
- Report all missed, failed and incorrect items. The prompt mix is artificial and cannot estimate the rate of those questions on job applications.

In a checkout with both archives and QA evidence, run `python -B scripts/reap.py python -B bench/independent_prompts/run.py --run` once. Each completed build is immutable. Use `python -B bench/independent_prompts/run.py --verify` to rescore without a browser. Run `python -B -m unittest bench.independent_prompts.test_grade` for fabricated unit probes that do not access the bank.
