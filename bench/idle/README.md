# Empty-page control

This diagnostic checks whether a guarded submit signal can occur on a blank Greenhouse page with no extension and no applicant actions. Scores and existing evidence remain unchanged.

Run the synthetic tests from the repository root with Python and Node.js installed.

    python -B -m unittest -v bench.idle.test_check

After baseline collection finishes, list the selected IDs offline. A plan made during collection reflects only files already present. Plan and observation both recompute selection.

    python -B bench/idle/check.py --plan --controls 6

Use the following command only for an approved live observation. It prints one JSON object per visit to standard output. No diagnostic files are written.

    python -B bench/idle/check.py --observe --controls 6

Selection uses Greenhouse IDs in v0.2.4. Include every guard_failure and each invalid_run with a positive attempt counter. The latter can include events during or after extension work. A guard_failure can lack final counters and may reflect a changed page. Include up to six completed runs with zero initial and final guard counters, ordered by minimum numeric ID distance to any case and then by ID. Proximity is a convenience control. It does not match form content. Each visit uses a new isolated context in a single serial browser. A 429 closes the network gate and ends the series.

Only a direct HTTPS board document and static Greenhouse scripts and styles can load via GET. Redirects, mutations, websockets, service workers, frames, and application connections are blocked. The HTTP response carries a form-action restriction before any page script executes. The original shared guard runs at document creation. Preflight reads the blank page to establish status and discards the inventory. Once that check returns, the observer goes offline and waits ten seconds. It never fills, clicks, dispatches events, navigates further or uploads.

Times are milliseconds from document time origin. The load interval ends at the first guard read after the network closes. The idle interval follows it. DOM listeners retain metadata only for events confirmed by the guard. Visibility refers to the form's layout box. An application marker or combined file and email controls suggest an application form. A search marker suggests another form. Guard-only calls, including direct guarded submit methods, have no event target. Their timestamps are upper bounds at first detection, usually within a 25 ms polling interval when the page is responsive.

Compare event counts separately by phase and baseline status. Count only application rows with complete observations as observed blank applications. A signal shows that a blocked event can occur without filling under these conditions. It does not establish what caused an earlier event, that an application was submitted, or that any original error should be reclassified. Silence is inconclusive because the stricter network policy, timing and changes to the site can suppress startup behavior.

## Transport follow-up

All 18 records in the first run were unavailable. Repeating the first empty control with connection diagnostics showed that the Playwright HTTP client received a connection refusal. The workspace HTTP client retrieved the same public document successfully. Commit `e00eb82` retains the failed observations and the first runner. `python -B -m bench.idle.workspace` checks those rows and the exact initial plan, then routes the same public GETs via the workspace client. Every request uses a fresh opener with redirects disabled and no browser cookies. The direct URL restrictions, header and DOM submission guards, offline interval and stop rule are unchanged. Keep both result files.

Run `python -B bench/idle/verify.py` to reproduce the selected groups from the original trial IDs and validate the stored observation files. All 18 second visits reached a blank application for at least ten seconds. The seven startup failures, five invalid runs and six quiet controls each recorded zero events on these revisits. The stricter gate removes some possible triggers. The original failures remain in the benchmark.

## What the cold run can establish

Run `python -B bench/idle/stages.py 0.2.4 --verify` to project the original checkpoints and reconcile their source hashes. Other supported versions use the same fields. The seven initial stops had no worker call or final reading. Two already had a positive guard count at the first observation. Five had either a later signal or a changed URL. The five positive final readings were each one guarded submit signal, first observed after the worker call, evaluator blur and at least 450 ms of waiting. All five precede any PDF work. None of those five rows has a file phase.

The shared guard listens to every form in its document. Search forms, application forms and calls to a guarded DOM method can share the same label. Its listener precedes the extension listener and can stop propagation. Per-document counters accumulate over time. Counting each repeated observation as a new submission attempt would overstate the evidence. Missing final checks remain unknown.
