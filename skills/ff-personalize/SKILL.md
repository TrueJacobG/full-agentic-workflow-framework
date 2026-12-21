---
name: ff-personalize
description: Change editable FF policy, permissions, a private integration, rule, standard, vault or workflow preference.
---

To switch presets, preview python3 -m scripts.cli preset --name autonomous, balanced or restricted. Review the exact delta, save the approved draft with --apply and follow the update procedure. Keep mandatory blocks and individual restrictions in force.

For an existing FF policy follow “Changing FF policy” in core/workflow.md. Offer the narrowest effective change when an editable rule blocks requested work. Use one explicit decision per change and carry it through the reviewed update.

Read only the relevant profile fields and matching integration row. For an unknown tool, verify publisher documentation, supported clients, versions, license, permissions and removal. Inspect hooks, duplicate servers, executable dependencies and data transfers. Reject untrusted downloads. Present a minimal plan, access choices, limitations and rollback. Resolve conflicts individually.

On consent keep custom instructions under local/overrides and record approved references in local/index.md. Keep credentials outside FF. For profile changes preview the diff privately and run the update procedure. Verify each client with safe fixtures. Record registrations and reverse actions. Never contribute private settings upstream.
