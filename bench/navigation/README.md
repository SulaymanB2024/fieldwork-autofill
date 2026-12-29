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
