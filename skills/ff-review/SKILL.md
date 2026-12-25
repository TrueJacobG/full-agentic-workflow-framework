---
name: ff-review
description: Review a change for right behavior, honest tests and simplicity. Also reviews screens, and audits a whole module on request.
---

Review only the requested diff, with enough code around it to follow the behavior. For a whole module use guides/audit.md. For a screen add guides/design.md.

1. **Behavior.** Follow one request that works and one that fails from start to end. Check the result against the ticket, the plan and the specification. Look at errors, old clients, migrations, permissions and personal data, and at the other repositories that depend on this.
2. **Guesses.** List every behavior the change decides that nobody asked for: a default, a limit, a rounding, an empty case, an order. Each needs a source or a question to the user.
3. **Tests.** Would each new test fail without the change? For Java, Ruby or TypeScript run `python3 -m scripts.testchanges --repo /absolute/repository` from the FF root. It lists every test that was deleted, skipped or got other checks, and what it could not read. In other languages find them in the diff. Show the user the old and the new expectation and why it changed. Never accept one just because the suite is green.
4. **Simplicity.** Layers, branches, options and dependencies nobody needs. Names, long functions, repeated code. Load the matching standards with `python3 -m scripts.standards`.

Each finding has a place, what goes wrong and the fix. Separate proof from taste. Drop duplicates.

**Who reviews.** A routine change needs one careful pass. Other code gets a reviewer with a fresh context when the client has one. Security, money, data integrity, migrations and supply chain get three, each with a different question from the list above. Reviewers read the same diff, edit nothing and start no reviewers of their own. If a required one is not available, say so and stop before delivery.

When asked only to review, return findings and change nothing. Otherwise fix what matters, rerun the affected checks and have only the affected part reviewed again. After two rounds stop and tell the user what is still open.
