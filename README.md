![Full Framework — Full Agentic Workflow Framework](assets/header.svg)

<p align="center">
  <a href="https://github.com/TrueJacobG/full-agentic-workflow-framework/actions/workflows/checks.yml"><img alt="Verification on macOS" src="https://github.com/TrueJacobG/full-agentic-workflow-framework/actions/workflows/checks.yml/badge.svg?branch=main"></a>
  &nbsp; <a href="LICENSE">MIT license</a> &nbsp; · &nbsp; macOS &nbsp; · &nbsp; Python 3.11+ &nbsp; · &nbsp; Git
</p>

**Use the same engineering workflow across Claude Code, Codex, GitHub Copilot CLI and Antigravity CLI.** Keep your work Mac’s restrictions, your personal Mac’s preferences and each repository’s conventions separate.

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp; · &nbsp; <a href="core/onboarding.md">Agent instructions</a> &nbsp; · &nbsp; <a href="agents/compatibility.md">Compatibility</a> &nbsp; · &nbsp; <a href="security/README.md">Security</a> &nbsp; · &nbsp; <a href="#updates-and-recovery">Recovery</a>
</p>

## For humans only

Getting AI to write code is super fast and easy. Getting it to do what you actually need is a bit trickier. And keeping up with all the new tools and ways of working with AI feels like a second job nowadays.

That’s why I put this repo together. This is **MY** way of working. These are the tools I use and the rules that helped me ship better code. Hopefully you can learn from a few of my mistakes and save yourself some time.

You probably have your own way of doing things. Keep what works for you. If all you take from this repo is one rule for how your agent reviews a PR, that’s fine by me. I just wanted to show you a different (maybe better) way to do it.

## Quick start

Paste this into any supported agent. You only need one session to guide setup for all four.

```text
Set up Full Framework from https://github.com/TrueJacobG/full-agentic-workflow-framework.
Review the source and follow core/onboarding.md for every selected installed client.
Ask before inspecting private paths or changing anything. Stop at the migration preview until I approve.
```

If you already have a trusted clone, start from its root. Start the interactive setup below. It detects CLIs on PATH and asks before saving a private draft. Existing configurations stay in place until you approve installation.

```sh
python3 -m scripts.cli configure --apply
```

## What changes on your Mac?

| Python handles | Your agent guides you through |
| --- | --- |
| Finding repositories without reading source bodies | Learning how each codebase is structured and tested |
| Previewing instructions, 8 optional FF skills and new hook files | Choosing among 27 integrations, resolving conflicts and verifying native permissions |
| Backing up managed files and checking for drift | Verifying fresh sessions and recovering manual settings |

The installer uses the Python standard library. Selecting a service doesn't connect an account. Test real restrictions in each client before using it for work.

## Explore the framework

| Guide | What you'll find |
| --- | --- |
| [Task workflow](core/workflow.md) | When to run a quick check, plan a feature or isolate work in a Git worktree |
| [Engineering standards](standards/README.md) | Select task-specific guides by module, file and technology |
| [Integration packs](integrations/catalog.md) | Setup, permissions, verification and removal for individual services |
| [Upstream skills](dependencies/README.md) | Review [41 pinned skill choices](dependencies/catalog.md) and choose which to trust |
| [Private profile](profile.example.json) | Start with a machine-specific set of choices |

## Everyday use

| Ask for | Expected behavior |
| --- | --- |
| Update translations | Run the established procedure and check the diff |
| Answer a question from business | Read the code, ask you for missing data with safe SELECTs, then draft a reply in your voice |
| Investigate a ticket | Gather linked evidence first and ask about unresolved decisions |
| Build a feature | Agree on scope and tests, improve touched code, verify and respect delivery limits |
| Continue a task | Recheck the latest private note against current sources |
| Audit this module | Prioritize findings, then offer a PR or a specification with tasks |

There are eight skills. Everything else is a short page that loads only when a step needs it.

