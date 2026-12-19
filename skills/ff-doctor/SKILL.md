---
name: ff-doctor
description: Diagnose managed file drift, missing integrations, unsafe permissions or abandoned worktrees.
---

Run python3 -m scripts.cli doctor from the FF root. Treat its result as file-level evidence. Inspect missing or duplicate skill names, stale pins, hooks, permissions, vault access, disabled providers, outdated convention profiles and protected roots using the approved ledger. Check git worktree list for each requested repository and verify owner, changes and merge status. No scheduled tasks, automatic deletion or credential inspection.

Report passed, failed, unverified and unsupported separately. Prioritize security issues. Propose the smallest repair with rollback and wait for permission before changing anything.
