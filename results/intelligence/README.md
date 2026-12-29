# Learning a profile key from past corrections

On a synthetic test with 72 new prompts, the local ranker suggested 39 correct profile keys after two teaching pages and 48 after three. The first page alone produced zero proposals. There were no incorrect proposals on this small set. Every proposal still requires review and a separate confirmation. This study measures key suggestions. It supplies no estimate of accepted suggestions, faster applications or successful submissions.

[Question-level data](study.json) · [Timings](timing.json) · [Prior application counts](opportunities.json) · [Fixtures](../../bench/intelligence/cases.cjs) · [Model](../../extension/intelligence.js)

## What gets remembered

Enable local suggestions separately. A user must choose a profile link, remember it and confirm a successful write. Automatic fills, scans and proposals never add evidence. Selecting Review suggestion edits only a draft. The proposal leaves both saving and future autofill unchecked. Only the separate exact-site rules can authorize later autofill.

Existing saved answers live in local extension storage and can include the label, site and personal answer. Cross-site learning adds only a format version, the control kind and one expiration per approved visit. It stores no other copies of page text, answers, sites or profile values. Visits before opt-in receive no weight. Each confirmation expires independently after 30 days. Editing a linked value, forgetting a site mapping, undoing the linked write or turning local suggestions off removes its contribution. A corrected key needs fresh evidence.

At render time the extension rebuilds a small classifier from at most 100 live associations. Only a closed English vocabulary reaches its sparse features. The model contains profile key names, feature weights and opaque document IDs for deduplicating votes. It uses no model server, downloads or telemetry. Existing records are plaintext in the browser. A reload can count as a new document.

## Decision rule

Only a blank, unsaved, eligible text, email, telephone or URL input can receive a proposal. A label must describe one simple topic. Known form context, visible labels, nearby headings, hints and accessibility metadata can veto the match. The gate excludes other people, personal decisions, legal claims, free writing, incompatible controls, mixed topics and unknown vocabulary. A custom control or misleading context can still escape detection.

Each confirmed label contributes three normalized sparse vectors. Concept aliases carry 50% of the similarity weight, exact words and ordered word pairs 35%, and character trigrams 15%. Common terms receive less weight based on the distinct approved label patterns. Each document can contribute at most one matching example per key. The current document is excluded. Personal and academic inbox examples are kept separate.

The best two independent similarities must each reach 0.43 and average at least 0.57. Their mean must beat the strongest opposing example by at least 0.15. An unresolved correction can veto a match. Ties abstain. Similarity is a ranking score with no probability interpretation.

These gates were checked against 24 development prompts and 32 negative controls before the assessment. They yielded 18 correct proposals among 22 eligible positives with zero false proposals. Looser settings in the same sweep admitted two more answers. The chosen threshold requires stronger evidence than a bare synonym match. The controls were too small to establish a population error rate.

## Assessment

The same developer wrote the synthetic fixtures and the model. The questionnaire was frozen before implementing the scorer. It uses fictional employers and a single invented profile. Three teaching documents each attempted one explicit association per field type across 12 types. An upstream rule already recognized one prompt, leaving 35 eligible associations. The assessment used six unseen tenant names, all-text controls, and no exact normalized training or validation labels. Template structure and vocabulary overlap intentionally. This development study holds out wording. Independently sampled employers would be needed to assess transfer.

| Method | Correct keys of 72 | Wrong keys | Proposals on 115 controls |
| --- | ---: | ---: | ---: |
| Frozen 0.2.4 exact-site memory | 0 | 0 | 0 |
| Model without opt-in | 0 | 0 | 0 |
| Words and bigrams | 28 | 0 | 0 |
| Character trigrams | 36 | 0 | 0 |
| Concept aliases alone | 55 | 0 | 0 |
| Without character trigrams | 53 | 0 | 0 |
| Without inverse document frequency | 47 | 0 | 0 |
| One-document gate | 51 | 0 | 0 |
| Full model | 48 | 0 | 0 |

