# Huntr · 2.0.45

**Study the field specification.** Huntr's client treats a form as instructions that a small interpreter can execute. A strategy tells it where the form lives, how a candidate value should change, which control to operate and how to repeat a section. That separation lets a maintainer change a selector without rewriting an upload handler. Whether that happens quickly in production depends on the remote definitions.

## From a job page to a fill

| Stage | Observed behavior | Engineering consequence |
|---|---|---|
| Load | The background loader requests application autofill definitions. The content script examines strategies in order, returning on a URL substring, one of several substrings, or a present CSS selector. [H01] [H02] | An early broad match can hide a more specific strategy. Log the chosen rule and competing matches. |
| Detect | Page parsing and application-field discovery run together. The UI stores both a parsed job and present application elements, and can open the autofill prompt based on field presence. [H03] | A job listing and a fillable application are separate states. A job description alone is insufficient. |
| Watch | For a configured watch target, the setup path checks every three seconds for a missing observer. The observer watches child-list and attribute mutations and coalesces callbacks with a shared flag and 600 ms timer. [H19] [H20] | Two targets changing in the same window can compete for that callback. Recheck all dirty targets together. |
| Locate | For a configured embedded application, find a child frame whose URL contains the supplied fragment, inject the dedicated bundle and ask it to parse. That bundle handles parse and fill as distinct messages. [H04] [H05] [H06] | A frame reload can invalidate discovery. Bind each run to a document generation and reacquire the frame before a write. |
| Fill and report | The UI invokes a local interpreter or sends the profile and strategy to the frame. Results become a details list with ordinary fields and nested groups. [H21] [H22] | The details UI shows what the interpreter reported. Its meaning depends on the handler. |

## The field contract

The main writer reads a semantic field type, candidate path, optional constant, input type, CSS locator, transform list and post-input delay. It searches within a supplied container for a repeated row or resolves a top-level selector. Resolution uses a truthy constant before a nested profile lookup. A literal false or zero can therefore fall through. A new implementation should distinguish missing, false, zero, and an explicit refusal to answer. [H07]

In the frame version a template can inject the running value into a string. A named map instead receives the original value. Composition order therefore matters. A Workday mapping collapses both a Bachelor of Engineering and a Bachelor of Science to the same abbreviation. An iCIMS mapping converts annual and hourly pay intervals into display abbreviations. The first conversion can discard a meaningful difference, while the second changes presentation. Preserve the source fact and ask before substituting a different qualification. [H08] [H09]

**Repeatable records.** For a history array, the interpreter looks for the container at the current index. If needed it uses an add-first control and waits. It fills the inner fields against that row's object, adds a row only if another profile record remains and a container is missing, then waits for the next index. The default predicate helper retries 50 times at 200 ms intervals, roughly ten seconds plus scheduling. Field execution within a list is sequential. The flat list and group chain start separately and join at the end. This does not guarantee a flat field such as country finishes before a dependent group begins. [H17] [H18] [H25]

## What a successful handler means

| Example | What the frame handler actually checks |
|---|---|
| Native select | The helper prefers a case-insensitive exact text match. Until then it retains a substring candidate, which a later partial match can replace. A missing match can still resolve the select promise. A matched option with an empty value can return without settling it. [H10] [H11] |
| Workday menu | Open the popup, wait 100 ms, match option text, take the parent's data value and signal text, input, change and blur on the paired input. That is evidence of a write attempt. [H12] |
| iCIMS search | Populate the search input and emit events, wait three seconds, click exact text matches and resolve. Empty results need a separate check. [H13] |
| iCIMS résumé | After assigning a file and signaling change, poll for the filename in the UI. This is stronger local evidence than dispatching change alone. A filename still cannot prove backend persistence. [H14] |
| SmartRecruiters | The phone path follows two open shadow roots. The autocomplete path looks for an inner input and types there. The latter path alone does not establish selection of an underlying entity. [H15] [H16] |
| Breezy | Format a date as year-month-day, send native events and attempt additional Angular notifications when available. [H23] |

The frame accumulator appends a field after its handler resolves and retains prior results on rejection. Combine that with the select behavior and two problems become visible. A displayed success can be a no-op, and an omitted field may have no explanation. These are control-flow observations, with no measured frequency. [H11] [H24]

## What to take forward

- Give each control a typed contract with a separate acceptance predicate. For a searchable location, require both displayed text and the selected option identity. A filename marker should count as local acknowledgment.
- Treat a repeated section as an ordered reconciliation problem. Match an existing record by employer and dates before creating a new one. Position alone can overwrite an applicant's earlier work.
- Keep the definition service separate from candidate data. The packaged handlers reveal how definitions are consumed. They do not reveal which strategies the service would return for a specific user or how often the rules are updated.
- Test a missing option, an empty placeholder, an embedded form that reloads and a second experience row added after a delay. Check that each field reaches a terminal outcome even when a handler fails.
