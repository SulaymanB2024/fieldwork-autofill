# Fresh public application sample, 29 December 2026

This document covers selection, public page access and the pre-fill answer key. An accessible form counts as a page that rendered. Access alone provides no evidence that a field was filled, validated or accepted by a server.

## Population and selection

[Source listing](https://github.com/SimplifyJobs/Summer2027-Internships/blob/617d10d9fffb121c0c819d170a6b33b1dbe91dc0/.github/scripts/listings.json) from SimplifyJobs contained 19,036 records. 5,827 met the source's active and visible flags. The raw file digest, seed, URL and exclusion list are in `sources.json`. The draw in `sample.json` was fixed before visiting the sampled forms. It includes the pre-ranked extra draws marked `reserve`. **All 128 non-Workday draws are in the access denominator.** Workday follows its own gated and multi-page protocol, with 20 primary and 20 reserve URLs.

| Platform | Eligible listings after exclusions | Distinct normalized employers before cross-platform deduplication | Primary + reserve | First English confirmation | After the empty-page retry |
| --- | ---: | ---: | ---: | ---: | ---: |
| Greenhouse | 533 | 192 | 30 + 14 | 43 | 43 |
| Ashby | 370 | 201 | 30 + 14 | 38 | 44 |
| Lever | 128 | 57 | 25 + 15 | 40 | 40 |
| Workday | 1,625 | 433 | 20 + 20 | separate | separate |

`sample.py` selects recognized public ATS paths, strips tracking parameters and maps Lever and Ashby openings to their application paths. The exclusion set contains normalized employer names and board identifiers from `bench/live/panel.json`. The sampler removes accents, punctuation and common legal suffixes from those identifiers. For each platform in table order it ranks the remaining employers by the seeded SHA-256 of the platform and normalized name. A second seeded ordering picks one opening from each employer. It skips any employer or board already drawn. This reduces duplication, but subsidiaries, staffing providers and aliases can still represent related organizations.

This is a stratified employer sample. It favors platforms with fewer eligible employers relative to the listing population. The pooled figure describes this draw. It should not be generalized to the entire internship market or weighted by employer job volume. Listing activity dates, anonymous-access requirements and ATS interfaces can change between visits.

## Access accounting

`discover.py` loaded public pages using Playwright Chromium, a fresh context per page, a 1440 × 1040 viewport, blocked service workers and downloads, and the shared form submission guard. It did not provide a profile, type, upload, sign in, submit or click an application control. Network access was enabled for the public pages and their own assets. Up to five pages were open at once in discovery, with a two-page limit per platform. The navigation timeout was 36 seconds. The observer waited up to 13 seconds for a visible text or email input, then 850 ms if one appeared.

The original rule requires at least three observed controls and a visible English submit label on a recognized ATS host. Results are stored in `results/fresh/`.

* `preflight.json` retains all 128 first observations. 121 passed the English check. Five Ashby visits captured zero controls, one Ashby visit timed out while reading body text after an empty inventory, and one French Greenhouse page rendered ten controls without an English submit button.
* After empty pages appeared, `preflight-retry.json` fixed the retry rule before any retry was made. `recheck.py` performed one extra read-only visit per empty unconfirmed or error observation. Navigation and visible-input timeouts were 60 and 45 seconds with a 2.2 second settling period. The six visits ran sequentially. `preflight-rechecks.json` contains all six. No other page qualified. The original primary observations remain available for first-visit analysis.
* `preflight-resolved.json` replaces an eligible observation only if the retry met the English rule. 127 forms qualified. The first-visit and resolved inventories are different inputs. Keep both rates and keep preflight retries distinct from any fill retries.
* `localized.json` and `bench/fresh/localized-key.json` are separate exploratory evidence. FG020 had a French button reading “Envoyer ma candidature”. The initial English rule and the primary key exclude that form. The supplemental controls include eight factual prompts and two file inputs.

Elapsed discovery times include network and observer waits. Measure the extension separately.

## How to interpret the key

The key author worked from `profile.json` and the blank public inventories without inspecting the extension or its predictions. `key.py` maps direct questions and structured IDs, including distinctions between the Greenhouse phone country selector and questions about residence. `reviewed.json` contains page-specific prompt adjudications. For example, two references on FL021 ask for full names and emails that belong to other people. Those prompts require review. FA037's education section uses the same displayed label for different controls, so the key uses the control IDs, order and option types. A current student can supply the start date. End controls that depend on current-student status are left for review there.

The 128 ordered non-Workday observations were divided into blocks of 30, 30, 30, 30 and 8. Each key was fixed before the corresponding block was released for fills. Earlier blocks could be filled while later forms were still being observed. Each `keys/*.lock.json` binds the sample, profile, inventory code, key code, block observations and expected answers by digest. `oracle.json` is the union of those keys. These records check consistency within this study. Once an engineer inspects the answers or failures, later runs on these pages are regression tests. Draw a new unseen sample for a fresh estimate.

| Category | Observed controls | Detected required | Meaning |
| --- | ---: | ---: | --- |
| known | 1,011 | 697 | A direct profile fact or adjudicated deterministic combination |
| review | 1,012 | 546 | Missing, ambiguous, conditional, personal choice or sensitive declaration |
| file | 177 | 111 | Visible attachment surface, including visually hidden inputs with visible upload wrappers |
| essay | 79 | 51 | Narrative or creative response |
| preserve | 0 | 0 | Nonempty text or selection already present |
| Total | 2,279 | 1,405 | All captured controls on 127 confirmed initial forms |

Known fields remain in the denominator if the widget is hard to operate or a matching option is missing. Flexible prompts accepting several unrelated links, compound answers without a canonical value, legal or salary assertions, consent, relationships, eligibility and demographic information require review. This treats some plausible automated answers conservatively. The synthetic resume provides structured education and experience. Having those facts does not satisfy an upload widget.

105 forms had at least one required file, 108 had a required file or essay, and 121 had at least one required file, essay or review question. Only six forms had entirely known required fields in the initial inventory. Every confirmed form had at least one required factual field. These counts measure initial constraints, with no implication of application submission or approval.

`inventory.js` captures a stable prompt identifier using control type, normalized label and duplicate ordinal. It reports the raw control ID, visible label, current value, selected display evidence where available, validity, requiredness, combobox flag and up to 12 option labels. A captured grouped radio or checkbox prompt counts once when grouping can be inferred. Requiredness comes from native constraints, ARIA, label markers and platform-specific wrapper hints. Group labels can reduce to the first option, groups can split, hidden controls can evade observation, and wrapping sections can overstate requiredness. Dropdown option lists are truncated. Dynamic follow-up questions, additional steps, server validation and hidden dependencies remain outside this initial inventory. Reconcile changed controls after filling before claiming all-required completion.

## Reproduction

Run in the repo root with Python 3.10+ and assertions enabled. The first command works offline with the Python standard library. It verifies pinned files, membership, exclusions, deduplication, rechecks, block digests, keys, category counts and supplemental separation.

```sh
python -B bench/fresh/verify_sample.py
python -B bench/fresh/key.py --seal --file results/fresh/preflight-resolved.json
```

To rederive the sample from the pinned URL, run `python -B bench/fresh/sample.py`. To avoid a network fetch, append the path to the original listings JSON file. Existing artifacts must match exactly.

For a new live preflight, use a separate study directory with the same layout, a newly frozen sample, a clean temporary directory and no existing results or answer keys. Install Python Playwright and its Chromium browser. Reuse neither previous prompt overrides nor external applicant data. Run the following from the new study root. Review the blank observations, write that study's adjudications and lock its keys before running fills.

```sh
export FIELDWORK_TEMP="$(mktemp -d)"
python -B bench/fresh/discover.py
python -B bench/fresh/recheck.py
mkdir -p bench/fresh/keys results/fresh/blocks
```

The optional localized check in this study used `python -B bench/fresh/localized.py FG020` followed by `PYTHONPATH=bench/fresh python -B -c 'import localized; localized.sealFrench()'` in the same environment. That specific ID and wording only apply to this draw.
