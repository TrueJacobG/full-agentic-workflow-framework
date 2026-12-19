# Upstream selection

Pins identify candidates, not an audit or permission to run them. Open https://github.com/OWNER/REPO/tree/REVISION using the exact values in pins.json. Before installation verify publisher, revision, license, skill dependencies and all script, network, hook and permission changes. Compare revisions using the upstream compare view. Require explicit acceptance for each publisher and change. Disable components when a revision cannot be pinned or mandatory restrictions cannot be preserved.

Choose exact IDs from the [catalog](catalog.md) in the upstream list. Run `python3 -m scripts.cli stage` to see publishers and revisions. With consent repeat with `--apply`. Each approved source gets a detached checkout in local/upstream under the publisher, repository and revision. Review the actual files before install or update. FF verifies the checkout revision, rejects linked files and checks Git status including ignored files in the chosen folder. Keep the staging area private and protected from changes. The linked files remain live.

Install links selected folders into Claude's skill directory and the shared directory for other selected clients. Existing collisions require manual reconciliation. For managed plugins use the official client workflow in agents/compatibility.md and verify the revision separately. Record the publisher, version, consumers and reversal steps. Keep external source files out of commits.

- Matt Pocock owns planning interviews, domain vocabulary, TDD, diagnosis, design, review and handoff. Select grilling or grill-me as exposed by the pinned release. Use wayfinder and to-tickets for long work. Keep publishing steps disabled until approved.
- Ponytail supplies simplicity review and optional audits. Skip automatic task-to-PR behavior.
- Superpowers supplies verification-before-completion, receiving-code-review, and selective parallel work. Its worktree advice is subordinate to the selected strategy. Avoid duplicate TDD, brainstorming and automatic orchestration.
- Select Obsidian, Cloudflare and Expo skills only with the corresponding pack. Check an existing Context7 connector before adding one. Treat client-managed release channels as separate from source pins.

Weekly proposals update candidate references only. Re-evaluate the diff before merging. Existing installations remain unchanged until a supervised update.
