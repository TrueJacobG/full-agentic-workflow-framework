---
name: ff-investigate
description: Diagnose bugs, slow interactions, intermittent failures and regressions before proposing edits.
---

Stay read-only. Verify the affected version, branch, environment and last known good behavior. Find the smallest observable reproduction. Prefer a deterministic failing behavior test, then isolated commands, browser traces or a sanitized fixture. Never log private bodies. For Workers start with the approved Cloudflare CLI and confirm the failing request reached the suspected path. Use only local container databases. When the cause depends on production data, stop and give the user a narrow SELECT without personal data, as in step 3 of ff-answer. Never run it yourself and never use tests or fixtures in place of the result.

Trace callers and downstream effects. Change one variable in a disposable reproduction. Compare against a baseline twice for noisy performance signals. Search sibling paths for the same mechanism. If the symptom disappears before deployment, distinguish measured savings from unproven causality. For an incident identify current impact, containment and escalation owner before continuing.

Report observed behavior, evidence, cause or uncertainty, impact, lasting fix, proposed regression check and necessary manual steps. Ask before entering implementation unless already covered by approval.

For intermittent failures separate observations, hypotheses and missing evidence. Record the last occurrence, frequency, environment and what changed between a failing and healthy run. Repeat the same interaction under comparable conditions and change one variable at a time. If the symptom disappears, say “not reproduced” and explain what would distinguish the leading hypotheses. Offer a narrow, reversible diagnostic with a removal point. Get approval before adding instrumentation. Avoid speculative fixes and never claim recovery proves causality.

After two failures, change approach. Check available evidence before asking for a missing observation that blocks progress.
