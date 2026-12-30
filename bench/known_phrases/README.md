# Three missed prompt families

This is a local candidate for future study. The archived build is unchanged. A collaborator supplied three plain English prompts. The original 0.3.3 classifier refused all three on the authored one-control fixtures.

| Prompt | Evidence required by this experiment |
| --- | --- |
| Who is your current or most recent employer? | One explicit current company without a history, or a unique timeline with no conflicting current-company entry. |
| If you are in the US, which city and state do you live in? | Current residence country matches the US, city is present and state maps to a US state or DC. The profile country describes where the student currently lives. Travel, a mailing address or a legal status cannot establish this. |
| Please choose the country where you currently live. | A supplied current country. A native list must have exactly one matching option. |

Acceptance is limited to whole prompts in ordinary text controls and a native country list. Existing answers, record-bound fields and other people's details are excluded. The prototype calls the existing policy on the corresponding direct wording. Section titles and ownership are checked again on use. The first test run exposed three unwanted answers under “Employer information” because the engine's general heading search did not retain that heading. The new code also checks preceding headings observed on that traversal for these three phrases.

Run `node bench/known_phrases/check.cjs --verify results/known_phrases/contracts.json`. The one-control double uses the prompt extraction, permission, profile, chronology and selection logic from a temporary engine copy. It does not type into a website. Across 169 constructed cases, 27 required the supplied answer and 142 required abstention. These examples were constructed from known misses. Their proportions cannot predict prevalence or accuracy on fresh applications.

## Installed comparison and calling codes

A separate check found the original variant could select “United States (+1)” under a residence question. The archived country comparison can strip a dialing code because some phone controls use country names. For this experiment the list itself now blocks the match when an option includes a calling code or phone prefix. `guarded.cjs` verifies the first variant's engine digest before adding the extra check. `guarded-check.cjs` covers the original 169 cases and 16 option orders, including phone codes in visible labels and option values.

```sh
node bench/known_phrases/guarded-check.cjs
python -B scripts/reap.py python -B bench/known_phrases/installed.py --out .tmp/phrases.json
python -B bench/known_phrases/installed.py --verify .tmp/phrases.json
```

The installed study alternates the first build across 32 synthetic applications. The candidate includes the calling-code check. The fixture records every standard input event and reads control values and selected option labels after blur and again 300 ms later. Existing answers are introduced after preview. A transient change to a negative control is a failure even if it ends blank. Error counts are retained regardless of which build produced them. No trial is a measurement of third-party website performance.
