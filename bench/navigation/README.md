# Next required

Measure the interval from an actual panel button click until the extension presents its result. The minute spent thinking about an essay or waiting for the employer is outside this measurement. Each application is a local offline fixture. The runner injects no answers into the extension after it starts.

The panel first fills a synthetic given name and leaves the required project prompts empty. The test page then records a defined number of manual answers. A single **Next required** action must skip those answers, focus the right live control exactly once or stop with the correct message, and make zero input changes. One invalid response, a manually chosen No, a newly inserted question, a changed label and a removed control each have a separate test. A changed or removed control in the prefix stops navigation. A new unreviewed question should never silently join the old preview.

The experiment has 12 scenarios and six repetitions per build. It rotates the order of scenarios and alternates build order within each scenario. Both builds have their own disposable Chrome profiles. Repeated applications reuse the installed extension and open fresh local documents. The primary comparison uses the same cases on both builds. Failed cases remain listed. Timing comparisons require a pair that passed on both builds. Time is measured on the panel document timeline, which excludes the Playwright command round trip. The extension's panel runs in a tab next to the test application.

Run with a previously verified 0.3.1 archive present and a separate working candidate in `extension/`. Use a new output path. A pilot uses two repetitions and cannot pass the six-repetition verifier.

```sh
python -B -m unittest bench.navigation.test_protocol
python -B scripts/reap.py python -B bench/navigation/browser.py --out .tmp/navigation.json
python -B bench/navigation/protocol.py .tmp/navigation.json
```

These observations measure software delay on synthetic pages. They do not estimate how often students encounter an answered prefix or how much reading time a shortcut could save. The safety requirement applies even when the new code is faster.

## Additional acceptance checks

Before collecting any paired times, the protocol was tightened to require the exact focused label in the panel notification. The scenario definitions, repetitions, ordering and clock boundaries remain unchanged. A separate Chrome fixture supplies identically named controls in two documents. A separate Node harness exercises 192 combinations of answered fields and cursor position, plus interruptions, reordered document requests, a rapid double action, missing receipts and focus redirection.

- Run `node bench/navigation/guide_contract.cjs extension --observe` on 0.3.1 to reproduce the observed gaps. This mode reports known gaps separately. It is diagnostic. Run with `--batched` for strict acceptance of the experimental change.
- Use `python -B scripts/reap.py python -B bench/navigation/frames.py --out .tmp/navigation-frames.json` on a build with the new behavior. Use `--verify` on the same output to check content and source identity.
- The frame checks use local synthetic HTTP origins served entirely from fixtures in Playwright. They use real browser input events for manual answers. They instrument the extension panel to count focus calls and to deliver several deliberately malformed messages after the worker finishes. No such instrumentation appears in the timing experiment.
- The first frame trial recorded only focusin. In the redirect case the page redirected synchronously during focus, so only the destination received focusin. The extension detected that redirection. A separate focus stream now witnesses both targets and the test checks both streams. Window focus is separate from element focus. The expected settled field and refusal to credit the redirect stayed the same.
- Use `python -B scripts/reap.py python -B bench/navigation/race.py --out .tmp/navigation-tabs.json` followed by `--verify` on the same path. This switches to a real second browser tab while a worker lookup is paused and again between requests to different frames. The first case requires zero dispatches. The second permits only the first dispatch over answered controls. Both require cancellation scoped to that request, an empty profile, no focus, no edits and no old preview on the new tab. These delays belong only to the separate tab tests.

This navigation test targets student review after filling. It cannot earn credit for an additional filled question or change the sealed public benchmark.

### Additional review before timing

The first prototype passed 21 Chrome frame checks, two tab changes and the initial 25 Node groups. A separate source review added a further 15 Node groups. Fourteen exposed problems, including a focus callback that redirects in a later task, an input moved into another form, a false all-clear after a required prefilled answer was erased, and an unfinished search mistaken for a menu selection.

The expanded browser suite exercises 34 scenarios in two documents. It checks cleared automatic answers, visible menu picks versus a query, missing and inconsistent response metadata, changes of form and name, delayed redirection, and required ARIA radio groups. The radio work is exclusive to the focus command. It cannot grant write access or select a choice. An element receiving a focus event alone cannot establish success. The active element and the page context must also survive a subsequent task. Redirection after the observation window remains possible.

The preview can be stale. Next required revisits every required question in that preview, including answers the student or browser may have cleared. It does not add newly mounted questions. Rescan after changing a dependent question. A nonempty field with no visible validity error can still contain the wrong answer. No result here establishes readiness to submit.
