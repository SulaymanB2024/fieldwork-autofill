# Identity sensitivity

This standalone module adds a conservative subset of the frozen grader’s credit. It only evaluates supplied records. Run `python -B -m unittest -v test_identity_check` from this directory. All 15 tests use invented data. For offline aggregation, `python -B identity_check.py` accepts one argument object per line on standard input and prints totals and reason counts. Keep each stream to one market, phase and build.

## Integration

Call after the ordinary trial checks and grading. Pass the full resolved blank, including its fields. Preserve the original totals, and add this result in a separate property. The panel analyzer returns a reduced tuple, so use the raw trial and its original grade for this check.

```python
from identity_check import assess, summarize

graded = grade(raw | {'audit': raw.get('audit', {})}, questions)
check = assess(blank, questions, raw, graded, approvals=approved_by_page.get(blank['page_id'], {}))
```

Apply to every preflight application, including failed, guarded and deferred attempts. Use `summarize(checks)` once per group. Keep the existing full-draw denominator for any full-draw rates. Include the helper and any default-approval artifact in the frozen inputs. The existing synthetic protocol fixture needs `blank.fields` matching the sealed questions, and `combo=False` for its ordinary text readbacks.

## Interpretation

- `known` and `requiredKnown` retain the frozen denominators. `baseCorrect` and `baseEndToEnd` copy the original totals. Unmeasured or missing reads earn zero additional credit and contribute no invented field changes.
- `comparableKnown` counts known fields with an initially empty, unlocked control and the same UID, type, required state, combo status, lock, label, sublabel and file metadata across blank, before, early and final. Repeated UIDs and repeated prompts that depend on the observer's ordinal suffix are ambiguous. `correct` and `requiredCorrect` additionally require original credit, valid stable answers and applicable option evidence. Use `correct / known` for the conservative rate.
- Native selected options must appear exactly once in a complete blank menu. Truncated, redacted, multi-select and missing lists cannot prove the selected answer. Checked group defaults gain a displayed label in the live observer, so the blank group value must match and that label must remain stable. Dynamic combos require a stable nonempty selected value. The observer drops menu lists during trials. When available, complete live lists are compared ignoring order. This check cannot verify the unseen choices, hidden controls, text outside the observer's truncation limits or any server behavior.
- `matchedForm` counts forms free of identity and option issues before default approval. `stableEndToEnd` further requires original local completion. New, changed, duplicated or vanished controls anywhere in the checked snapshots block that count. A newly required UID counts once even if its requirement later vanishes. For required extension résumé attempts, both post-attachment snapshots must preserve every control, including the target. Available snapshots still contribute new-prompt diagnostics if the other read is missing. This intentionally excludes a file input replaced by filename-only UI. Optional attachment probes remain outside scope. A post-file issue removes form completion without rewriting the earlier fact count. Panel completion applies only when no required attachment remains.
- `auditedEndToEnd` is the subset where all required preserved defaults are also independently approved. Before either build runs, bind the page-specific UID to the exact intended displayed answer, using the synthetic profile and blank evidence. Use the selected label when present, otherwise the raw value. Do not infer approval just because the form had a default. A missing approval leaves the stable count intact and withholds audited completion. This is evidence of local readiness only.
- `exclusions` count affected controls or failed visits. Reasons can overlap. They are diagnostics, so adding them does not give the number of failed forms.
