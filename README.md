# Fieldwork 0.3.3 · engineering candidate

A review-first Chrome extension for job application forms. It runs from the toolbar on the selected page, reads a profile stored in the current browser and never intentionally submits a form. No Fieldwork account, model API or telemetry is required. The host page can use its own online search menus. This is an unpacked engineering preview.

## Start here

[Current engineering notes and study results](docs/field-study.md) · [Fresh comparison design](bench/confirm/README.md) · [How local learning works](docs/time-and-learning.md) · [Developer setup](CONTRIBUTING.md)

This branch contains the 0.3.3 candidate. The reference is 0.2.4. Across 573 accessible applications in the earlier internship study, 0.2.4 reached 52 locally complete forms and 0.3.1 reached 54. Requiring stricter control identity and stable readbacks reduces those counts to 43 and 45. These builds were tested at different times. The 0.3.3 comparison uses a separate sample and paired visits. A local completion is a form ready for the student's own review. Remote acceptance is untested.

The engineering objective is time saved after review, corrections and handling documents. A faster run that leaves more required work needs a separate accounting. More than nine in ten supported answers can be correct while most applications still require a human decision.

## Installation

1. Extract the extension ZIP into a folder you will keep. The folder to load contains `manifest.json` directly. In the source bundle, that folder is `extension/`.
2. In desktop Chrome or Chromium 116 or later, visit `chrome://extensions`, enable **Developer mode**, choose **Load unpacked** and select that folder. Managed browsers can disallow unpacked extensions.
3. Pin Fieldwork. Open an application page you trust and click the toolbar icon. Click it again whenever the active site changes. The user gesture grants temporary access. If the page uses a cross-origin frame, open the employer’s direct application link in its own tab first.
4. Open **My profile**, enter facts or import your own JSON, review and save. Optionally select a PDF of up to 5 MB. A local text parser can populate empty contact fields. Add employment and education records in the editor or JSON. Verify current student status, graduation month and any phone country code. The profile example contains invented values. Do not enter the example on employer sites. Start with first and last name, email and phone. Add calling code and phone country for international numbers. Enter a preferred given name separately. Enter dates as year and month.
5. Review the field preview and click **Fill**. Examine the review queue, use the target icons to inspect individual controls, and rescan after changing a dependent question or advancing the page yourself. Select the intended location from the website's menu if it remains blank. Add missing education or experience rows on the form before a scan.
6. Check each answer on the actual page. Handle all declarations, account steps, applications and final submissions yourself. During a write, the extension blocks ordinary submit events it can see and stops the run. It cannot prevent direct network requests, website autosaves or browser APIs that bypass a submit event. **Stop** cancels pending work. **Undo** targets the last eligible batch of unchanged native fields across participating documents. It needs the original document and the matching action receipt. It cannot undo website saves, custom menus or uploads.

The profile and preferences live in Chrome local extension storage, without application-level encryption. Use a dedicated browser profile on shared devices. Exported JSON contains plaintext personal information. The settings button lets you clear this data. Closing the application tab discards the document's undo state. Avoid entering information on sites you do not trust. Normal use leaves the site online, so it may transmit values immediately even when you never press Submit.

## What it does

* **Policy and interpretation** use labels, accessible names, nearby headings, autocomplete metadata and typed profile facts. Contact questions about referrers, supervisors and other people are excluded. Native radio sets represent one question. Identity, location, links, current role, experience and education are supported in English with some multilingual aliases. The policy is deliberately conservative and can misinterpret unfamiliar wording.
* **Filling** prioritizes dependent controls, handles native setters and framework events, checks option identity, defers city menus until plain fields are processed and reads results back after settling. It rescans up to four passes. Repeated rows use constrained record assignments when anchors exist and profile order for empty slots. Ambiguity and missing records require review. This is heuristic, so inspect repeated rows carefully.
* **Learning** is opt-in. A family employment question with unambiguous Yes and No options gets a tentative No in the review panel. A person must explicitly confirm or correct it before writing. A remembered answer is a suggestion for 30 days, scoped by recognized platform tenant or URL path plus normalized question and choice identity. It is never an automatic declaration. Check the employer each time. Unknown simple questions can accept a user-provided answer from the panel. For eligible simple questions, use Link to profile and opt in on two separate visits. Later fills can reuse the same confirmed profile field on that site, subject to the same profile value, label and context. Undo demotes that mapping. Delete saved suggestions from the settings menu.
* **Protection** includes blank-only writes, initial preview checks in the panel, change tracking, conservative submission controls, cancellation and undo guards. Input events or a site can still trigger autosave. A readback only means that an observable value was present. It cannot establish accuracy or server acceptance.
* **Writing and documents** appear separately. Long-answer prompts that the engine identifies are held for human writing. A paid writing service could operate on this separate queue in the future. None is implemented, billed or called. PDF attachment requires an explicit action on the selected form. Production upload acceptance was not tested.
* **Data flow** runs from `panel.js` to the MV3 worker, then to `policy.js` and `engine.js` in the isolated document world. No remote JavaScript is loaded. The candidate uses activeTab and declares optional origins for test and portal access. Chrome may report the requested permissions during installation. The automated test copies pre-granted only the necessary target origin because headless worker calls lack a toolbar gesture.

