# Do confirmed link preferences earn back the time spent teaching them?

**Recommendation. Test a simple list of profile links first. Keep learning experimental.** A single explicit pin for a particular employer and phrase can reduce repeated reading when wording changes and the student prefers a different link from the conventional one. Showing all available URLs already achieves one deliberate choice per field, with no teaching. The extra value of learning depends on how often the phrase recurs, how stable the choice is, and whether students read the alternatives in order. None of those rates were measured here.

This is an offline, synthetic decision experiment. It changes no extension files and has no browser, page write, submission, persistence, observation or network code. No people were timed. Results are modeled actions and candidate positions, with no evidence of coverage on real applications.

## The proposed interaction

For an eligible, blank, native URL field, show the exact question and the complete available profile URLs in the local panel. Each visible button would say which full URL the student is confirming. Keep the manual editor available. The ordinary path costs one confirmation. The learner offers an optional, initially unchecked action such as “For this employer, remember that ‘showcase’ means Website for 30 days.” It costs one extra action.

On the next matching phrase, the neutral pin variant shows the approved URL with a clear option to see all links. The student must still confirm every field. Selecting something else disables that hint immediately, even if the new selection later fails verification. Future visits show the unranked choices. A click on an existing recommendation never extends its lifetime.

The decision module returns only profile key names. A hypothetical trusted panel would resolve the URL from the same frozen profile revision before displaying it. No answer text from one application is reused in another. No key is selected on behalf of the user.

## What was tested

Every arm sees the same visit, fixes its offered ordering, and only then sees the intended choice. The evaluator charges each action before moving to the next visit. Each test starts empty. A site change uses an independent partition, including for the existing weighted comparator. Repeated visits are a day apart unless the schedule tests expiry.

Eight exact topics cover showcase, gallery, work examples, professional profile, networking profile, developer profile, code profile, and personal page. Only narrow changes to the request wording are accepted. For example, “Showcase URL” and “Please share your showcase URL” match. Gallery stays separate. The normal policy, academic and student classifiers, context gate, and optional model feature gate must also accept the synthetic input as a reviewable unknown. Ordinary known URLs, manual decisions and saved answers bypass this prototype.

The two aggregate schedules each contain eight independent runs of eight varied captions for one topic. In the conventional schedule the target always agrees with the rule. In the alternate schedule it consistently differs. These are deliberately extreme probes. They are not population estimates or independent observations of natural behavior.

| Strategy | Conventional actions | Conventional positions | Alternate actions | Alternate positions | Alternate URLs displayed |
| --- | ---: | ---: | ---: | ---: | ---: |
| All four in fixed order | 64 | 168 | 64 | 112 | 256 |
| All four with static rule first | 64 | 64 | 64 | 160 | 256 |
| All four with learned rank | 64 | 64 | 72 | 76 | 256 |
| One static choice, expand for others | 64 | 64 | 128 | 160 | 256 |
| Same compact UI with weighted model | 64 | 64 | 96 | 88 | 112 |
| Same compact UI with approved vocabulary | 64 | 64 | 80 | 76 | 88 |
| All four until deliberately pinned | 72 | 77 | 72 | 70 | 88 |

A position is the target's one-based index, summed across visits. This proxies a serial search. Familiar fixed positions, visual shortcuts and screen readers can change that cost dramatically. URLs displayed count each visible option once, including any expanded alternatives. All new interfaces retain 64 explicit confirmations. The learner cannot eliminate these confirmations or save typing relative to the existing profile selector. The basic UI shortcut removes navigation.

**Marginal benefit on identical interfaces.** For eight shifted visits with varied showcase wording, the compact static rule takes 16 actions. The existing weighted method behind that same compact interface takes 12. The approved vocabulary takes 10, including the first expansion and opt-in. It ties the static rule at visit two and wins at visit three. Across all eight topics the compact vocabulary costs 80 actions versus 96 weighted or 128 static. With the list already open, learning costs eight more actions than the static ordering.

**Time sensitivity.** For the alternate schedule the neutral pin consumes eight extra teaching gestures and reduces serial search by 42 positions versus fixed order. If a teaching gesture including the decision takes T seconds and each extra URL costs R seconds to inspect, estimated savings are 42R − 8T. At R = 0.10 seconds and T = 0.50 seconds this is only 0.2 seconds over 64 fields. At T = 1 second it loses 3.8 seconds. If students go directly to a familiar position, the reading gain disappears. These illustrative values exclude any additional decision, layout, focus, verification and error costs. A fixed order chosen retrospectively to optimize the alternate targets needs only 104 positions, further reducing the gain.