| Skill | Use it for |
| --- | --- |
| [ff-answer](skills/ff-answer/SKILL.md) | A question from business or support about how the system behaves |
| [ff-investigate](skills/ff-investigate/SKILL.md) | A bug, a slow page or a failed build |
| [ff-plan](skills/ff-plan/SKILL.md) | A plan, with questions until nothing important is open |
| [ff-check](skills/ff-check/SKILL.md) | Local tools on changed code |
| [ff-review](skills/ff-review/SKILL.md) | Behavior, guesses, a list of deleted, skipped or loosened tests, simplicity |
| [ff-pr](skills/ff-pr/SKILL.md) | Commit and PR text, then CI failures and comments |
| [ff-notes](skills/ff-notes/SKILL.md) | Notes that let another session or tool continue |
| [ff-setup](skills/ff-setup/SKILL.md) | FF itself: settings, integrations, updates, repairs |

The [flow](core/workflow.md) shows how they fit together. No daemon, scheduled local scan or usage telemetry.

## Commands and private state

Run commands in the trusted checkout. If you skipped the interactive draft, inspect the example before copying. Keep local/ private even though Git ignores it. Never store credentials there.

```sh
mkdir -m 700 local
cp -n profile.example.json local/profile.json
```

Review the draft privately. Select individual skill IDs, protected paths and exceptions. Use [onboarding](core/onboarding.md) to review employer restrictions, existing files and individual conflicts.

Preview discovery, pack routes and source downloads. Run discovery with consent to save the inventory. If you selected upstream skills, stage and inspect each publisher before previewing install. Add `--apply` to an individual command to request a write. It asks for `APPLY` interactively. The discovery script skips hidden directories, generated directories, linked folders, vaults, private directories and the framework itself. Source evaluation is a separate guided step.

```sh
python3 -m scripts.cli discover
python3 -m scripts.cli packs
python3 -m scripts.cli stage
python3 -m scripts.cli stage --apply
python3 -m scripts.cli install
python3 -m scripts.cli install --apply
python3 -m scripts.cli doctor
```

## Permission presets

Choose a preset during setup. Personal installations default to Autonomous and work installations to Work. Existing profiles keep their current rules until you choose a preset. Individual settings, repository rules and employer restrictions still apply.

| Preset | Ordinary dependencies and local development | Delivery for a requested implementation |
| --- | --- | --- |
| Autonomous | Allow | Merge after successful checks and required reviews |
| Work | Confirm | Stop when the change is tested. You stage, commit, push, open the PR and merge |

Review-only requests stay read-only. You can narrow any task, for example “keep this local”. Confirm consequential risks such as production writes or publication of private data. Presets set defaults for selected integrations only. Review the exact changes before switching, including any previous custom choices the preset would replace.

To switch an existing installation, run these commands from the trusted checkout. Inspect the preview before each write. Use `work` instead of `autonomous` as needed. An older profile with `balanced` or `restricted` keeps working with the rules you reviewed.

```sh
python3 -m scripts.cli repair
python3 -m scripts.cli repair --apply
python3 -m scripts.cli preset --name autonomous
python3 -m scripts.cli preset --name autonomous --apply
python3 -m scripts.cli update
python3 -m scripts.cli update --apply
python3 -m scripts.cli doctor
```

Repair checks manually registered snapshots. Review changes in the guard code before activating a new revision. Skip the repair write if the preview found no changes. The preset command saves a draft. Only update activates that draft. Keep a private copy of custom settings for reversal. Restore those settings through a reviewed update before reverting to a guard that cannot read the new fields.

The generated session omits the machine-wide integration list. Run `python3 -m scripts.cli policy --core` for general rules. Use `--pack github` for one selected provider or `--repo /absolute/primary` for the mapped repository. A repository entry may include an optional `packs` list of selected IDs. These filters control context only. Enforcement uses the full applied policy.

