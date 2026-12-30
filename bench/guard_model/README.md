# Offline submit signal attribution

This Node.js callback model runs the unchanged shared guard against ten deterministic fixtures. It has no browser, network, real DOM, extension, applicant data, file inputs or submission implementation. It reads only the guard source and its own fixtures. It uses the sibling `../live/guard.js`.

Run in this directory with Node.js 20 or later.

    node --test test.js
    node bench.js | cmp - trace.json

The trace binds the guard by SHA-256. Review any drift before deliberately replacing it. The synthetic clock uses an illustrative startup, a 250 ms gate, a no-op, an optional fake blur callback and two reads 450 ms and 1,300 ms apart. The intervals mirror `bench/scale/run.py` lines 225–250. All timings are authored.

## What the fixtures establish

* A synchronous response to evaluator blur and a timer armed during startup both yield cumulative totals of 0, 0, 0, 1, 1 when the immediate post-blur check is omitted. With that check and paired runs omitting blur, only the synchronous callback tracks blur. An asynchronous response can still overlap an independent timer.
* A listener installed before the shared guard observes form and button context. The guard stops later listeners. The collector reports only confirmed guard increments. An ordinary unblocked click does not enter the trace.
* A button's form owner can differ from its enclosing form. An omitted button type can resolve to submit. The guard also matches some button text with no form owner. Conflicts, missing structural signals and mixed search/application forms stay unknown. A layout box alone cannot establish visibility.
* Direct method calls on fake forms produce guard records without a DOM target or an exact timestamp. The guard labels both the direct submit method and a DOM submit event as `submit`. The fixture names describe authored causes. A first nonzero checkpoint alone cannot identify a cause.

## Diagnostic recommendations

For a separate approved empty-page diagnostic, keep every block in place. Register passive metadata capture before the guard. Retain only document and phase ordinals, guard kind, form association, broad category, reflected and declared button types, and elapsed times. Never store form content. Record count deltas at startup, after the gate, around each evaluator operation and at both delayed checks. Flag counter resets, stale documents and missing checkpoints separately. Use paired no-action controls and vary evaluator behavior only in isolated synthetic fixtures. Keep historical scores intact.

The model simulates listener order and callback delivery. It cannot establish actual browser scheduling, isolated-world event propagation, site behavior, human intent, server activity or the source of a historical signal.
