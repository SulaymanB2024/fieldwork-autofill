# Online city picker diagnostics

These checks use the three previously studied public pages G01, L01 and A07. They are development diagnostics. Keep them separate from the much larger internship sample and from historical disconnected runs.

The test loads a disposable Chromium profile and a minimal extension containing the exact Fieldwork geography adapter and matching policy. It supplies a public city, state and country. No name, email address, telephone, résumé or application profile is supplied. There are no sign-ins or submissions. A browser guard blocks form submissions from the start. Immediately before the lookup, it denies outgoing traffic except for native read-only city searches on a tightly scoped allowlist. Additional route checks in `bench/fresh/geo_gate.py` pin the host, frame, operation and query. A changed selector request must fail closed until reviewed. The extension itself only interacts with the visible form controls. It does not call the search services directly.

The browser observes the actual option chosen and records the visible label after the picker returns, first after 350 ms and then 1.1 seconds later. Each check requires one successful search response, the exact expected city and region on a menu choice event, stable matching labels at both readbacks, a closed and valid field, and zero submission attempts. The adapter's internal diagnosis cannot confer credit.

* `pilot.json` records an early version of the adapter. Ashby selected the correct option. Lever failed to initiate a search until the adapter sent the key pair that the widget expects. Greenhouse cleared the query during a focus transition. The revised adapter waits briefly for that transition.
* `online.json` is the follow-up on the same public postings. The regional labels differ between the sites. The observer checks these literal labels independently from the adapter's country and region aliases.

For reproducibility run the following from the repository root with Chromium for Testing installed in Playwright's browser cache. The first two commands never use the network. The last command loads the public pages and uses their actual city menus. Choose a new output name for every run.

```sh
node tests/geo_match.cjs
python -B tests/geo_gate_checks.py
python -B tests/geo_online.py rerun.json
```

The three development pages can close, and the city service can change. These tests do not establish performance across other countries or verify any server-side saving of an application. The production extension relies on the active website's own network and privacy behavior, which may include autosaving.
