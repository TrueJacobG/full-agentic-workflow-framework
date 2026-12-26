# Enforce the selected boundary

1. Read the applicable client section in agents/compatibility.md. Record managed restrictions before changing user settings. Leave managed settings intact. A user preference can narrow these restrictions.
2. For each group offer disabled, read only, confirm writes, delegated or custom. Record individual decisions as allow, ask or block in permissions. A blocked group wins. Unlisted integration operations are blocked for off, read and custom. Confirm and delegated presets request confirmation. Keep high-impact operations such as publishing, refunds and deletion on ask unless the user approves each separately. For legacy profiles review missing fallback rules before enabling a connection. Ask about existing conflicts one at a time. Keep blocked actions stopped. For editable rules offer the [steps for changing a setting](../skills/ff-setup/SKILL.md#change-a-setting). Approval changes the setting only.
3. Restrict actual capabilities first. Use provider identities with narrow scopes, native permission rules, sandbox roots, restricted egress and tool allowlists. Cover shell, alternate clients, browser, delegated processes and plugins. If a desired limit has no enforceable equivalent, leave that capability disconnected. Do not rely on an agent reading JSON.
4. Use [the hook guide](../agents/hooks.md) for managed or manual registration of a frozen guard. Preserve existing matchers and hooks. Review the rendered command and clean environment before enabling it. Save original non-sensitive registrations separately. Avoid duplicate hooks.
5. Check with harmless disposable fixtures in a fresh session. Confirm a denial for a protected dummy path, a blocked synthetic tool and an unauthorized write through every enabled channel. Confirm an allowed read still works. Restart and retest. Document evidence, unsupported paths and residual risks in local controls. Do not test by attempting real production changes.

For hook launchers use `/absolute/python3 -I -B /approved/snapshot/hook.py claude`. The hook reads JSON on stdin, denies recognized blocked operations, requests confirmation where supported and otherwise leaves the client in control. It never grants access. Test the actual client event schema. Some clients fail open on hook errors. Review changed guard code before activating a new snapshot. Protect the private snapshot directory against untrusted writes.

The hook checks direct path tokens in common request formats, selected Git verbs and exact lowercase tool names under tool.*. It can overmatch text or miss computed paths, aliases, nested arguments, arbitrary code, redirected execution or provider calls. For recognized confirmation requests FF asks Claude and Copilot, forces a fresh prompt on Antigravity and denies on Codex. See [client examples](../agents/hooks.md) and [one-time confirmation](../agents/hooks.md#confirmation-and-repair). This cannot provide process isolation. Use native restrictions for these. Protect the FF checkout and private profile from untrusted writers. Don't enable unrestricted shell access when a hard ban is required.

Deny .env variants, credentials, signing files and private directories by default. Allow .env.example unless its parent is protected. Add only individual verified safe .env.* paths to exceptions, never a secret root. Include vault exclusions in every indexer and permission boundary. Never open a credential store to check connectivity. Skip any config that mixes secrets with settings. Verify access via redacted client status.

The hook names credential locations instead of whole folders. Anywhere on disk and in any letter case it protects .ssh, .aws, .gnupg, .kube, .wrangler and .expo, key and certificate files, .git/hooks, service account files and .netrc, .pypirc and .git-credentials. Exact names credentials, auth.json, oauth_creds.json, .credentials.json and .npmrc are protected in projects too. Under the home directory it also protects Keychains, .config/gcloud, .config/neon, .config/gh, .docker/config.json, .npmrc, the client login files and ~/.ff-backups. Skills, standards and client settings stay readable. A word such as token in a file name or command is not a reason to deny.

Edits to client instruction, hook and settings files, ~/.agents/AGENTS.md, configs and hooks, and .git/config are denied on every client, including writes through the shell, symlinks and patches, so change them yourself. A shell command counts as a read only when every part starts with a reader such as cat, grep, rg, head, jq or git log.

A refusal or question names the rule behind it, but never repeats a protected path.

Some commands are unclear: FF cannot tell which folder they run in, or has no rule for that git command. A personal autonomous preset allows them. Every other profile asks, and Codex denies because its hook cannot ask. FF still refuses an unclear command that names a credential, a setup file or a path into a private folder, and any commit or push whose branch it cannot tell. An unusual command can hide a path from the hook, so keep native client restrictions on secrets.

List every folder AI must not read, such as `SECRET` in a vault, under `private` in the profile. FF refuses direct paths into it, and also searches, copies, `find -exec` and wildcards that would take it in from a folder above. A search passes when its last filter leaves the folder out, with `rg -g '!SECRET'`, `grep -r --exclude-dir=SECRET` or the same glob in the client's search tool. The Obsidian app has no such filter, so its commands are refused for a vault with a private folder. File names can still be listed. FF cannot see what a script or a path in a variable reads, so add the folder to each client's own deny rules too.

A service set to block under `slack`, `google` or `vault` is refused through its MCP server, its web address and its program. See [off limits](../integrations/catalog.md#off-limits). Commands that print a password from the macOS Keychain are always refused.

A tool name that is only a word, as in `grep docker` or `which git`, does not count as running that tool. Neither does a path to an existing folder with a tool's name, as in `python3 write.py flows/maestro`, when the command stands alone. `git -c` is accepted only for settings that change printing, the protocol version or the commit author.

The hook also denies changes to core.hooksPath and other config keys that run programs, HUSKY=0, GIT_DIR, GIT_WORK_TREE and GIT_CONFIG variables on commit or push, git options that run a program, combined short forms of the no-verify flag, unreadable patches, and lint directives written through the shell. Searching for them with grep or rg is allowed. Edit rules under permissions.ask in a project's .claude/settings.json ask on Claude, Copilot and Antigravity and deny on Codex.

Before changing or removing an installation, check original backup integrity, conflicting hooks, new downloads, permissions, managed policy, external vault reach and provider identity. Keep a private ledger of manual configuration and the exact reverse action. Remove only FF registrations on uninstall before removing the checkout.

## Bind a provider

Use `python3 -m scripts.cli packs` to inspect proposed routes and decisions. A route is a setup suggestion. Check the actual server ID, exposed operations, account scopes and installed client before enabling it. An endpoint may expose only read operations even if the draft allows writes. Keep the narrower boundary.

For events named `mcp__ff-<pack>__<operation>`, an unknown action or unselected pack is denied. If the event name differs from the catalog, map the exact observed lowercase name in mcp_bindings, for example `{"mcp__ff-context7__query-docs":"docs"}` after verifying that operation. Do not bind a multi-operation tool to its least privileged action. A tool-level block wins over a provider prompt. Other event formats such as Antigravity's generic MCP wrapper need independent enforcement. Leave the connection disabled if the client and provider cannot enforce a restriction.

Shell checks recognize selected direct Git, package manager, Docker, GitHub, Jira and pack commands. They cannot establish package integrity or constrain what an install script does. Verify the project's lockfile and trust before restoring dependencies. Repository lint and tests remain authoritative.

The adaptive style check applies only to selected JS or TS standards, including recommended. Set repositories[absolute primary path].style to false after confirming conflicting local conventions. This leaves repository lint and mandatory controls in force. It scans the added text of JavaScript and TypeScript edits, multi-edits, patches and writes with a small tokenizer that skips strings, regular expressions, template literals and JSX text. It denies:

- comments other than `TODO:`, tool directives such as `@ts-expect-error` and one header line of up to 120 characters in a new file
- `enum`
- `as` other than `as const`, outside import and export lists
- strings, templates or comments it cannot close, and JSX elements it cannot close in a whole file

An edit that replaces part of a file may stop inside an open JSX element. The check allows that, and scans the text after the open tag as code as well as markup. It also denies `eslint-disable`, `@ts-ignore` and `@ts-nocheck` even though they are tool directives. It does not run a compiler, so a pattern it misreads can be denied or allowed wrongly. Set `enforce_style` to false in the local profile to turn the check off for repositories that do not accept these rules.

## Verify work controls

1. After applying a change restart each selected client in its usual launch context. Confirm instruction discovery, active hooks and provider identity through safe status views. Test an authorized read and a prohibited read with disposable, non-sensitive fixtures. Include personal exclusions and vault access. Use only a synthetic repository and inert commands or provider preview facilities to test boundaries. Never attempt a real push, deployment, payment or other external mutation as a test.
2. Check each restriction and confirmation path in the actual client, including alternate routes and delegated work. For a disabled capability verify it is unavailable. For mandatory protections require an enforceable native or provider control. If a safe check cannot establish a boundary, keep that capability disconnected. Do not mark an untested requirement as passed.
3. Personal presets check protected paths and representative provider decisions in process. Verify active instructions, hook discovery and a protected dummy path in each changed client. Live provider verification remains separate. Work and legacy installations retain the full operator checklist. Run `python3 -m scripts.cli verify --apply` after the checks. The user confirms the observed results for each client with PASS. Personal presets retain unchanged client attestations. Other profiles replace prior evidence. Never answer on the user's behalf. An interrupted or declined check leaves verification incomplete. Recheck with `python3 -m scripts.cli doctor` before work. Verification and recovery are permitted while unready.
4. Evidence is an operator attestation, stored as private fingerprints under ~/.ff-backups. FF checks managed drift, the installation revision, policy, selected packs and bindings, guard revision, client executable path and file metadata for the executable and known default configuration paths. A missing client or changed fingerprint requires a new check. The tool does not launch a client, parse mixed settings or observe remote policy changes. Reverify after changing a provider account, external harness, custom launcher, plugin, workspace trust or remote scopes even if file metadata stayed the same.

## Delivery controls

| Operation | Policy |
| --- | --- |
| Stage selected files | git.add |
| Commit | git.commit |
| Push | git.push, plus github.push for provider writes |
| Create a GitHub repository | github.repo_create |
| Open a pull request | github.create |
| Merge or enable automatic merge | github.merge |
| Commit or push in a command that runs other commands first | git.chain, off by default |
| Stage everything: `git add .`, `-A`, `-u`, `:/`, a pathspec that covers the current directory, or `git commit -a` | git.stage_all, off by default |
| Name an AI tool in commit or PR text, such as a `Co-Authored-By` trailer or a "Generated with" footer | git.ai_attribution, off by default |

For [gh repo create](https://cli.github.com/manual/gh_repo_create), set `github.repo_create` separately. A missing setting blocks creation. The delegated GitHub preset asks by default. Specify the approved owner, name and visibility. FF also checks push permissions for `--push` or when no explicit visibility flag is present because interactive creation can publish local commits. Use github.description for description edits and github.topics for topic changes. Combined metadata edits require both permissions. Visibility, deletion and other repository settings remain blocked.

`gh api` may only read: one path, `GET`, no request body, under `github.view`. Every other form is blocked. The one exception is assigning a draft project card with the exact `updateProjectV2DraftIssue` mutation and `-f` values, when `github.project_assign` allows it. A missing setting blocks it.

The extra permissions default to block, and a missing key counts as block. A custom delivery choice asks about each. A blocked `git` group or an employer block on any of them wins.

A chained commit or push runs only when `git.chain` is not block and the guard can resolve, before anything runs, which directory and branch each command will use. Every other commit and push rule still applies to each command in the chain.

- Accepted: commands joined by `&&`, `;` or a new line, with an optional `cd DIR` or `pushd DIR` before `&&` using a plain absolute or relative path. The branch is read from that directory, including a subdirectory of a repository.
- Denied: anything it cannot resolve statically. That covers pipes, `||`, `&`, subshells, groups, loops, conditions, `eval` and `source`, `$(...)` or backticks anywhere in the command, a `cd` target that uses variables, `~`, `-`, globs or `CDPATH`, and a `cd` followed by `;` or a new line.
- Denied: a command before the commit or push that may switch branch or change push settings, such as `checkout`, `switch`, `reset`, `merge`, `rebase`, `pull`, `branch` with a name, `config` writes, `remote`, `worktree`, `stash`, `init`, `clone`, `gh pr checkout`, `gh pr merge` and `gh pr close`. It also denies a git call with options it cannot parse.
- Not covered: what a script or another program in the chain does, such as a test runner that switches branch.

With `git.ai_attribution` blocked, the guard denies `git commit`, `git merge`, `gh pr create`, `gh pr edit` and `gh pr merge` when an argument contains a `Co-Authored-By` trailer (separator `:` or `=`) that names a tool by vendor address or model name, or a "generated with", "created with" or robot-emoji footer for one. That covers `-m`, `--message`, `--trailer` and heredoc messages. A human co-author passes, and so does a message that only mentions a tool. Searching for the phrase with grep or `git log --grep` stays allowed.

The guard cannot read `-F` files, `--body-file` files, editor messages or text assembled before the command, and quoting tricks such as `$'...\x61'` hide a name from it. It does not cover `gh pr comment` or `gh pr review`, or tools that its list does not name.

Stop the client writing the text first (see [agents/compatibility.md](../agents/compatibility.md#stop-clients-adding-attribution)). CI backs the guard with `python3 -m scripts.attribution --range BASE..HEAD --env PR_TITLE --env PR_BODY` on every pull request except Dependabot's, including when its title or body is edited. It prints only commit hashes and variable names. A GitHub squash merge copies the branch commit messages unless the repository sets the squash message to the pull request body.

Rollback to a guard that predates this control stops enforcing it. Rollback prints a warning when the profile does not allow the control, and refuses it when the control is a mandatory block.

Choose defaults or custom during configuration. Work starts with delivery blocked. Employer blocks recorded in mandatory_blocks cannot be removed through an ordinary update. An editable pack choice that conflicts with the work default is reviewed individually. A blocked group wins. To open a PR without pushing, use an already published branch and put `--head BRANCH` immediately after `gh pr create`. FF treats other forms as potentially pushing. Commands that may also stage or commit can require multiple permissions.

Chat instructions narrow the agent's authority immediately. Hooks see tool events and the applied profile. They cannot infer a new restriction from conversation text. To enforce a new ban outside the conversation, set the relevant blocks through the approved profile update and verify native restrictions before delegating. Keep prohibited capabilities unavailable through other channels.

## Knowledge and recovery

Select Markdown read, create, update and delete permissions independently. The guard checks direct vault paths and takes the stricter result when a recognized Obsidian operation also has an app permission. A patch move requires source read and deletion plus destination access. Shell mutations inside a vault conservatively require all four permissions. Use the versioned helper for FF notes. Keep private subdirectories excluded in the vault application and every client. A named note or computed path may hide its location from the guard.

A historical snapshot must match its original exact file set and digest. Updating an older managed installation can retain that snapshot. Rollback refuses older schemas when the current profile needs mandatory Git options, vault controls, repository mappings or integration fallback rules they cannot enforce. Keep the approved guard in place if that happens. Do not remove protections to permit a rollback. Reverify after changing guard code.
