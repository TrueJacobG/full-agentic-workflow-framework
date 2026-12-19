---
name: ff-update
description: Review framework changes and reconcile managed files after a trusted update.
---

Inspect the working tree and fetch from the approved remote only. Review changed scripts, skills, hooks, source pins, configuration and permissions before fast-forwarding. A live checkout may be referenced by hooks. Avoid executing unreviewed changes. Preserve all private overrides and review each new conflict or permission. Follow dependencies/README.md for separately pinned upstream components.

Run python3 -m scripts.cli update for a preview. Resolve drift first. After approval repeat with --apply. Verify fresh sessions and run ff-doctor. Report skipped providers. For recovery consult README.md and never discard local edits.
