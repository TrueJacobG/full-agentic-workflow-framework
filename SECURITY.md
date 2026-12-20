# Security policy

## Reporting a problem

Report a vulnerability privately through [GitHub security advisories](https://github.com/TrueJacobG/full-agentic-workflow-framework/security/advisories/new). Do not open a public issue for it, and do not include real credentials, tokens or private paths in a report.

Useful reports include a way to get the guard to allow an action that [security/README.md](security/README.md) says it denies, a path where FF reads or writes a protected location, and a way to make an install apply a change without the approval it describes.

Not vulnerabilities: the limits that guide already lists, such as computed paths, arbitrary code, aliases, clients that fail open on a hook timeout, and operations the guard cannot see.

## Supported versions

Only the current `main` receives fixes. FF has no tagged releases. Managed installs run a frozen guard snapshot, so a fix reaches a machine after `python3 -m scripts.cli update --apply` and a new verification.

## What to expect

This is a personal project, so there is no response-time guarantee. Reports are read, and a confirmed problem is fixed on `main` before details are published.
