# Reproduce the live study

Use the offline path to inspect, verify or change the report. The online programs visit real public employer sites. They deliberately do not run on push, installation or a normal test command. Historical openings can expire.

## Frozen design

See [SAMPLING.md](SAMPLING.md) for population, eligibility and the fixed random draw. All 128 Ashby, Greenhouse and Lever postings were preflighted. One French form required separate recognition of its submit label. The matched comparison uses the same 127 confirmed pages for both versions. The French form has a separate pre-fill key. We include it in the expanded 128-page summary only. Workday required a [separate access and guest protocol](../workday/README.md).

We retained the interrupted [pilot](../../results/fresh/pilot/README.md). After observing queue contention and failed route.fetch lookups, we restarted the matched sample using native requests. Every assigned page stays in the denominator, including errors and guard interventions. The first ten ranked postings per platform informed further development. The two versions share sites and answers. The second run measures regression on this cohort. Later employers are a separate diagnostic. Neither an untouched holdout claim nor a randomized speed trial is warranted.

| Phase | Product | Protocol and evidence |
| --- | --- | --- |
| Main first run | 0.2.0, commit 012bd88 | runner.py, 127 pages in candidate, original city-only gate |
| Main follow-up | 0.2.1, commit 48c4a76 | release.py, 128 pages in release, including the French supplement |
| Previous generation | 0.1.1 | release.py --baseline, 24 preselected public pages with the same gate as the release. The interrupted reference pilot is excluded |

Each version ran in isolated Chromium profiles using a temporary copy of the real manifest with the public test origins pre-granted. Each worker was invoked directly on a loaded form. The engine gets only the structured synthetic profile. The engine never sees question keys, test labels or success criteria. The preflight inventory, hand-reviewed exceptions, prior records and build digests are checked offline. After loading, a context route blocks requests except the main frame's narrowly matched city lookup. The release protocol also allows a same-board Greenhouse education menu. Service workers for sites, WebSockets, form actions, navigations and submission controls are restricted. No real profile, file, attachments, passwords, final submission, or authenticated application is used.

The original gate admitted only a particular Ashby city and country filter. Other valid UI variants were denied when they requested regions or a different order. The second gate keeps the original query, host and Boston checks while allowing unique city-containing combinations of City, Region and Country. It permits exact public searches for Boston University and Computer Science and unfiltered first-page academic menus on the current US board. The new evaluation changes the build **and** the permitted lookup operations. A difference is the combined effect. It cannot establish the causal speed or accuracy gain from a single algorithm. No remote model is invoked.

## Same-gate check

The first runner selected 8 employers per public platform by a separate hash order before executing. We replayed the archived 0.1.1 product on these 24 using the exact follow-up protocol in release.py. This smaller set includes the translated page. Compare the same 24 current-release observations, without picking the better result per employer. The draw is fixed but exposure to the same employer, machine load, order and time-of-day effects remain. To replicate separately use `python -B bench/fresh/release.py repeated-reference --baseline --jobs 1`. Verify that the protocol hashes are identical across both products.

## Measures and safeguards

* A known field has one accepted answer from the synthetic profile before the run. The grader inspects the live DOM after blur at approximately 450 and 1,750 ms and requires the same correct valid value both times. An autocomplete control additionally needs an observed matching location choice for city credit. Worker claims are diagnostic. For the recognized scope the grader uses stable normalized labels and ordinals. Closed or cross-origin content, invisible controls, hidden dependencies and server-side checks can escape this inventory.
* A clean known form needs every answerable blank correct, no unexpected changes, invalid writes or drift. A clean required-facts form applies the same protection to the required subset and permits optional blanks. Unexpected means changed outside the pre-labelled key, even if an answer might be plausible. This is a strict warning signal, not a confirmed misrepresentation in every case.
* Whole form means all **detected visible required controls** satisfy those checks, including documents, writing and human-only decisions. Optional blanks can remain. An answerable subset does not suffice. A separate inclusive "exceptResume" count asks how many would have no other required gap if all mandatory résumé uploads succeeded. No file credit is awarded. Missing labels, server validity, a later application step and actual submission cannot be inferred. No downstream rate is estimated.
* A blocked guard event invalidates the entire trial, even when the visible fields appear correct. The original guard counted click, submit and programmatic events conservatively. A count alone cannot distinguish an ATS action from a generic form button. No guard was removed to obtain a score. Unmeasured trials get zero field credit. Timing distributions include completed, guard-clean observations and exclude page loading, panel time and independent readback delays. The readback-inclusive time is reported separately. Timings are single trials on a shared four-core machine with concurrent browsers.
* The uncertainty interval is a percentile bootstrap with 3,000 resamples of employers within platform, using a fixed seed. It describes sample variability under this mix. It omits profile, network, access-policy, label and subsequent site changes. Use the matched local automation test for a speed comparison.
* The fixed rubric can underestimate performance where a site uses an answer range or a form asks for a composite response. It can miss mandatory fields that lack a detectable indicator. See per-employer exceptions before drawing a conclusion.