GitHub repository creation, descriptions, topics, pull requests and pushes have separate controls. For a one-time Codex shell approval see [confirmation and repair](agents/hooks.md#confirmation-and-repair).

Ask your agent to change any editable FF setting. For example, “Ask me before pushing instead of blocking pushes.” The agent shows the lasting effect and asks once, then applies and checks the approved update. A single policy prompt covers all files shown in that update. Unrelated changes and conflicts need separate review. Mandatory restrictions remain in force. See [Changing FF policy](skills/ff-setup/SKILL.md#change-a-setting).

The preview lists paths, operations and changes to the applied policy. On the first install, review every conflict and type `APPLY` once for all selected clients. Any other answer cancels the entire installation. Later policy changes still require individual review. Review the [hook formats](agents/hooks.md) and [security limits](security/README.md) before enabling hooks. Unrecognized hook settings require manual reconciliation. Use `python3 -m scripts.cli policy` privately to check active restrictions. Keep its output off public tickets and logs.

Integrate preserves existing regular instruction text and refuses collisions with skills or links. Resolve conflicts first. Replace can replace selected symlinks without reading their targets. Backups preserve the link itself. Keep its original target. Changes to managed files outside FF stop automatic updates. Deselecting a client or skill proposes restoring its original files. Doctor checks file drift, availability and pending changes. Use ff-setup for the broader guided checks.

## Work readiness

Configure delivery operations independently. Work defaults to human delivery. Record mandatory employer blocks during setup. Resolve editable conflicts individually. Always apply stricter instructions from the current task.

AI attribution in commit and pull request text, such as a `Co-Authored-By` trailer, is blocked by default. See [delivery controls](security/README.md#delivery-controls) for what the guard can and cannot see.

Restart the clients after installation. Run the harmless checks in the [verification guide](security/README.md#verify-work-controls). For personal presets, doctor runs synthetic checks and verification requests one fresh-session confirmation per changed client. Work and legacy profiles retain the full checklist. A missing client, failed check or stale confirmation keeps work mode unready. Personal mode reports verification gaps as warnings.

```sh
python3 -m scripts.cli verify --apply
python3 -m scripts.cli doctor
```

## Updates and recovery

Managed hooks run an approved snapshot outside the checkout. Other framework content, including guidance read directly from the checkout, can change on pull. Review incoming changes first. Use ff-setup to review pinned sources and approvals. Weekly GitHub workflows propose revisions only when repository permissions permit automated PRs. Never enable extra permissions silently.

```sh
git pull --ff-only
python3 -m scripts.cli update
python3 -m scripts.cli update --apply
```

For a guard regression preview and approve a return to the previous managed guard revision. This retains current permissions and leaves skills and workflow files alone. Restart, renew client trust where needed and verify again. The next update will propose the checkout version again.

```sh
python3 -m scripts.cli rollback
python3 -m scripts.cli rollback --apply
```

Original managed files live under ~/.ff-backups/original/ by installation ID with relative paths. Updates retain the five most recent managed snapshots. A symlink backup starts with a NUL and symlink descriptor. Preserve state.json. Managed files are private. Restoration preserves original regular file permissions. Writes use temporary files with best-effort rollback on I/O errors. After an interruption inspect backups and the affected paths before retrying.

Undo manual registrations using the local ledger, especially hooks referencing this checkout. Preview and restore managed files.

```sh
python3 -m scripts.cli uninstall
python3 -m scripts.cli uninstall --apply
```

Keep the clone until restoration is verified. For a clean removal ask separately about moving the clone to Trash after preserving local customizations, unpushed work and any nested vault. Never remove an existing vault. Keep FF-created notes and backups by default.

## Development

Use a Python environment containing pytest and pytest-cov for behavior and coverage, Ruff for formatting and lint, and mypy for static checks. These are development tools only. Tests exercise temporary homes. Real client checks require a separate approved session.

```sh
ruff format --check .
ruff check .
mypy scripts hook.py tests
python3 -m pytest --cov
```

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request and [SECURITY.md](SECURITY.md) to report a vulnerability. [MIT license](LICENSE). External tools and skills retain their own licenses.

## Working across repositories

The profile wizard asks for approval section by section. Choose one notes folder for everything or one per project. A project without a folder of its own never uses another project's. Obsidian is optional. Configure knowledge permissions separately from app integrations. Existing profiles without knowledge permissions keep their Obsidian rules until reviewed.

For each primary checkout, name related projects, shared specs, the note destination and any style conflict. An optional private profile entry looks like this when the workspace and vault are already approved.

```json
{
  "repositories": {
    "/workspace/store": {
      "related": ["/workspace/api", "/workspace/tests"],
      "specs": ["/workspace/specifications"],
      "vault": "/workspace/notes/store",
      "style": false
    }
  }
}
```

Here the store uses its own JS and TS lint. FF still loads the selected guides on demand. On behavior changes, update existing specifications in the same task and ask before creating a new specification. Keep decisions and progress in the private [Markdown notes](skills/ff-notes/SKILL.md).

Use [task commands](core/isolation.md#task-commands) to register writers, recover interrupted sessions and verify squash merges. Follow [environment isolation](core/isolation.md) for parallel services. The registry coordinates participating writers. It cannot lock out other programs.
