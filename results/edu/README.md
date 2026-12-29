# Greenhouse education lookup diagnostic

The public Graviton Greenhouse form FG002 was a known failure before development of the new adapter. This focused retest measures the school, degree and discipline pickers. It earns no credit in any earlier run or untouched cohort.

The test loads an ephemeral Chromium profile with a minimal manifest for the single public host. It injects the release candidate education picker and its text policy. It supplies three example education facts and no identity, email, phone number, résumé or account. The application never advances. A submission blocker is present before the page loads. After loading the form, the browser blocks all routes except the site's own public, same-employer education list GET requests through the ordinary menu. The test accepts only page one and the two fixed public search terms. It never supplies credentials or calls the lookup service from extension code. For a normal user, website behavior including autosave remains under the website's control.

## Results

| Field | Expected visible label | Selection time |
| --- | --- | ---: |
| School | Boston University | 1,839 ms |
| Degree | Bachelor's Degree | 1,027 ms |
| Discipline | Computer Science | 1,000 ms |

All four approved lookups returned HTTP 200. The school picker required a second search after its initial menu opened. The degree and discipline pickers both offered the desired answer on the first page. The observer recorded a mouse selection on each exact option and checked the visible selection label, closed menu, valid state and absence of residual search text. It read all three again 1.45 seconds after the last operation. All three persisted, two other routes were denied and no submission attempt was observed. The timings include the site's responsiveness and concurrent browser activity.

The adapter accepts a more general degree level when a specific credential supports it. It never infers a specific field of study from a general level. Unknown subjects and nonunique choices go to review. The diagnostic isolates the menu handler, so it cannot test the full engine's record association, other employers' school lists, server-side persistence or submission readiness.

## Reproduction

Run from the repository root. The first two checks run locally. The last uses the public job listing and may be unavailable after the posting closes. Use a new output filename for every retest.

```sh
node tests/edu_match.cjs
python -B tests/edu_gate_checks.py
python -B tests/edu_online.py repeat.json
```

The original candidate and policy hashes are in `online.json`. The test runner reads `extension/education.js` by default. The optional `FIELDWORK_EDUCATION` variable can point at a candidate file named `education.js` before integration.
