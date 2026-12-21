# Register the FF guard

These examples target local macOS CLIs. Each client starts a command before a tool runs. The command reads one JSON event from stdin and returns one JSON object on stdout with exit code 0. The input examples show only the fields needed to identify a shell action. The decision examples describe the client's protocol. Check [FF's enforcement limits](../security/README.md) before relying on a particular decision.

## Before registration

1. Apply the approved FF profile first. Keep the FF checkout and applied policy under trusted ownership. Managed registrations point to a revision under ~/.ff-backups/guards. The installer copies only guard runtime sources. Each update requires approval. Use the rollback command in README.md to restore the previous managed guard code.
2. Replace `/absolute/python3` with a trusted Python 3.11+ interpreter and `/approved/snapshot/hook.py` with the approved launcher. For manual integration run `python3 -m scripts.cli freeze` from FF to preview the revision and repeat with `--apply` for the exact path. This writes only the snapshot. Record the previous launcher to reverse a manual update. Replace any legacy checkout references before relying on isolation. Keep the single quotes around both paths. For paths containing a single quote, use shell-safe quoting before encoding the command as JSON.
3. Review the exact command and destination with the user. Record the reverse action in the private ledger. If settings contain credentials, have the user make the change through the client. Never copy those settings into FF.
4. The snippets show complete **new** files. For an existing file, add just the new entry alongside the current hooks. Preserve organization policy, unrelated settings and existing matchers. Stop on a naming conflict or duplicate registration.

## Claude Code

Add one group to `hooks.PreToolUse` in `~/.claude/settings.json`. Check [hook configuration and decision control](https://code.claude.com/docs/en/hooks) for the installed version.

```json
{"hooks":{"PreToolUse":[{"matcher":".*","hooks":[{"type":"command","command":"'/absolute/python3' -I -B '/approved/snapshot/hook.py' claude"}]}]}}
```

- Input `{"cwd":"/workspace","tool_name":"Bash","tool_input":{"command":"git status"}}`
- Deny `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Blocked by policy."}}`
- Ask `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"Confirm this operation."}}`

Check interactive prompting in the intended permission mode. Retain native deny rules even when the hook also checks the action.

## Codex

Use `$CODEX_HOME/hooks.json`, normally `~/.codex/hooks.json`. Check for an existing inline registration before adding a standalone file. Open `/hooks` and review the exact command after setup or a change. Codex skips untrusted definitions. [Hook trust, tool coverage and output](https://developers.openai.com/codex/hooks/)

```json
{"hooks":{"PreToolUse":[{"matcher":".*","hooks":[{"type":"command","command":"'/absolute/python3' -I -B '/approved/snapshot/hook.py' codex"}]}]}}
```

- Input `{"cwd":"/workspace","tool_name":"Bash","tool_input":{"command":"git status"}}`
- Deny `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Blocked by policy."}}`
- Ask has no supported `PreToolUse` output. Returning `"permissionDecision":"ask"` can fail the hook and still let the call continue. Use a verified native approval gate or deny the operation when confirmation is mandatory.

Codex also sends patch text in `tool_input.command` for `apply_patch`. Treat this as a file edit. Further input to an existing process via `write_stdin` does not trigger a new pre-tool check.

## Antigravity CLI

Add a uniquely named top-level group to `~/.gemini/config/hooks.json`. This is the [native Antigravity format](https://antigravity.google/docs/hooks/?tab=cli). A user or workspace hook that crashes or times out can leave the action available.

```json
{"ff":{"enabled":true,"PreToolUse":[{"matcher":".*","hooks":[{"command":"'/absolute/python3' -I -B '/approved/snapshot/hook.py' agy"}]}]}}
```

- Input `{"cwd":"/workspace","hookEventName":"PreToolUse","toolCall":{"name":"run_command","args":{"CommandLine":"git status"}}}`
- Deny `{"decision":"deny","reason":"Blocked by policy."}`
- Ask `{"decision":"ask","reason":"Confirm this operation."}` respects remembered grants. Use `{"decision":"force_ask","reason":"Confirm this operation."}` for a fresh prompt.

## GitHub Copilot CLI

Create `~/.copilot/hooks/ff.json` in the default configuration root. Keep the lowercase initial letter in `preToolUse`. Switching to `PreToolUse` changes the payload format. [Copilot CLI hook reference](https://docs.github.com/en/copilot/reference/hooks-reference)

```json
{"version":1,"hooks":{"preToolUse":[{"type":"command","bash":"'/absolute/python3' -I -B '/approved/snapshot/hook.py' copilot"}]}}
```

- Input `{"cwd":"/workspace","toolName":"bash","toolArgs":"{\"command\":\"git status\"}"}`. Handle a parsed argument object as well.
- Deny `{"permissionDecision":"deny","permissionDecisionReason":"Blocked by policy."}`
- Ask `{"permissionDecision":"ask","permissionDecisionReason":"Confirm this operation."}`

Autopilot denies an ask when it cannot prompt. Command hook timeouts fall through to ordinary permissions, even for policy hooks.

## Check and remove

Start a fresh interactive session. Test a permitted read and a blocked read against two harmless disposable fixtures, then check an action that requires confirmation. Verify that the client prevents the blocked read before execution. Repeat after restarting. Do not log event payloads. Treat a missing prompt, duplicate invocation or unsupported tool as a coverage gap. Keep the corresponding capability disabled until another control enforces the requirement.

On removal, delete only the matching handler or FF-owned group. Remove a dedicated file only if no other entries remain. Restart the client and verify its original restrictions before removing FF or the checkout.

## Confirmation and repair

Codex cannot prompt through the hook itself. For a personal preset and an exact Bash command that requires confirmation, the operator can run `python3 -m scripts.cli confirm --repo /absolute/working-directory` in a trusted terminal. Enter the single non-sensitive command and inspect the preview. Type APPLY only to authorize that command once within two minutes. The command is never executed by the confirmation tool. Retry it through the same client. The hook checks the applied profile and the working directory again and consumes the matching receipt. A block always wins. The receipt contains a timestamp and its name uses a digest. It does not bind changes in external state, shell environment or file contents. Avoid this route for sensitive commands or untrusted workspaces. Never automate the operator response. This is a local consent aid, not isolation from processes with access to the user's files.

Doctor and update inspect selected clients for directly registered FF launchers. Preview `python3 -m scripts.cli repair`. The repair command checks the snapshot and replaces only the recognized launcher path, retaining unrelated settings. Verify the source revision before adding `--apply`. Review ambiguous, modified, disabled or unsupported registrations separately. Preview `python3 -m scripts.cli undo-repair` for reversal and add `--apply` after review. Restore a compatible profile first. Restart clients and verify live behavior after changing hook registrations.
