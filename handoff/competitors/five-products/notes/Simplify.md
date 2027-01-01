# Simplify Copilot · 3.1.20

**Most useful pattern** — Split known profile data and employer questions into two passes over the same form. Keep separate records for a match, a write attempt and completion of the enclosing group. A two-job work history is an effective stress case because each employer row may create, remove or remount controls for the next one. [S07] [S09] [S12] [S20]

## Execution map

1. **Choose the rules.** The content side requests configuration from the background with a two-second race. If it receives no usable response it can try a stored value, also with a two-second race. Missing core sections lead to the packaged configuration. The large local JSON asset is essential to understanding this release. Live configuration may differ. [S03] [S04]
2. **Recognize the page.** The matcher checks excluded paths, URL patterns, optional identity requirements and, for some adapters, a rendered container. Embedded DOM patterns can provide an alternative match. The first successful branch breaks the scan. A broad rule can therefore compete with a more specific one. [S06]
3. **Discover fields.** The mapped pass combines profile data with configured paths. The tracked pass uses field, label, input and option paths. The passes share maps of fields, status and DOM ownership. Native select options can be discovered even when their path was omitted. A memo used during this scan is invalidated by a mutation observer. [S07] [S08] [S10]
4. **Start filling.** One entry point is the keyboard command. The background asks frame 0 to trigger filling. The listener checks if a fill is underway, or calls the fill function for all keys with progress enabled and the continuous-fill setting. Recognition and discovery can precede the user's command. [S01] [S02]
5. **Resolve and write.** Mapped fields can use projected profile values, transformation tables and action sequences. Tracked questions can travel through Copilot. Both paths require a still-relevant field when a result arrives. The explicit late-answer checks described below have conditional coverage. [S08] [S09] [S19] [S21] [S25]
6. **Report the result.** The writer records a status returned by the selected method or counts a successful return as filled. A falsy outcome can raise a confirmation error. Group-level completion has a separate guard. A filled indicator alone does not establish that a site accepted or persisted a value. [S19] [S20]

## What is in the configuration

The packaged `remoteConfig.json` is about 61 MiB. Its `ATS` object contains 166 keys. Counting only entries with nonempty `inputSelectors` gives 159, of which 155 also have nonempty URL lists. Across the object there are 2,302 top-level mapped selector entries, plus 264 tracked selector definitions across 77 entries. These counts exclude nested tuple expansion. The object includes variants, constants and page-specific adaptations, so the totals cannot be used as a count of tested platforms. [S05]

| Packaged rule key | Top-level mapped entries | Tracked selector definitions |
|---|---:|---:|
| Greenhouse | 62 | 24 |
| Workday | 51 | 4 |
| ICIMS | 47 | 14 |
| Lever | 42 | 3 |
| AshbyHQ | 39 | 4 |
| SmartRecruiters | 25 | 7 |
| LinkedIn | 6 | 2 |
| Indeed | 4 | 2 |

To reproduce the table, take the lengths of the two arrays `inputSelectors` and `trackedInputSelectors` for each named key under `ATS`. A single tracked selector may discover many questions. [S05]

## Two concrete traces

### Workday · repeated employment and long menus

- The packaged rule defaults to React and sets 10 ms for individual fields and 40 ms for groups. These are scheduling inputs. They do not establish actual speed. Its first-name rule looks for a text field nested under a legal first-name container identified with automation attributes. Its experience array describes add, remove-extra, confirm-added and row-container paths, with nested selectors for fields such as job title. [S11]
- The scanner recognizes a Workday-specific experience group and can switch on both extra-entry claiming and per-entry rediscovery. It builds indexed paths and includes a Workday scope and row identifier in the group hash when available. This helps distinguish rows after the UI changes. The presence of a remove path does not establish that a user’s entries will be removed. [S12]
- The packaged **manual** skill group references a paged option finder. That method lowercases and normalizes whitespace, prefers exact matches and also accepts certain allowlisted parenthetical suffixes. It checks for an already selected option. It can inspect up to 16 pages, moving by approximately 90% of the visible height and waiting for the option signature to change. An abort, a nearly exhausted deadline or lack of scroll progress can cut the search short. The method can return a skip. This is a bounded strategy for virtualized menus, with no guarantee of exhaustive coverage. [S11] [S18]