* **Student decisions** give selected authorization and sponsorship questions a short review path. Focus a supported card and press Y or N, or use the buttons. The choice goes to the page immediately. Fieldwork does not learn these decisions. Check the exact wording and jurisdiction before answering.
* **Local suggestions** can use similarity between eligible prompts and confirmed links on separate pages. Enable this separately in settings. Review the suggested profile field and confirm the answer. No cross-site prediction is written silently. The saved-link tray and two-program chooser in `bench/` are separate experiments.

## Prior studies

The [0.2.x report](results/fresh/README.md) covers an earlier draw of 168 employers. The original comparison measured 0.2.1 on 127 public forms, with a supplementary French form and a separate [40-employer Workday survey](results/workday/README.md). Later fixes were checked on selected cases. See the [earlier architecture](docs/engineering.md) for design history.

### Historical tests through 0.1.1

The [real-form study](results/live/README.md), [controlled suite](results/controlled/README.md), [mail suite](mail/README.md) and [panel observations](results/panel/panel.json) contain raw data and limitations. The original held-out results remain the relevant signal for unseen employers. The retest is a regression result after inspecting the failures.

| Assessment | First frozen build | Updated build on seen cases |
| --- | ---: | ---: |
| Known blanks retained on 21 real forms | 113/134 | 118/134 |
| Known required subset | 76/92 | 79/92 |
| Forms with all known answers correct and safeguards met | 6/21 | 6/21 |
| Employer holdout subset | 47/61 | 52/61 |
| Median / p95 worker time | 3.114 / 7.612 s | 4.617 / 8.043 s |
| Controlled development forms | 26/26 | 26/26 |
| Controlled reserved forms | 28/30 | 30/30 |

The public forms were loaded live, then isolated before any test facts were entered. There were zero submissions, no post-isolation responses to new requests and no real test files attached. Location search needing a remote service accounted for 15 remaining blanks. A specialized experience question accounted for the last one. Enter role-specific experience separately when requested. A separate eight-case simulated location service validates option identity, order, ambiguity, missing state, absent results and late responses. It cannot establish production success.

All eight Workday pages required authentication. The controlled tests exercise existing repeated education and work rows with month fields. For real Workday evaluation, use an approved candidate test tenant with draft retention controls, sign in manually, open the application before using the toolbar, then compare against a separate answer key. A login page is never a successful fill. The app has no login automation. Accessible forms on other systems may require users to resolve dependencies and move between steps.

The controlled retest entered 28/28 applicant email fields correctly and preserved 30/30 other email inputs. The optional offline mail classifier scored 23/40 on a separate, freshly authored synthetic set. It cannot determine whether the application was submitted. Do not rely on it to dismiss messages. Neither the browser application nor the test suite reads or sends real email.

### Independent scoring

The evaluator uses a fixed inventory and expected values stored separately from the extension. Missing, invalid, incorrect and unstable fields are charged. A deliberately false-success worker scored zero on 90 eligible facts. The first reserved controlled run exposed two employer-location overfills. The employer holdout exposed two preferred-name errors and three missed LinkedIn fields. All five real-site issues were corrected on the repeat. No known answers regressed. Hashes and paired raw results make changes traceable. Source access means this process cannot guarantee immunity to intentional manipulation. The public sample is small and repeats templates.

The 32 synthetic option cases from the earlier Autofill Lab research are a separate historical comparison. The Fieldwork untyped matcher scores 26/32 in both orders, with zero false proposals and 12 missed answerable trials. The prior Simplify helper scores 27/32 with four false proposals and six misses. Jobright default scores 24/32 with zero false proposals and 16 misses. Those figures describe isolated option helpers. They cannot rank complete products or replace an authenticated head-to-head study.

## Reproduction

The extension runs directly from source. Offline checks require Python 3.12 and Node.js. Run the following in a virtual environment.

```sh
python -m pip install -r requirements.txt
make check
```

Install Chromium with `python -m playwright install chromium` before running `make candidate` for the installed, offline checks. Use `make report` for the earlier 0.2.x report or `python -B scripts/report.py .tmp/historical` for 0.1.1. Read [the current protocol](bench/confirm/README.md) before conducting a new online study. Verification reads the recorded observations without opening employer pages.

The versioned ZIPs in `versions/` identify exact benchmark inputs. Archiving a build does not publish it. The fresh research evidence and generation scripts are included so another engineer can verify the reported denominators and repeat the exercise without using an employer account.
