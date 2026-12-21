---
name: ff-update
description: Review framework changes and reconcile managed files after a trusted update.
---

Inspect the working tree and fetch from the approved remote only. Review changed scripts, skills, hooks, source pins, configuration and permissions before fast-forwarding. Check for legacy links to a live checkout. Managed snapshots stay fixed across pulls. Compare proposed guard and active revisions before approving a switch. For recognized manual hooks preview python3 -m scripts.cli repair. Autonomous may apply a reviewed authority-preserving repair with --apply. Check doctor and reverse via undo-repair if needed. Leave ambiguous settings untouched. Avoid executing unreviewed changes. Preserve all private overrides and review each new conflict or permission. Follow dependencies/README.md for separately pinned upstream components.

Run python3 -m scripts.cli update for a preview. Resolve drift first. After approval repeat with --apply. Verify fresh sessions and run ff-doctor. Report skipped providers. For recovery consult README.md and never discard local edits.