## Offline commands

From the repository root, run `make check`. The [analysis module](analysis.py) uses the frozen grade function from score.py, the resolved inventory including the six scheduled access rechecks and a separately keyed translated listing. The old direct score.py CLI targets only the original preflight. For this study run `python -B bench/fresh/analysis.py`. Add `--write` in a disposable checkout to regenerate the aggregate. Worker and evaluator hashes are checked separately. A package ZIP in versions/ is the source of truth for a superseded engine.

## Repetition on live sites

For a **new** cohort generate a new seed, use a new output directory and maintain the previous key and protocol. The scripts refuse to replace observations. Review the independently collected labels and lock the answer key before running the engine. Keep the public sample synthetic and never widen the gate to submissions, autosaves, identity data, cookies, account creation or files. Stop at login, consent and verification challenges. A reproduction on the old list after an employer redesign must be recorded as a different study.

To repeat this release in a disposable copy with the original fixed benchmark inputs, run `python -B bench/fresh/release.py repeated-release --jobs 1` from the root. It creates a new location within results/fresh. The study used two nonoverlapping alternating lanes, a single worker for lane a and two for lane b after the previous run. For the original trial, replace extension/ in a disposable checkout with the one from versions/0.2.0.zip before running `python -B bench/fresh/runner.py repeated-original --jobs 2`. Only run either command when a live visit is intended. Point an independent new analysis script at those folders. Keep the recorded data unchanged.

## Follow-up releases

Three follow-ups were tested separately after the 0.2.1 product was frozen. All broad results stay attached to 0.2.1 and the original 0.2.0 and 0.1.1 observations. These targeted test pages were intentionally selected from observed weaknesses. Do not combine the best runs into a synthetic overall score.

* Version 0.2.2 changed combined city and state fields, the Lever binary student prompt, and mixed social URLs. The six-case selector is in followup.py. It exercises the same production runner on a fixed subset. The 0.2.2 archive and checks are part of the evidence.
* Version 0.2.3 added explicit lifecycle protection for a submit event during a write and more conservative question matching. The eight-case selector in safety.py includes a French form and a previously blocked submit event. Its pre-fill answers remain unchanged. The independent browser guard remains installed ahead of the extension on public sites. An offline test in tests/power.py verifies the extension's own listener, cancellation and removal during handoff.

For a targeted repetition, load the matching version into extension/ in a disposable checkout, run the respective Python file with a new output folder name, and keep the prior results intact. These programs use one browser at a time. The synthetic PDF used to test the panel never enters a public page. The data do not establish a fresh all-employer score for 0.2.4.

* Version 0.2.4 resolves the two controlled portfolio-link failures. The test in links.py uses the three public prompts affected by the portfolio and mixed-intent changes. The latest full local speed test compares archived 0.1.1 and the installed 0.2.4 in results/speed/release.json. The earlier results/speed/paired.json preserves 0.2.3 including its two failed cases.

Each follow-up lock stores the original followup.py template digest and the actual subset. The small safety.py and links.py wrappers retain the same field name and template digest. The verifier also checks the three exact selections, product hashes, protocol hashes and per-page answer hashes. The release runner's general experiment string refers to the available 128-page frame. The reference directory contains the 24 baseline IDs only.
