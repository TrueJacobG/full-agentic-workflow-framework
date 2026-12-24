---
name: ff-check
description: Check changed code on this machine before review, with the project's own checks and pinned local tools. Covers Java, Ruby, TypeScript, database migrations and HTTP APIs.
---

Run after coding and before ff-review. Everything runs on this machine. Nothing is added to the project.

1. Run the project's own formatter, lint, type check and the tests of the changed code.
2. Pick the rows that match the changed files and read only those parts of guides/check-tools.md in the FF root. No match means nothing more to do.

| Changed | Tool | What it finds |
| --- | --- | --- |
| Java, Ruby or TypeScript | Language server | Callers of a changed public symbol, new errors |
| Java, Ruby or TypeScript with tests | diff-cover | Changed lines that no test runs |
| Java, Ruby or TypeScript | ast-grep | Failures that disappear silently |
| Postgres migration | Squawk | Locks and unsafe steps |
| HTTP route with an OpenAPI schema | Schemathesis | Answers that break the schema |

3. Check each finding in the code. Fix what this change caused and run that tool again. Report older problems without fixing them. Never silence a rule to get a clean result.
4. Give ff-review the commands, what is left and what could not run. Three lines are enough when all is clean. A tool that did not start is a gap, never a pass. A line that a test runs is not yet a line that a test checks, so ff-review still reads the tests.
