# Calendar precision

Two development applications converted a month into the preceding month's last day. The first empty-page probe allowed only GET requests and could not confirm the controls. The second allowed the page's read-only query at load. No profile or extension was present. Both controls reported type text, no mask or length limit, and two ancestors with date-picker class tokens. The observations do not establish the third party's parsing code. JavaScript can produce this failure when an ISO month parses as midnight UTC on day one and the result is displayed west of UTC.

The resolver preserves month precision and checks the actual element, hints and single-input parents. It repeats its check after focus. Where a day may be required the student sees a review prompt. A generic date list may accept a unique year with complete year-only options. An explicit month request cannot lose its month. Plain free text without any calendar indication still uses the source month. Scripted conversion on an unmarked input remains possible. A changed or lost result must be reviewed.

## Evidence

All test inputs are synthetic. Run `python -B bench/calendar/verify.py` to check the historical files, and `python -B tests/verify_candidate.py` to verify the completed candidate.

* Commit 9d33b57 recorded the first 40 expectations. The then-current code passed 12. See `results/calendar/before.json`.
* An intermediate change passed 39. See `iteration.json`. The remaining test expected a selection even when the site silently closed the menu showing the original query. This hides a possible failed selection. The final test instead requires the extension to report that exact outcome as unconfirmed. A separate test supplies the independent change event and requires a verified fill.
* The final suite includes nine additional cases and an identical replay on the source from 9d33b57 in `replay.json`. The starting source passed 14 of 49. The corresponding candidate evidence lives in `results/release_qa/0.3.1/calendar_cases.json` once archived. The report checks the input event sequence, actual field value, option clicks, submission counter and the extension's claim.
* These are targeted design checks. They are excluded from estimates of real-world frequency or performance. No grading keys changed.

Each run identifies the full source by digest. Development builds may use the same manifest version.
