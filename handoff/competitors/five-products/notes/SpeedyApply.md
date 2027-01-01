# SpeedyApply · 2.29.0

**Start with the local question matcher.** This is the clearest of the five examples of an inspectable rule for an employer question. The code exposes the order of candidate answers, thresholds, how a fixed list of options constrains a response and how the browser remembers corrections. A separate remote drafting control exists. The two paths have different costs and failure modes.

## How a run starts

The main content script asks for settings and exits if disabled. It takes the first entry whose URL pattern matches or whose selector exists. The inspected table has 28 entries, including selectors for embedded forms and two ways to recognize the Eightfold entry. That is a dispatch count. Each entry can implement multiple layouts, and an entry alone establishes no level of support. A matching child frame requests a profile through the background relay. The top frame can supply it and receive status updates. [P01] [P02] [P03] [P30]

The script uses several different waits. A CSS helper checks immediately and subscribes to subtree changes. A common XPath helper polls on animation frames until a match, with no visible deadline in that helper. A second XPath helper has a configurable time limit and retry count. A changed selector can leave a caller waiting even if another branch of the form completes. A shared deadline and cancellation on page change would bound that cost. [P13] [P14] [P31]

## Question resolution, step by step

1. **Read a form-specific record.** One Greenhouse layout extracts container text and native option text. Workday reads rich text, opens a listbox via its control relationship, excludes the placeholder and dismisses the menu. Both pass a list of questions and available options to the same decision routine. [P06] [P24]
2. **Construct candidate answers.** Profile-derived rules come first, followed by locally stored responses. Age uses a threshold of two matching terms and a comparison to 18. A US eligibility rule looks for one of several authorization phrases. A sponsorship rule requires both the sponsorship term and a need or require term. Other rules include portfolio, LinkedIn and signature prompts. [P07] [P08] [P28]
3. **Select a rule.** The matcher lowercases and trims the question, checks exclusion phrases and counts contained keyword strings against the configured threshold. It returns the first qualifying rule with a usable response. This is ordered selection, so a built-in rule can win over a later saved correction. [P09]
4. **Constrain the response.** With no options, keep the response. Otherwise try equality after case, whitespace-edge and punctuation normalization. If that fails, tokenize, discard certain short words and count shared unique terms. The largest positive overlap wins. Equal scores leave the earlier option in place. Zero overlap gives no winner. [P09] [P10]
5. **Apply by original index.** The Workday questionnaire path reconstructs an indexed field locator, tries a text-like input then a menu, and remembers indexes that returned a truthy result. A new conditional question inserted above the target can change the meaning of that index. [P06] [P11] [P12]

**Counterexample to test.** A question asking whether the applicant is authorized to work in Canada contains a phrase in the US eligibility rule. The observed rule itself does not require that the country match. The same candidate can have different eligibility in each country. Another example is “Do you require sponsorship?” versus “Can you work without sponsorship?” Word overlap does not resolve polarity. These are static risk cases. No live answers were generated.

## Two platform traces

| Stage | Workday | Greenhouse |
|---|---|---|
| Route | Waits for markers for contact, experience, primary or secondary questions, disclosures and review. Several variants share handlers. [P04] [P05] | Watches two distinct form roots. Each branch has its own basic, education, history, question and upload routines. [P22] |
| Write | Common helper sends keyboard events around a value assignment. A Workday writer additionally calls the native input or textarea setter, sends bubbling events and can blur. For a listbox, wait through an initial placeholder and try exact text before an optional substring. [P11] [P12] [P25] | One question branch tries a text field or textarea first, then a native select. It retains answered indexes. [P24] |
| Files and history | The experience step sequences employment, education, résumé, language, skills and websites. Employment checks indexed rows before adding. The file routine clicks existing delete controls before attempting replacement. Preserve existing attachments until the replacement is confirmed in a new design. [P15] [P16] [P27] | In the first layout a résumé handoff precedes history. In the second, uploading follows questions and history. Ordering varies even within the same ATS. [P22] |
| Finish | Error markers can switch status to manual completion. Optional navigation and review submission are separate settings. [P04] [P23] | One branch sets completion before its required-field error watcher reports back. Completion can therefore be optimistic. [P22] |

## Learning and drafting

**Remembered answers.** When enabled on the Workday questionnaire, a click listener gathers answers outside the set already marked as handled. It waits up to five seconds for the step to disappear before sending the results. The background discards some placeholder strings, deduplicates terms and sorts them to form an order-insensitive key. It updates or inserts the response locally. A separate eligible sync path sends new records in batches of up to 100. Navigation establishes a transition, without proving the answer was correct. Corrections to an already handled index can be excluded by this path. [P06] [P17] [P18] [P19] [P26]

**Drafts.** A control attached beside a textarea takes nearby prompt text and optional extra context. A background request can include a profile ID, job title and description, URL and response preferences. The client handles streamed updates and signals changes to the textarea. Server-side instructions, model and quality remain unknown. [P20] [P21] [P29]

## What to take forward

Reuse the separation between site readers, local facts and optional prose generation. Before considering a saved answer, require compatible country, meaning, units, effective date and option identity. Preserve negation and technical symbols. Reject ties and route authorization, sponsorship, consent and signature to applicant review. Invalidate pending writes on edits and row changes. Store a correction only when the applicant confirms its scope.
