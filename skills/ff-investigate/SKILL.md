---
name: ff-investigate
description: Find the cause of a bug, slow page, flaky test, failed build or regression before proposing a fix.
---

Stay read-only until the cause is known.

1. **Pin it down.** Which version, branch and environment, when it last worked and what changed since. For a live incident say first what is affected, how to limit it and who owns it.
2. **Reproduce the smallest case.** Best is a failing test of behavior, then a single command, a browser trace or made-up data. Use only local, disposable services. If the cause depends on production data, stop and ask for it with a SELECT, as in step 3 of ff-answer. Never run it yourself. Never log private data.
3. **Trace it.** Follow callers and effects. Change one thing at a time. Measure a slow case twice before and after. Look for the same mistake in sibling code.
4. **Report.** What you saw, the evidence, the cause or what is still unknown, who it affects, the fix that lasts and the test that would have caught it. Ask before fixing unless the user already asked for the fix.

After two failed attempts stop and change the approach.

When it will not reproduce, say so. List what you saw, the likely causes and what would tell them apart. Offer one small, removable way to observe it and ask before adding it. A problem that went away is not a problem that was fixed.
