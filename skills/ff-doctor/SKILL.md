---
name: ff-doctor
description: Diagnose managed file drift, missing integrations, unsafe permissions or abandoned worktrees.
---

Run python3 -m scripts.cli doctor from the FF root. Treat its result as file-level evidence. Inspect missing or duplicate skill names, stale pins, hooks, permissions, vault access, disabled providers, outdated convention profiles and protected roots using the approved ledger. Check git worktree list for each requested repository and verify owner, changes and merge status. No scheduled tasks, automatic deletion or credential inspection.

Report passed, failed, unverified and unsupported separately. Prioritize security issues. For Autonomous, repair an identified mismatch to an already reviewed guard revision after verifying the diff and rollback. Use scripts.cli repair for manual registrations. Ask before changing authority, installing unreviewed code or resolving ambiguous registrations.

Use the work verification procedure in security/README.md. Separate managed file integrity from operator-confirmed client behavior. Stop work on a failed readiness check. Help with verification or recovery only. Ask the user to record fresh results after harmless tests. Never fabricate PASS or replay old answers.
