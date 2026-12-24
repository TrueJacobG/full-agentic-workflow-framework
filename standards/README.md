# Choosing standards for a task

The [index](index.json) maps stable profile IDs to separate Markdown guides. Existing profiles keep their selections. Each guide applies only to its named language, framework, tool or concern. Framework guides under typescript also apply to JavaScript projects using that framework.

## Onboarding

Run discovery with approval. Each entry in the private inventory has a modules map keyed by repository-relative directory. A manifest starts a module. FF groups filename signals and language extensions under the nearest module. The scanner never reads dependency or source bodies. A Gradle file alone cannot establish Spring Boot, and TSX alone cannot establish React.

Use [the repository guide](../guides/discover.md) to verify technologies under the approved inspection policy. Record confirmed IDs per module in its private findings. Keep their evidence and verification commands current. An existing inventory without modules needs a fresh discovery pass. Recheck after adding a repository, moving a package or changing a toolchain.

## During work

Use the applied profile. The default `recommended` permits relevant guides. An explicit list limits selection to those IDs. An empty list skips FF standards. Mandatory protections, repository instructions, checks and established nearby conventions take priority. Never install a package or change a toolchain solely to follow a guide.

From the FF root pass the discovered repository's absolute path and one relative file. Use the primary repository's inventory for an approved worktree with the same layout. Add only confirmed topics needed for this change with `--use`.

```sh
python3 -m scripts.standards --repo /workspace/store --file service/src/main/java/Orders.java --use spring-boot api
```

This returns three paths with the recommended profile.

```text
standards/java/language.md
standards/java/spring-boot.md
standards/shared/api.md
```

For tests, select the actual runner, such as `--use junit`. For a Cypress spec ending in `.cy.ts`, language and Cypress are automatic. A unit test in a module with one detected Jest or Vitest config picks that runner. When multiple runners are detected, including browser runners, verify the runner for the file and pass it explicitly. An explicit runner overrides guesses. For a spreadsheet script add `--use excel`. Use `--use general` for cross-cutting design choices.

Read only the returned files, once per task. Union the paths for distinct kinds of changes. Skip repeats, unrelated modules and tools present only in neighboring code. No output means no matching enabled guide. On a command error check scope, inventory and the applied profile. Never load the whole tree as a fallback.
