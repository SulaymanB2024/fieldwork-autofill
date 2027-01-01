# Live autofill study

The completed work is a signed-out availability check. Neither product had a signed-in test profile. All 240 planned autofill attempts remain unstarted. No application data was typed, no file was uploaded, and no application was submitted.

Read `results.json` for site and product summaries. `page-comparison.jsonl` compares matched pages. `observations/` contains public labels, timings and example screenshots. Rechecks are separate. Page IDs such as G01 refer to public postings. Scenario IDs such as G1 refer to tests and have no direct correspondence to a posting.

`trial-status.jsonl` lists the 120 pairs with missing outcome values. `scenario-readiness.jsonl` explains the evidence required to qualify a real posting for each challenge. Public controls do not guarantee that the planned test case can occur. No data from synthetic helper tests or vendor tutorials is included.

## Measurement boundaries

No fill timer starts until a user requests autofill on a matched, preflighted profile. Measure the time from that request through stable review or terminal failure. The 120-second deadline, independent answer key, conditional coverage and scoring rules are in the included protocol. Keep a failure before a signed-in start separate from a product failure during a run.

For live testing, use the two dedicated accounts and the same approved synthetic facts on each product. Check any candidate login, autosave, automatic submission and upload behavior before filling. On sites that persist application data before review, use a controlled test tenant for sensitive or file-based cases. Do not send test data to employers. If the required challenge never occurs, record it as unobserved. Do not infer that the product passed.

## Reproduction

With Python 3.12, use `python package_results.py` in this directory to rebuild the JSON and ZIP from recorded observations. This needs no browser or sign-in. To repeat signed-out preflight only, move the recorded observations aside and supply the matching Simplify and Jobright CRXs in the sibling job-autofill directory and an existing writable sibling scratch directory. The recorded run used Playwright 1.62.0 with Chromium 151.0.7922.34. Run `python preflight.py`, then `python recheck.py` to revisit unconfirmed surfaces. Public postings may expire. The scripts cannot sign in, fill fields, upload, or submit. The included package metadata records the exact hashes used. No browser profiles or credentials are included.
