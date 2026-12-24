# CLI compatibility on macOS

Use this reference when wiring a machine or diagnosing a missing skill. The paths below are vendor defaults. A documented capability still needs a test in the installed CLI, under the intended launch method and organization policy. Desktop apps, editor extensions and remote sessions need separate checks.

## Where instructions and skills load

Each skill directory contains `<name>/SKILL.md`. Pick one source for each skill. A shared directory can expose skills to other installed clients, including clients the user skipped during onboarding. Get consent for that scope before writing there.

| CLI | Personal instructions | Personal skill directories |
| --- | --- | --- |
| Claude Code | [`~/.claude/CLAUDE.md`](https://code.claude.com/docs/en/memory) | [`~/.claude/skills/`](https://code.claude.com/docs/en/skills) |
| Codex | [`~/.codex/AGENTS.md`](https://developers.openai.com/codex/guides/agents-md/) | [`~/.agents/skills/`](https://developers.openai.com/codex/skills/) |
| Antigravity CLI | [`~/.gemini/GEMINI.md` or `~/.gemini/AGENTS.md`](https://antigravity.google/docs/rules/?tab=cli) | [`~/.gemini/config/skills/` precedes `~/.agents/skills/`](https://antigravity.google/docs/customization-discovery/?tab=cli) |
| GitHub Copilot CLI | [`~/.copilot/copilot-instructions.md`](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions) | [`~/.copilot/skills/` or `~/.agents/skills/`](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) |

Confirm custom configuration roots with the user. If the CLI uses a different root, skip default-path writes until the target is clear. Follow existing instruction links to understand ownership before proposing a change. For example, two instruction files may point to a single file owned by a work harness. Never overwrite the shared target to resolve one client's conflict.

Check for a Codex global `AGENTS.override.md` that shadows the base file. For Antigravity, check for a stale private copy of a shared skill. In a session started above several repositories, read the selected repository's instructions and applicable nested rules as soon as the target becomes clear. Changing directories in a shell does not establish that the agent reloaded its instructions.

## What each client is told

Every client gets core/session.md. Each also gets its own short page from [agents/clients](clients/) with only what differs there: how it asks, what runs outside this machine and where the guard has gaps.

## Grant access to notes

Prefer a dedicated notes folder with no private subtrees. A personal vault can contain sensitive attachments, executable customizations or links into protected folders. Give the CLI access only to the approved part. Do not mount an entire home directory to reach one vault.

| CLI | External notes folder |
| --- | --- |
| Claude Code | Add the approved directory to [`permissions.additionalDirectories`](https://code.claude.com/docs/en/permissions) for persistent access. Check sandbox and managed restrictions separately. |
| Codex | Launch with [`--add-dir`](https://developers.openai.com/codex/cli/reference/) for an additional writable root. Keep sandbox and approval settings intact. |
| Antigravity CLI | Attach the folder to the regular [multi-folder project](https://antigravity.google/docs/cli/projects/). Check [file and terminal permissions](https://antigravity.google/docs/permissions/?tab=cli) independently. |
| Copilot CLI | Review the directory for trusted skills and agents **before** granting [`--add-dir`](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference). The flag can load those customizations too. |

For a launch flag, repeat it in the normal launcher. Verify a fresh session started from each workspace root. If access works only for one invocation, record that limitation. Leave automatic note writes off until the user can launch reliably. Never relocate an existing vault automatically.

## Hooks and checkpoints

A denial in one tool says nothing about other ways to perform the same operation. Restrict service identities, executable permissions and filesystem scope first. Treat instruction files as guidance. If a mandatory block cannot survive a failed hook or another enabled route, keep that capability disabled.

| CLI | Policy and session events |
| --- | --- |
| Claude Code | Use [permission rules](https://code.claude.com/docs/en/permissions) and [`PreToolUse`](https://code.claude.com/docs/en/hooks) for tool decisions. Checkpoint before `PreCompact` when possible. |
| Codex | Check [hook trust and registration](https://developers.openai.com/codex/hooks/) before relying on `PreToolUse`. Inspect both standalone and inline registrations for duplicates. `PreCompact` and `PostCompact` can signal when to save or reload state. |
| Antigravity CLI | Personal hooks live in `~/.gemini/config/hooks.json`. [User and workspace hooks can fail open](https://antigravity.google/docs/hooks/?tab=cli) on errors or timeouts. Enforce required restrictions independently. Save a checkpoint before [manual compaction](https://antigravity.google/docs/commands/compact/). |
| Copilot CLI | [User hooks](https://docs.github.com/en/copilot/reference/hooks-reference) use `~/.copilot/hooks/*.json`. Use `preToolUse` and `preCompact` with the documented casing. A command hook timeout can allow processing to continue even when a crash would deny the action. |

Update the current task note at significant milestones while the decisions are still available. A hook can notify the agent about a transition. It cannot guarantee that a useful summary exists after an abrupt exit. Keep raw hook input, transcripts and tool output out of notes and logs.

## Stop clients adding attribution

Blocking attribution in the guard is a second layer. Stop the client from writing it first, and check a commit made in a fresh session.

| CLI | Setting |
| --- | --- |
| Claude Code | Set `attribution` in [`settings.json`](https://code.claude.com/docs/en/settings-reference). `false` turns off the commit trailer, the pull request text and the session link from v2.1.281. Older versions skip a file that holds `false`, so a shared file uses `{"attribution":{"commit":"","pr":"","sessionUrl":false}}`. A CLAUDE.md rule only adds guidance. |
| Codex | The `Co-authored-by` trailer follows a workspace setting on the Codex backend. There is no local key. Check the account setting and a test commit. |
| Copilot CLI | Set `includeCoAuthoredBy` to `false` in `~/.copilot/settings.json`. Taken from its documentation and not tested here, so read the trailers of a test commit. |
| Antigravity CLI | Not verified. Make a test commit in a disposable repository and read its trailers. |

## Connect tools once

Review the plugin's bundled servers, scripts, skills and hooks before accepting it. If the selected plugin already supplies a server, avoid a second manual registration. Use each client's own management interface for authorization. Never copy a configuration file that might contain credentials into the repository or backup.

- Claude Code supports [user-scoped MCP](https://code.claude.com/docs/en/mcp) and [plugins](https://code.claude.com/docs/en/plugins). Check the active server list with `/mcp`.
- Codex supports [MCP tool allowlists and denylists](https://developers.openai.com/codex/mcp/) and [plugins](https://developers.openai.com/plugins/concepts/plugins). Compare enabled tools with approved operations.
- Antigravity discovers personal [plugins and MCP servers](https://antigravity.google/docs/customization-discovery/?tab=cli) under `~/.gemini/config/plugins/` and `~/.gemini/config/mcp_config.json`. Check workspace contributions too.
- Copilot CLI uses [user-level MCP definitions](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) in `~/.copilot/mcp-config.json`. Review the [plugin source](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-finding-installing) and organization policy before enabling it.

## Acceptance and recovery

1. Start a fresh session in each selected client. Ask for the active workflow and invoke the help skill. Verify the source path and check for duplicate skills.
2. Enter a repository with more specific conventions. Ask which rule applies to one concrete edit. Stop before making the edit.
3. With permission, use a disposable note in the approved folder to test creation, readback after restart and removal. Use a harmless synthetic restricted fixture to test denial. Never probe actual secrets.
4. Verify one permitted read per connection. Exercise write denials only against local fixtures or an approved test service. Check shell, file tools, plugins, browser and delegated agents separately. Report untested routes.
5. On failure, disable only the affected FF registration. Compare the managed files to the pre-install snapshot. Preserve subsequent edits and restore original links only after checking their targets. Restart the affected client and repeat the failed test. If a mandatory restriction still fails, stop using that path and report the gap.
