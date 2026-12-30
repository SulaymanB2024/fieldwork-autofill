# Confirming the student workflow on new openings

This study compares the archived 0.2.4 and 0.3.3 extensions. It measures website behavior on fresh applications, with a synthetic profile, zero application submissions and no human time study. Treat each population separately. The technology stack and the kinds of questions employers ask both affect completion.

| Population | Employers drawn | How to interpret it |
| --- | ---: | --- |
| Internship, new employer | 3 | Every remaining eligible employer on the three public platforms in this snapshot. Report counts. |
| New graduate, new employer | 120 | Ranked sample of 279 eligible employers. A separate check of transfer to a nearby job market. |
| Internship, returning employer | 89 | New role at an already seen employer. This checks reuse of templates, with an empty learning history. |
| Workday, new employer | 100 | Signed-out access and first guest screen only. [Separate method](workday.md). |

Use [sources.json](sources.json) and [supplement.json](supplement.json) for index revisions, exclusions and sample identities. Matching uses historical employer names and board identifiers joined across both listings. The later internship snapshot had 1,086 active postings with public platform URLs. Only three eligible unseen employer groups remained after identity and history checks. No inaccessible page may be replaced. Returning employers and graduate jobs cannot enlarge the unseen internship estimate. A different name or duplicated listing may escape the deduplication rules.

## Order and independence

1. Pin both archives, the tested extension files, the earlier observer and grader, the new adjudication and timing rules and the complete draw before the first blank visit.
2. Inspect each blank application without installing either extension. Confirm the expected host, application controls and visible final submit button. Do not click it. Only the frozen zero-control retry rule can trigger a second look. A detected HTTP 429 stops that platform in the public comparison.
3. Export prompt groups without destinations, predictions or candidate values. Review every group against the available synthetic facts. A matching label is insufficient for a decision about a particular employer. Existing answers remain protected. A required default can receive audited credit only where its value matches a fact and its meaning is confirmed.
4. Freeze the reviewed inventory, visible required flags and both schedules. Run the builds consecutively at each opening in separate profiles. The first build alternates by population and platform. The cold comparison covers all reachable applications. The click comparison uses up to 60 per population, round-robin across platforms. Its platform mix can differ from that of the full draw.
5. Keep the known-fact grades and completion checks independent of the extension's success signals. Verify the totals with a second implementation. Report [stricter identity checks](identity.md) beside the original rubric. Inaccessible pages stay in the draw. Failed visits on eligible applications remain in the denominators and earn no successful answers. Neither a fast failed attempt nor a faster answer with less work establishes a speed improvement.

A start file is created before each scheduled visit. If an attempt was interrupted, do not visit the same assignment again. The collection commands preserve the failed attempt with unknown exposure. Run only one collector at a time. If a crash leaves the empty `.running` directory, check that no equivalent collector is active before clearing that lock. Never remove an observation to repeat a result.

## Measurement boundary

Both builds use temporary test-only host grants in place of toolbar activation. The original guards block ordinary submission events. During the fact phase, network access is restricted to approved, bounded city and education menu requests. The locally generated résumé is attached only after the context goes offline. The test checks the local file input twice. It cannot test remote upload acceptance. Browser chooser fallback is kept separate from extension retention. The UI study does not attach files. Workday uses only offline first-step edits after reach is established.

The paired UI clock starts at panel document load. It includes the initial scan and one click through the result. A transient Scan action before inspection completes does not finish the preview. The two independent readbacks after blur are outside the timer. Compare the same-input, same-output pairs with no new errors and report the restricted identity subset. Publish counts of faster runs with losses, gains and omissions. Compare these direct system waits separately from the [time model](../time_saved/MODEL.md). Positive modeled time means a saving against the assumed manual workflow. Neither model nor software stopwatch measures an applicant's time to submission.

The panel requires the locked resolved address and an observed zero guard count at each check. A [stop receipt](../guard_receipt/README.md) records the first failed check before dispatch. An unresolved label indicates insufficient evidence. The separate worker and blank drivers keep their original checks and report coarser reasons. All checks remain in effect even when only a query or fragment changed.

## Verification

Use assertions, a compatible Playwright install and the Python environment described in [CONTRIBUTING.md](../../CONTRIBUTING.md). The first two commands require the three external listings snapshots. Add `--download` to the first command to obtain missing snapshots from the pinned GitHub commits. The other verification commands operate on the recorded evidence.

```sh
python -B bench/confirm/draw.py --verify --cache ../indices
python -B bench/confirm/extra.py --verify --cache ../indices
python -B -m unittest bench.confirm.test_protocol bench.confirm.test_identity_check bench.confirm.test_draw bench.confirm.test_extra
python -B -m unittest bench.guard_receipt.test_guard_receipt bench.confirm.test_stops bench.confirm.test_judges
python -B bench/confirm/test_workday.py
python -B bench/confirm/precheck.py verify
python -B bench/confirm/judges.py verify
python -B bench/confirm/results.py --verify
python -B bench/confirm/ui.py --verify
python -B bench/confirm/workday.py verify
```

## Fresh collection only

These online commands are for an empty, newly registered study. Use separate output locations and new employer samples for any future study. Do not overwrite the frozen results. Check the fixture rehearsal first. The rehearsal only serves an intercepted page on a reserved `.invalid` origin and retains no real observations.

```sh
python -B scripts/reap.py python -B bench/confirm/rehearsal.py --candidate 0.3.3
python -B bench/confirm/precheck.py register --candidate 0.3.3
python -B scripts/reap.py python -B bench/confirm/precheck.py blank
python -B bench/confirm/judges.py assign ../masked
```

### Masked classification

Use the [fixed rubric](rubric.md) and the generated `instructions.md`. Give one packet per reviewer, first a1 to a3 and then b1 to b3. A and B independently cover all groups in different orders. Give reviewers only the masked packet and instructions. Prohibit inspecting other votes, candidate output, sites, page identifiers or attachments. Separate model contexts can still share biases. This measures agreement within a protocol. It cannot demonstrate human agreement or guarantee a correct label.

Each reviewer writes a corresponding file such as `a1-votes.json` in the external folder. All rows must be explicit. Once six ballots are complete, create the third packet.

```sh
python -B bench/confirm/judges.py audit ../masked
```

Have a new reviewer classify `c.tsv` in `c-votes.json` without seeing the previous votes. This packet contains all disagreements, all agreed named facts and credited defaults, and a deterministic one-in-twenty hash sample of other agreements. For a disagreement, use the third classification even if all three differ. For an agreement, keep the original majority and report audit disagreements. The disagreement rate describes unique masked prompts. It is not weighted by the number of openings at which they occur.

The report stores the ballots keyed by masked group ID. The verification step recomputes every decision, checks complete audit coverage and reconstructs the question inventory from the untouched blanks. The seal pins the ballot file, reviewed inventory and schedule before either build runs.

```sh
python -B bench/confirm/judges.py finalize ../masked
python -B bench/confirm/judges.py verify
python -B bench/confirm/precheck.py seal
python -B bench/confirm/precheck.py verify
python -B scripts/reap.py python -B bench/confirm/pairs.py cold
python -B bench/confirm/results.py --write
python -B scripts/reap.py python -B bench/confirm/pairs.py panel
python -B bench/confirm/ui.py --write
```
