# Parallel work

## Choosing a checkout

Use the repository's base, branch and worktree policy. Check existing worktrees, current branch, dirty files, active sessions, merge status and unfinished work. A clean checkout can still be occupied. Ask when uncertain. Reuse an existing task checkout only after confirming ownership. Never move or stash another task's changes.

For read-only work use the existing checkout. For edits, prefer existing native isolation. In direct mode stop on occupancy. In adaptive mode use a free checkout or isolate occupied work. Always mode isolates each new task. Fetch the approved remote base and branch from the verified base. In a free checkout fast-forward the default branch without rewriting local history. Use one writer per checkout. A ticket branch uses the exact identifier across repositories. A slug is lowercase kebab-case without a prefix. Resolve custom patterns and validate the resulting Git ref before creation.

Place isolated checkouts under each repository's .worktrees directory after verifying it is ignored and not linked elsewhere. Ask before adding an exclusion to local Git metadata. Never force a duplicate branch checkout. Restore only needed packages from the reviewed lockfile. Respect install script protections. Follow dependencies.add for ordinary packages needed by the task. Verify provenance, lifecycle scripts and lockfile changes. Confirm risky scripts, untrusted sources, major upgrades, registry changes, substantial licensing effects and unrelated removals. Never copy secrets. Isolate ports, Compose identities, test databases, browsers and build artifacts. Coordinate exclusive devices. Never reset shared resources. If isolation is uncertain, stop and ask.

## Task commands

From the FF root preview `python3 -m scripts.tasks workspace ABC-123 --repo /absolute/checkout --base main`. Substitute the approved ticket or slug and verified local base branch. Pass `--busy` when another session owns a clean checkout. Set repo_worktrees in the private profile to override the machine default by absolute repository path, for example `{"/workspace/service":"direct"}`. Review the plan before substituting `start` for `workspace`. For a writer add `--agent codex` (or the selected client ID) to `start`. It prompts before changing the checkout and registers the writer. For an authorized task the agent can confirm routine start, claim and release after verifying ownership, scope and isolation. For an existing task branch use `claim` with the same arguments after checking ownership. Isolation requires Git to ignore .worktrees in that repository.

Readers need no registration. For writers keep the returned session ID private. When editing stops run `release` with the same task, repo and base plus `--session ID`. The private registry under ~/.ff-backups survives restarts. An occupied checkout needs an ownership check. For a missing or abandoned checkout verify the prior writer is gone before explicitly releasing its claim. Never expire claims based on age.

Use `finish` after release only after confirming integration and exclusive ownership. It checks FF ownership, ancestry and local files before non-forced removal. It leaves branches intact. For a squash merge pass `--pr NUMBER` after refreshing the local base. FF checks the same-repository merged PR, exact head, branch, target and merge revision against local history. If GitHub access or proof is missing, retain the worktree. Clean up verified disposable outputs first. Any remaining ignored files block removal. For notes follow [ff-notes](../skills/ff-notes/SKILL.md).

## Running services side by side

Use this before starting services for an isolated task. Skip it for work that needs no services.

1. Check the repository launcher, test configuration and active sessions. Reuse an existing isolation mechanism. Identify ports, containers, persistent storage, background jobs and external effects. Never load a private environment file or copy credentials between checkouts.
2. Choose a unique public instance label such as `ff-<task>-<slot>`. Keep the private session ID out of resource names. Keep the instance name and assigned ports in the current private task note. Prefer a dynamically allocated localhost port. Otherwise check the approved port range, bind once and retry a collision without terminating the other listener.
3. For Docker Compose use `docker compose -p ff-<task>-<slot> up -d` only after reviewing the services and obtaining permission. Check explicit container names, published host ports, bind mounts, external networks and named volumes. A project name alone cannot isolate those. Use reviewed overrides or stop and ask.
4. Use local disposable databases and Redis instances with distinct storage. Check the application's resolved target through sanitized status information before migrations or tests. Never share a queue with another task. Disable scheduled jobs and real webhooks in the test instance.
5. Keep dependency trees, mutable build caches, downloads and test reports separate. Use the chosen agent browser with a fresh test context and local base URL. Never take over a personal profile.
6. Stop only processes started by this session. For Compose verify the project and use the same project name to stop its services. Preserve volumes. Remove only reviewed disposable artifacts created by the task, using a scoped repository cleanup command. If the origin of a file is unclear, leave it and report the blocked cleanup.
