# Careerflow AI · 2.20.14

**What stands out.** Careerflow separates two jobs that often get tangled together. Site configuration tells the extension where to look. A chain of answer handlers decides which candidate fact to use. Both paths converge on the same small set of native form writers. The most reusable idea is carrying the origin of an answer through that pipeline. The key tradeoff is that a handler finding an answer says little about whether the page accepted it. [C07] [C13] [C18] [C21]

## Execution map

| Stage | Observed behavior |
|---|---|
| Choose a form | Refresh stale or absent form definitions using an expected version. Match each pattern against the host URL after expanding asterisks. Store the chosen definition and look for configured submit controls. [C01] [C02] |
| Start a run | The panel command announces start, checks for a stored selector, calls the form population routine and reports completion or error. This check is a truthiness test. An empty object can pass it. [C03] [C02] |
| Prepare data | An hour-based expiry check also considers changes of institute user ID. Refresh missing or expired mapping tables. Combine available profile, role, LinkedIn, questionnaire and location data. Request previous answers in label and structured forms, with an empty-map fallback on failure. [C04] [C05] [C06] |
| Choose an extraction route | A truthy `fillBasicData` selects the structured route. Otherwise use question containers and labels. [C07] |
| Write | Collect field references first, handle a selected résumé if applicable, then visit resolved questions sequentially and dispatch to native writers. [C10] [C17] [C19] [C20] [C21] |
| Capture later changes | A separate listener on configured submit buttons collects form data when clicked. This is distinct from the panel's fill-complete event. [C24] [C25] |

### Route A · CSS containers and question categories

1. Query the first configured question-container selector. Within each container, use the first label selector and field selector. Read the first label's visible text, with child-node fallbacks. Create a question record when a label is available. Preserve raw and cleaned text, node references, mappings and candidate data. [C08] [C09] [C10]
2. Batch cleaned labels for a category lookup. The cleaning helper at content-script lines 165798–165803 strips punctuation, underscores and non-ASCII letters as a consequence of its JavaScript word-character rule, then lowercases and trims. A sponsorship question is further shortened at the first “ at ”. The client posts keys and joins returned category names to the question records by transformed text. This happens before the per-question handler chain, even when history might supply the answer. The server's classifier is unknown. [C10] [C11] [C12]
3. **Resolve by priority.** Unless disabled by institute policy, first seek a previous response by case-insensitive, trimmed label. Fall back to a second comparison that replaces required-field markers and collapses whitespace. Next, use the returned category to read a profile property, optionally translating the stored value through an answer table. Last, compare a configured CSS match's parent with the first field node and try mapped profile paths. The chain stops at a resolved question. A subsequent failed DOM write does not restart that chain here. [C13] [C14] [C15] [C16] [C20]
4. **A concrete edge case.** Two work-history sections can both ask for “Company”. The lookup table holds one record per cleaned key, so the later record replaces the earlier one for category assignment. Either record may still resolve another way. Preserve a stable section and occurrence ID when deduplicating remote requests. [C11] [C13]

### Route B · Named fields and nested sections

A serialized selector array describes field names and XPath candidates. The extractor treats résumé fields separately, can click an add-section control, and walks nested input selectors with a root section name. It can also invoke a configured clear-profile action. Saved responses are found through section and field maps. Profile paths serve as the fallback. The code calls this branch `SimplifySelector`. That internal name alone establishes neither a relationship to Simplify nor the provenance of the configuration. [C17] [C18] [C13]

**ATS example.** A separate Lever-specific branch recognizes an application URL and removes the trailing apply segment to load listing context in an iframe. This is evidence of job-context handling. The actual fill configuration is fetched separately, so a hardcoded Lever branch cannot establish live field coverage for Lever, Workday or Greenhouse. [C26] [C01]

## What counts as success?

| Control | Observed write | Engineering implication |
|---|---|---|
| Text or textarea | For ordinary empty values, set the property and attribute, emit bubbling input, change and blur events, and mark a parent. [C23] | A mark records an attempted value. A controlled component can later restore its original state. |
| Native select | Only try index zero. Compare lowercased value, displayed text or text prefix. Assign the selected index and dispatch change for each match in the current scan. [C21] [C22] | Index zero can be intentional. “No” followed by “No preference” can yield two matches and the latter can win. This is a static prediction. |
| Grouped choices | Skip already checked groups. The helper immediately before the dropdown writer checks the first equal or prefix-matching option and returns. [C21] [C22] | A list of candidate values does not imply multi-select support. Verify selected sets explicitly. |
| Résumé | The upload helper excludes the `careerflowResume` type on this path. It obtains a blob, constructs a file, assigns a file list and dispatches change. When configured, poll an XPath every 200 ms and resolve after at most 30 seconds of polling. [C19] | Both finding the marker and reaching the timeout resolve the wait. Treat a timeout as unverified. The blob request is outside that polling limit. |

The main writer pauses **100 ms per resolved question** for presentation. Twenty resolved questions imply about two seconds of scheduled pauses alone, even if every native write is cheap. This is arithmetic from the loop, not a measured application time. Several local exceptions are caught, and the writer returns no per-field acceptance record. A completed run cannot establish accuracy. [C20] [C21] [C03]

## Data boundary and design conclusions

The submit-click handler gathers configured values. The feedback path can include a cleaned URL, a form snapshot or body fallback, answer maps and an institute policy flag. It replaces HTML over 800,000 bytes with a placeholder. That limit applies to the HTML part. A click can precede client-side validation. Static inspection establishes a request path, without establishing transmission in any specific session, retention, training use or ATS acceptance. [C24] [C25]

- **Keep** versioned site definitions and carry the evidence for each answer into review. Separate DOM location, answer selection and write confirmation.
- **Change** the ordering for ambiguous history. Treat remembered answers as scoped suggestions when the section, employer, country or option set changes. Keep pronouns separate from gender and never infer a sensitive answer from a related profile property. The category table here explicitly consults the gender path for pronouns. [C15]
- **Measure** accepted values after a rerender, user edits after filling and explicit confirmation. Avoid retaining raw form HTML for this purpose. Prefer minimal, opt-in correction records.
- **Test first** duplicate labels, two prefix-compatible options, an intentional index-zero selection, a controlled input that reverts and an upload without a completion marker. These cases distinguish an apparently finished run from durable, correct values.
