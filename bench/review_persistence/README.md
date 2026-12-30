# Keep rejected blanks in Review

A verification scan after an attachment or a one-question answer can match the same profile fact again. That match says nothing about whether the last attempt selected an option. The isolated panel variant keeps such blanks visible. It adds no answers, page writes or profile storage. The frozen live comparison still runs the original 0.3.3 panel.

* A ready item stays ready when it was already available before the action, both reads were complete and the same unique prompt is visible. This lets the student attach a résumé before choosing Fill.
* An unresolved item otherwise gets a display-only Review card. The card keeps its on-page focus action. It carries no draft, proof, suggestion or confirmation buttons. A document or label change cannot recover an earlier answer.
* A previously pending required item which disappears or changes identity produces a separate warning. An accepted answer stays filled or preserved according to the existing checks.
* A new manual scan can offer the field again. Until then, the panel excludes these cards from a later Fill preview. Engine validation and transaction checks remain untouched.

Run the local policy probes with `node bench/review_persistence/check.cjs`. To exercise the installed panel, run the following in a quiet browser environment.

```sh
python -B scripts/reap.py python -B bench/review_persistence/installed.py --out .tmp/review.json
python -B bench/review_persistence/installed.py --verify .tmp/review.json
```

Eleven scenarios run on two independent copies of the archived extension. Only the candidate's panel script differs. Each trial has its own offline browser context. Intercepted pages have no external connection or form action. The PDF is the checked-in synthetic fixture. For every action we compare the visible card and Review count with two separate website reads, including the local file digest, campus identifier and change log. The two-step scenario contributes more than one follow-up observation. A retained local file cannot demonstrate server acceptance.

This experiment diagnoses the reported behavior on a controlled page. It cannot show the original employer had identical markup or establish how common this is on real applications.
