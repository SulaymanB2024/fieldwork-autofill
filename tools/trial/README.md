# Trial scripts

Used on December 29, 2026 to compare Fieldwork builds on real application forms with a made-up profile. Nothing is sent: after a form loads, every request except GET, HEAD and OPTIONS is blocked.

Saved as they ran, so they expect to live in `.private/trial/`, with the made-up profile and résumé in `.private/trial/fake/` and each build unpacked at `.runtime/fieldwork-<version>`. To use them again, copy them back there, then:

    VERSIONS="0.3.1 fix" sh .private/trial/pair.sh f-gh1 "<form address>"

- `forms-ten.txt` holds the ten comparison forms, `forms-new.txt` the later ones. Listings close, so check they are open.
- `form.py` fills one form and records each field; `cmp.py` and `tot.py` compare builds.
- `synth.py` and `gen.py` make synthetic pages; `mkfake.py` makes the profile and résumé.
- `wordings/` holds extra question wordings for the review suite. Copy them next to `tests/review/harness.py`. They have been used, so write new ones for the next build.

Only made-up data belongs here. Real answers and results stay in `.private/`.