The prior exact-site method should abstain on new tenants. Its zero counts only learned suggestions. Existing policy matches are outside this comparison. Seven of 72 prompts were unavailable to the prior learning mechanism. The full model covered 48 of the remaining 65. Of 20 with familiar content tokens, 19 received correct suggestions. Of 38 with a new sequence of content tokens, 29 received correct suggestions. Fourteen prompts failed upstream or vocabulary screening. No failed case was dropped.

The 115 controls include 105 unsupported or sensitive prompts and 10 examples of five untaught keys. A separate 240-case stress test inserted conflicting hints, groups or section labels into 12 familiar questions. No proposal appeared. Forcing all 355 controls past the upstream classifier still produced no proposals. Four reached the ranker.

Concept aliases alone covered more examples than the full model. In a supplementary test written after that result, four distinct prompts used different destinations within two coarse concepts. The full model and the version without trigrams distinguished all four, while aliases alone abstained on all four. This small follow-up motivated further testing of simpler models. It does not establish a benefit for the trigram component.

Changing the user's chosen homepage and portfolio keys consistently swapped all six suggestions made on the 12 link prompts. Swapping only the first of three teaching sessions lowered coverage to five correct keys. Swapping two produced one wrong suggestion relative to the original preference. Repeated mistakes can teach the wrong preference. Independent confirmation and deletion remain important.

## Local cost

A stress test used 100 saved associations with six independent confirmations each, all URL controls. Additional serialized metadata occupied 11,501 bytes. The median fit took 1.28 ms, a single prediction 0.08 ms and 24 predictions on one fitted model 3.20 ms. Corresponding p95 times were 34.66, 3.19 and 57.16 ms on a shared Linux worker. The test used repeated patterns. Browser rendering, DOM scanning, storage and the cost of reading the proposal are excluded. A performance refactor grouped duplicate vectors after the first assessment. Every original terminal outcome and score was verified unchanged.

## Additional opportunities from the earlier 127 public forms

The pinned 0.2.1 data contain 103 required standalone résumé labels. Of these, 68 forms had just one file input in total. A distinct button naming the destination and the exact stored PDF could combine Fill and Attach on explicitly approved pages. Preserve a fill-only action. Never send a mixed-purpose upload, silently replace an attachment or promise to undo a website upload. Twelve forms lacked only a required résumé. Even universal successful uploads would have raised the mandatory count from 6 to at most 18 of 127 under that rubric. Actual uploads were untested.

Education accounts for 47 of 82 known misses, including four unobserved items. Of 43 observed misses, 39 were mandatory. Among 17 blank GPA or graduation controls there were 11 comboboxes, three radio groups, two native selects and one text field. Match only explicit date precision, a compatible grading scale and a single supported option. A student flag cannot establish discipline-specific eligibility. Among 42 valid Greenhouse trials, median worker time was 8,596 ms on 22 pages with academic responses versus 4,308 ms on 20 without. Form complexity and network behavior confound that comparison.

There were 546 mandatory review questions across 107 forms and 51 mandatory writing items across 29. These groups can overlap. Their counts are not estimates of safe autofill opportunities.

## Reproduction

Use Node 20 or later and unzip in the repository root. The historical policy and learning sources are read from versions/0.2.4.zip and checked against fixed hashes.

```sh
node bench/intelligence/check.cjs
node bench/intelligence/run.cjs --verify
node bench/intelligence/opportunities.cjs
node bench/intelligence/run.cjs --time
```

The first three commands check behavior, replay deterministic outcomes and verify the historical counts. The final command measures latency without changing the recorded runs. Passing --write to the study or opportunity script replaces its stored output.

[Prior design review](../../docs/design-evidence.json) provided the ideas of scoped abstention from kledawson/job-autofill, correction filtering from aprameyak/applyfill, separate evidence and readable prompts from ritsth/job-autofill-extension, profile-key classification from saif-siddiqui06/job-application-autofill and bounded evidence from offlyn-ai/offlyn-apply. The local feature representation, model and fixtures here are original.