### Greenhouse · stale state and duplicate questions

- The fallback contains URL and embedded patterns, a required container and alternate first-name paths using IDs, names and control-type constraints. It flags stale invalid states. One advance check passes that flag as an instruction to disregard the invalid marker. Other checks remain, so this branch cannot tell us that advancement succeeds. [S13] [S14]
- For repeated question text, the tracked scan derives a label key and adds an occurrence suffix from the second instance onward. That separates two identically worded questions during a scan. A newly inserted question can shift those ordinals, so the number alone is a poor long-lived identifier. [S10]

## Local decisions and remote work

**Mapped fields.** A path template receives the value, candidate value mappings, nested indexes and lengths. The matcher can try fallback substitutions and check visibility when configured. It records a field key, a projected value, the frame URL, an element hash, and separate required, fillable and manual flags. This allows the UI to expose a recognized field even when there is insufficient profile data to fill it. [S08] [S09]

**Questions.** The packaged `copilotAnswerUnifiedEnabled` switch is true. Client code supports both unified and legacy requests. The unified builder distinguishes selection, open-ended and text modes. Inputs include label, required status, section, form context, job metadata and answer policy. Selection mode normally needs options, with an explicit exception for pending options. This is evidence of a remote decision boundary. It does not reveal the remote model, prompts, retrieval process or answer quality. [S05] [S21] [S22]

**Partial failures.** The unified background path splits requests into groups of 20 and launches them concurrently. A failed request can be retried once, with a bounded delay for some responses. It checks batch response length. Where some batches succeed, it can separately retry individual slots marked as internal errors in returned batches. Failed whole batches are distinguished from those individual slots. [S23]

**Late answers.** When the caller preserves user edits, an answer can be dropped if the field vanished, its edit marker changed, it already has an answer, its label, section or context changed, or its option list no longer agrees in length and order. The caller defaults this preservation flag to false on the path examined. It is unsafe to infer universal protection. [S24] [S25]

## Writing and verification

The React writer routes explicit events and file controls separately. For ordinary React controls it can ask a page-side handler to write, and correlates replies with the field key and attempt ID. The page-side select branch sets the value and runs focus, click, input, change and blur interactions. A missing React handler can lead to a DOM fallback when the only-if-empty restriction does not apply. [S15] [S16] [S17]

The main writer combines configured and action-specific timing with a 30-second minimum for designated file methods. It uses a four-second default when no other budget is specified. One native select path can wait up to 2.5 seconds for options using a mutation observer. A group expected to save but lacking confirmation can hold completion even when all fillable entries were handled. [S19] [S20]

## Design implications and verification cases

These are independent recommendations derived from the observations above.

| Design decision | Failure to test | Expected behavior |
|---|---|---|
| Version the rules and preserve the active rule identifier in each run | A fallback and a newer rule match the same page differently | Reproduce the decision from the recorded configuration version. |
| Associate field identity with section, row, question and revision | Insert another identical question while an answer is in flight | Reject a response that no longer identifies one unchanged field. |
| Verify controls after the next render and again at group save | Employer row appears filled, then disappears on save | Keep the row unresolved and preserve other completed rows. |
| Separate policy decisions from mechanical success | User declines to fill a sensitive question | Report an intentional skip without guessing or counting it as an accurate answer. |
| Cap menu traversal and validate the resulting selection | Similar skill names span multiple virtual pages | Select only an approved match and leave an ambiguous choice for review. |

No extension code was run, no backend calls were made and no live form success rate was measured in this analysis.
