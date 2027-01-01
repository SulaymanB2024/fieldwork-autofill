# Job autofill engineering research

Open **Autofill-atlas.html** in a browser. It is a self-contained local report with the comparison, design, five case studies and source index. Click a numbered citation for its location. The Markdown files carry the same analysis in editable form.

## Data

- `data/evidence.csv` maps the 132 references to exact versions, relative paths, byte ranges, line numbers, short search anchors and observations. Blank probe IDs indicate direct source reading without a corresponding extract.
- `data/packages.csv` and `data/files.csv` record the original downloaded packages and the source inventory used for verification.
- `data/dispatch.csv` lists 166 Simplify configuration keys, 79 Jobright factory keys and 28 SpeedyApply routes in source order within each product. SpeedyApply labels are human descriptions followed by the function name. Blank counts mean the unit is inapplicable. The other two products load definitions remotely. No row asserts live support.
- `data/field-frequency.csv` counts Simplify top-level mapping keys by occurrence and by distinct rule. Nested controls are excluded.
- `data/rea-runs.csv` records the seven single-file and five focused REA runs, limitations, semantic unknowns and evidence identifiers. `data/probes.csv` maps extracts to original file ranges, hashes and local graph node counts. Extracts can overlap. Large raw graphs and vendor bundles are excluded.
- `notes/*.tsv` are the original four-column source ledgers without headers. Their columns are reference, path, anchor and observation.

## Reproduce the checks

Use the original unpacked directory from the download, with one subdirectory named exactly as each product in packages.csv. When starting from the original CRX files, use a ZIP reader that supports a leading CRX header and extract each to a directory named after the file stem. The verification script works offline with Python 3 and does not run vendor code.

```sh
python reproducibility/verify.py /workspace/job-autofill
```

To regenerate the focused inputs, supply an empty destination as a second argument. This only writes text. Run the following optional command once per product from this directory with REA 7.2.0. The same version of Node (24.22.3) is preferable. Use a new path for each evidence output.

```sh
python reproducibility/verify.py /workspace/job-autofill ./extracts
rea analyze-javascript-application "$PWD/extracts/Huntr" --semantic-analysis complete --detail summary --evidence_output "$PWD/huntr-analysis.json" --json
```

For single-file structure scans, use the original extension directory and the input column in rea-runs.csv with `--source-path` and `--semantic-analysis structure-only`. The six new single-file scans used a 2,304 MiB worker heap and a 135,000 ms timeout. The earlier Huntr scan used defaults. New paths can change evidence identifiers. Preserve partial-result flags. The table and case studies document what the results mean.
