---
name: ff-review
description: Review code against behavior, simplicity and selected stack rules. Coordinate independent reviewers when required.
---

Determine the base and review only the requested diff with enough surrounding code to trace behavior. Check intended outcomes and failures, API compatibility, migrations, privacy, permissions, test quality and generated outputs. Preserve user edits. Use ff-check results as evidence when present and verify them in the code. Require independent review for delivery. For high risk or substantial complexity, assign three independent readers a non-overlapping focus. Use Ponytail for simplicity when available, an independent behavior reviewer for correctness and a standards reviewer for personal and repository conventions. No reviewer edits or recursive delegation.

For simplicity check unnecessary layers, branches and dependencies. For behavior follow one valid and one failing request across boundaries. For standards load only applicable sections. Check short functions, guards, meaningful naming, pure transformations, explicit dependencies, types, test IDs, network fixtures and deterministic tests. Identify excessive cleanup and missed small improvements.

Each finding needs location, concrete consequence and proposed fix. Deduplicate. Distinguish evidence from preference. If required reviewers are unavailable report the gap and stop delivery. In review-only mode return findings without edits. For authorized changes fix material findings, rerun affected checks and request re-review. Stop after two unresolved rounds and surface remaining risk.

Use one diff range and give each required reviewer a distinct question. Supply the approved objective, relevant evidence and file pointers. Avoid copying the conversation and large outputs. Ask for concise findings with location, consequence and fix. Only reviewers affected by corrections need another pass. Preserve required reviewer counts even on a tight budget.

Trace changed behavior to the relevant specification and downstream consumers. Flag stale examples, contradictions, missing tests and version ordering across repositories. Confirm private findings stayed private. Check each repository against its own base and delivery permissions.
