# Working on Fieldwork

Use a feature branch and a separate browser profile. Install Python 3.12, Node 20 or later, Git and Make. Create a virtual environment, run `python -m pip install -r requirements.txt` and install Chromium for local browser tests with `python -m playwright install chromium`. The extension runs directly from extension/. There is no JavaScript build step.

* Run `make unit` for policy, lookup guards, scoring controls and email rules. Run `make evidence` against the recorded build to check the historical results. Run `make local` for Chrome UI and paired speed checks, and `make report` for the offline study. None of these targets visits employers.
* For an engine change, first archive the original release in versions/ and keep the saved report immutable. Update the manifest and the candidate version in local test scripts for a new benchmark. The original evidence checks identify the source revision they expect. Record new evidence under a new version. Do not re-label the evaluation after seeing the result.
* A pull request should name the control family, the current failure, the minimum safe matching evidence, and the expected fallback. Include an example that must stay blank, a reordered-choice example, and checks for manual edits, remounts and cancellation where relevant. Report both latency and retained correct answers. Add a new independent test employer for inferences about generalization.
* To add an ATS, prefer a narrow UI adapter with ownership, write, verification and cleanup functions. Decide what to do on focus loss, changed selection, detached control or manual editing. Never promote apparent success from an option ID, an internal claim, a plausible negative declaration or a disappeared field.
* Store no applicant résumés, credentials, cookies, personal profiles, employer-specific record identifiers for reuse, live email or authentication headers in this repository. The tracked benchmark profile is intentionally fictional. The mail classifier uses fixtures only. Publishing and granting collaborator access are separate repository-owner decisions.

PDF.js is vendored from pdfjs-dist 5.4.624, build/pdf.min.mjs and build/pdf.worker.min.mjs. Both files run locally. Keep [the Apache 2.0 license](extension/vendor/PDFJS-LICENSE.txt) with the distribution and re-run PDF import and deletion tests on upgrades. The design research includes references and analysis only. Its links do not grant rights to reuse third-party code.

## Working from the student-time branch

Start with [the engineering handoff](docs/field-study.md). The installed source is `extension/`. The two overlays in `bench/link_tray/` and `bench/program_select/` are separate experiments. Keep the checked-out extension independent of them. The overlay checks use GNU patch and verify both input and output digests.

Run `make candidate` to collect the full installed suite under `.tmp/`. The browser tests use local fixtures and disposable profiles. `python -B tests/verify_candidate.py --prearchive PATH` verifies a completed run before packaging. The archive verifier checks the complete unpacked source, identified test inputs, reports and earlier version history. An interrupted run without a final lock is incomplete. Start a new run in a new folder.

Use `make check` at a committed benchmark snapshot. During a source change, expect the archive comparison to fail until the new version and matching evidence exist. Preserve old ZIPs and reports. For a benchmark ZIP, archive the committed `extension/` directory with its directory prefix. User installation still points at the directory containing `manifest.json`. A benchmark archive is internal evidence. Publishing a release is a separate decision.

For new live studies, follow [the confirmation guide](bench/confirm/README.md). Use one collector. A recorded start reserves a visit even across crashes. Never clear a recorded start to improve a score. Keep unsupported controls, unavailable pages, blocked lookups and interrupted runs in the audit. Keep the site offline for test attachments. No live submission, advancement, application account, paid service or real applicant profile is needed by these scripts.

## Verify the study without contacting sites

The verification targets run locally against the committed files. They require the dependencies above, Node and ordinary Python assertions. Leave `PYTHONOPTIMIZE` unset. Do not run the live collection steps to regenerate published evidence.

* `make check-seal` verifies the 0.3.3 QA reports, the anonymous review votes, the public study schedule, the Workday registration and the inventory of required work.
* `make check-contracts` runs synthetic regression checks for the timing, workload and experimental modules. The installed extensions under `versions/` and the product under `extension/` are unchanged by these checks.
* Use the [study guide](bench/confirm/README.md) to reproduce the employer draw from pinned public files. Only the explicitly requested initial download requires network access. Subsequent checks work from the same cache.

During measurement, each browser starts with the same fictional profile. "Cold" means that no earlier answers or learned mappings carry over between applications.
