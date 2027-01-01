# Jobright and Simplify • in-extension engineering study

Start with **Autofill-blueprint.pdf** or its editable source, **Blueprint.md**. The analysis starts with an application open and profile data available. There are no product files, browser scripts, live results or event collectors in this archive.

## Evidence

- **evidence/Profile-to-field.md** walks through source selection, missing facts, repeated destinations, service inputs and post-fill measurement.
- **evidence/Jobright.md** and **evidence/Simplify.md** expand the site-specific engineering traces. The two **-metrics.md** files explain the client calculations. Their companion TSVs contain reference, relative path, search literal and observation, without a header.
- **evidence/locations.csv** is the complete source index. Search an ID from the report, then find its anchor in the named unpacked file. Start and end offsets are UTF-8 bytes, with the end excluded. **input-files.csv** identifies source files by SHA-256. The input packages are the original Chrome Web Store builds [Jobright](https://chromewebstore.google.com/detail/odcnpipkhjegpefkfplmedhmkmmhmoko) and [Simplify](https://chromewebstore.google.com/detail/pbanhockgagggenencehbnadejlgchfc). Current downloads may differ.
- **evidence/rea.csv** records six focused REA analyses. **functions.csv** lists the ranges, wrapper type, hashes and source IDs for each extract. Expression inputs were enclosed in parentheses with a trailing semicolon. Class methods were enclosed by the text “class Sample { ” and “ }”. The resulting inputs are inert text for static parsing. Overlap between extracts means function counts are not unique platform coverage. The first-pass citations and the direct JSON readings do not require an additional REA extract.
- **evidence/adapters.csv** and **rules.csv** are the complete D1 and D2 structural counts described on page 18. A zero in an adapter method column means no direct declaration was counted. Inherited behavior and helper modules can supply that capability. Explicit super calls count only the literal direct-call form. Null crosswalk counts mean unpaired. Seven near-name aliases are analyst assignments, never evidence of equivalence.
- **evidence/field-map.csv** enumerates 606 top-level locator candidates in the Simplify fallback for Workday, Greenhouse, AshbyHQ and Lever. Mapping and candidate indices are zero-based. A missing flag or name means the candidate omitted that explicit property. Defaults and nested rules can still apply. The table excludes selector strings and personal data.

## Benchmark

**benchmark/Protocol.md** defines the proposed future study. **scenarios.csv** gives the expected outcome for every challenge. **Trial-plan.csv** is a randomized, unexecuted scoring sheet with observed columns left blank. The two arms use 120 matched cases each. Competitor completion, retention of field values and accuracy remain unobserved.
