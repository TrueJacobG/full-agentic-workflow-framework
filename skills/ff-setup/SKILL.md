---
name: ff-setup
description: Install, explain, change, update or repair Full Framework itself. Use for "what can FF do", a permission or preset change, a new integration, a blocked action, a repeated correction, a new repository, or a failed doctor check.
---

Work from the approved FF checkout. Read only the row that fits.

| The user wants | Do |
| --- | --- |
| To install FF or add a client | Follow core/onboarding.md. Stop at every approval. |
| To know what FF does or allows | Answer from the matching part of core/workflow.md and `python3 -m scripts.cli policy --core`. Say what is set and what was really tested. |
| To change a setting, or a rule blocks requested work | [Change a setting](#change-a-setting) |
| To add or remove an integration | integrations/catalog.md, only the row for that service. Then change the setting. |
| FF to stop repeating a mistake | [Learn from a correction](#learn-from-a-correction) |
| To add a repository, or its conventions changed | guides/discover.md |
| To update FF, or doctor reports a problem | [Update and repair](#update-and-repair) |

## Change a setting

1. Find the rule that decides. Tell a real refusal apart from one you expect. If the action is set to `ask`, just ask. Never offer a way around employer rules, mandatory blocks, protected paths, a limit the user set or a client's own restriction.
2. Show the current value, the new value, what it affects for good, and how to undo it. Offer the narrowest change, and `ask` before `allow`. Get one clear yes. On a no or an unclear answer change nothing.
3. Edit only that setting in `local/profile.json`. For a preset use `python3 -m scripts.cli preset --name work` or `autonomous`, then add `--apply`.
4. Preview with `python3 -m scripts.cli update`. Stop if it shows anything the user did not agree to.
5. The user runs `python3 -m scripts.cli update --apply`. You may type `APPLY` for them only when they agreed to exactly this preview. A looser guard is always theirs to run.
6. Restart the clients, run doctor, then go back to the original task.

For one exact Bash command on a personal Codex setup, the user can run `python3 -m scripts.cli confirm --repo /absolute/folder` instead of changing a rule. Never answer that prompt for them.

Own rules, conventions and integrations live under `local/overrides`, listed in `local/index.md`. Logins never do. For an unknown tool check its publisher, version, license, permissions, hooks and removal first.

## Learn from a correction

Only when the user asks. Name the repeated mistake and one real example. First check whether a rule already covers it and was missed: fix that rule instead of adding one. Show the new wording, when it applies, one case where it must stay silent, and how to undo it. Prefer the smallest place: this repository, then this machine, then FF for everyone. Before proposing public text remove private names, paths and project details. Never search old chats or notes for more.

## Update and repair

1. Look at the working tree, fetch from the approved remote and read what changed in scripts, skills, hooks, pins and permissions before a fast-forward pull.
2. `python3 -m scripts.cli doctor` shows drift and missing pieces. `python3 -m scripts.cli repair` and `python3 -m scripts.cli update` show what would change. Run them without `--apply` freely.
3. The user runs `repair --apply` first when the guard changed, then `update --apply`, then restarts the clients. Give only the commands to run. `undo-repair` and `rollback` go back to the earlier guard.
4. Report what passed, what failed and what nobody tested. At work a failed check stops other work. Only the user records `PASS`, after a harmless test in each client. See security/README.md.
5. For leftover worktrees check the owner, local changes and merge status. Delete nothing by yourself.