Against static ordering with all links open, mixing the two stable schedules with alternate fraction q gives a break-even condition of (103q − 13)R > 8T over 64 fields. Even the favorable assumptions above require more than 51% alternate preferences. Occasional returns weaken the case further.

## Counterexamples

| Eight scheduled visits | Static compact | Compact vocabulary | Neutral pin | Fixed open |
| --- | ---: | ---: | ---: | ---: |
| Same employer, alternate choice throughout | 16 | 10 | 9 | 8 |
| Same employer, rule is right throughout | 8 | 8 | 9 | 8 |
| First choice exceptional, then conventional | 9 | 11 | 10 | 8 |
| Preference changes after four visits | 12 | 11 | 10 | 8 |
| Four employers, two visits each | 16 | 16 | 12 | 8 |
| Eight employers or 31 days between visits | 16 | 24 | 16 | 8 |

These rows assume the student deliberately opts in whenever the arm offers it. Declining a pin preserves the open path. In the exceptional, alternating and changed-preference streams there is one mistaken learned ranking before suppression. The synthetic student always notices and corrects it. This is a real exposure to error, and the evaluator cannot estimate acceptance mistakes.

With identical wording and one tenant, the existing exact automatic mode also costs eight actions over eight visits under optimistic assumptions. It would cost fewer marginal actions on a ninth. Its automatic writes are solely a modeled incumbent comparator. No experimental arm grants automatic permission. The present manual profile selector costs four actions per unfamiliar question, or 32 across eight. Current weighted suggestions cost 22 for the eight varied showcase labels with two successful teaching visits. Both comparisons include different interaction designs.

## Assumptions and safety boundary

- Current panel costs are modeled from its code. Opening the details, opening the profile selector, choosing the key and confirming take four actions. A checked remember box adds one. Existing automatic mode adds its explicit checkbox on each of the first two confirmations. An exact saved match costs one, a correct weighted proposal two, and an already enabled exact automatic match zero marginal actions. Costs omit common scanning, profile setup and site navigation. A student with a URL already on the clipboard may do better.
- New interfaces charge one full-value confirmation, one expansion when a collapsed first option is wrong, and one optional approval when teaching. The neutral pin arm starts unranked. Other learned arms offer teaching only for a manual alternative to the initial rule. A default recommendation cannot train itself.
- The in-memory vocabulary belongs to one verified, opaque employer object and one frozen profile revision. The site parser must agree. The learned state has at most eight topic codes with key and expiry or a veto. No employer strings, question text, URL values or page identifiers are copied into learned entries. A single transient pending ticket holds the synthetic question snapshot. The module must be cleared on navigation and destroyed on identity, profile or permission changes.
- Ownership, visibility, uniqueness, complete context, no edits, active document, tenant authority, site ownership, revision, trusted gestures and settled independent readback are obligations of an adapter that does not exist. The prototype tests their supplied representations. The current extension panel row alone does not establish this contract. A real integration would need fresh engine checks, verification after reconciliation, and invalidation on stop, navigation, undo, deletion or edits. A site parser alone cannot prove tenancy.
- The decision module rejects unknown context, existing or saved values, non-URL controls, ambiguous ownership, duplicate URLs and unsupported labels. It never proposes answers to eligibility, consent, demographics, relationship, attestation, sponsorship, authorization or other consequential questions. Arbitrary text and other profile facts cannot be taught. A 60-second ticket is single-use. Readback requires matching confirmed and preserved proofs. A veto replaces the learned key for 30 days and forgetting deletes it.
- The synthetic controls exercise 96 accepted phrasings, 169 refusal cases, 51 stale or invalid interactions and 19 bad receipt cases. They cannot establish browser behavior, natural-language coverage or human comprehension.

## Reproduction

Run from this folder with Node.js and the 0.3.3 development source. No installation is required.

```sh
node test.cjs
node evaluate.cjs
node evaluate.cjs --csv | cmp - ../../results/phrase_memory/results.csv
```

The CSV contains 13 authored schedules plus the two 64-field aggregates. The JSON flag also includes per-topic runs and the full break-even sweep. In the CSV, open and ruleOpen expose all alternatives, adaptiveOpen reorders them, pinned starts unranked, and rule, exactRank, weightedRank and adaptive use the same compact interface. The noSave, exact, auto and weighted arms model the existing panel. Blank measurements indicate costs the panel model did not estimate.
