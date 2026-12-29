# Mandatory workload calculator

From the repository root, use Python 3.10 or later. The calculator reads only the earlier 127-employer oracle and its historical study. It needs no packages, network or browser.

```sh
python -B -m unittest bench.coverage.test_coverage
python -B bench/coverage/calculate.py
```

The second command verifies both checked-in reports exactly. Append `--write` to regenerate them, including source hashes. See [the audit](../../results/coverage/README.md) for assumptions and interpretation.

## Reuse

```python
from bench.coverage.topics import classify, classify_form

topic = classify({"label": "Do you require sponsorship?", "type": "radio"})
items = classify_form(ordered_fields)
required = [x for x in items if x["required"]]
```

Pass a full inventory in source order, including optional headings if available. The output index is zero-based. The classifier reads `label`, `type` or `kind`, `combo`, a Boolean `required`, and an optional source `category` of `known`, `review`, `essay` or `file`. A supplied known or essay designation is authoritative. File controls can also be identified by type. Missing categories otherwise default to lexical review. A label-only call lacks the evidence needed to distinguish supported facts from new work. Supply the source category for comparisons across studies. Choose `label_limit` to match the source cap or pass `None` for uncapped labels.

Each field receives one diagnostic topic, one reporting panel, caution flags and an optional candidate UI experiment. The classifier has no answers, confidence estimates, page identifiers, handling permissions or write logic. Flags are incomplete lexical warnings. Read the actual prompt and options before interpreting a proposed review action.

To analyze a new population, classify its own inventory separately. The historical calculator reconciles its fixed inputs and fails on discrepancies. It joins required known controls by page and UID, checks the required-gap multiset by caption, key and original category, checks known status counts, and verifies official denominators. The gap list lacks UIDs, so the calculator never arbitrarily assigns an unexpected change to one of several identical captions.
