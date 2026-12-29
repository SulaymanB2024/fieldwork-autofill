# Is the review panel faster than answering on the page?

This experiment isolates three consecutive, explicit student decisions. The offline form has a native select, a radio group and custom toggle buttons. The three questions ask about employment eligibility, current sponsorship and future sponsorship. Both response sequences require mixed answers. No answer can be reused, learned or preselected.

Compare the archived 0.3.2 pointer path with 0.3.3 pointer input, a pointer followed by keyboard navigation, and keyboard navigation alone. The fifth arm uses native keyboard entry on the page with the extension closed. Browser profiles are initialized once per build, with an installed extension in all arms. Every task starts in a fresh document. Pure keyboard paths start with focus one Tab before the first decision. The native comparison uses a practiced, short path and zero panel wait. It ignores any time for page reflow. Pointer trials scroll to the target without charge. For each pattern, a ten-block Williams design balances each arm across positions and all ordered pairs of adjacent treatments. Each UI action waits for the prior answer to settle.

Chrome records trusted keystrokes and pointer clicks. Each panel wait starts on the input event for an answer and ends on the first mutation callback where the busy state and Cancel button have cleared and Rescan is enabled. It includes the write, verification and rescan. It excludes human reading, movement, panel launch, rendering to the screen, navigation to the first question and all inter-action driver overhead. Use the verified combinations, not the total script runtime. The simple time model adds the same key and aimed-click prices as the broader student estimates. Negative paired savings mean the named comparison arm would be faster. Participants were not timed.

Check the initial blanks, every intended input in order, the immediate values and values after a further 250 ms, zero submission events, no changes to the remaining fields, no new saved choices, no navigation and offline state. Reject the report on a missing trial, gesture mismatch, unexpected input or incorrect answer. The pilot uses development code for the new arm. Its first ten tasks do not count toward the 100 formal tasks.

```sh
python -B -m unittest bench.choices_ui.test_interactions
python -B scripts/reap.py python -B bench/choices_ui/interactions.py --pilot --out .tmp/choices-pilot.json
python -B scripts/reap.py python -B bench/choices_ui/interactions.py --out .tmp/choices.json
python -B bench/choices_ui/interactions.py --verify .tmp/choices.json
```

The [browser correctness suite](../../tests/choices_ui.py) also checks that edits, cancellations, reordered or stale groups and dependent prompts cannot produce a false confirmation. The [engine probe](engine.cjs) exercises repeated questions and verifies that answering one does not authorize another document.
