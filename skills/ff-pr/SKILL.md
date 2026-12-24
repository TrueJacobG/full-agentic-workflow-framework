---
name: ff-pr
description: Prepare commits and pull requests with evidence, delivery checks and rollback instructions.
---

Read the repository template and permission boundary. For manual delivery leave the diff intact for the human and offer a commit message. Otherwise inspect staged paths and separate unrelated work. Use an imperative Conventional Commit and a short reason in the body. Run the writing pass on commit and PR text.

Use the repository vocabulary. Summarize the observable change and rationale. Include actual before and after evidence, tests run and checks missing, user impact, deployment order, risk and reversal. Include the ticket link when applicable. Follow the selected title convention. Never expose private notes in shared text. Never bypass hooks or protections. Write commit and PR text without AI attribution, such as a Co-Authored-By trailer or a generated-with footer, unless git.ai_attribution allows it.

One PR per repository. After creation attach the PR through the available client integration, monitor checks, handle failures on the same branch and verify review completion. Respect manual merge, protected repositories and release gates. After authorized squash merge verify integration and ownership before cleaning up. Return the URL and concise checks.

Check staging (git.add), commit (git.commit), push (git.push and github.push), PR creation (github.create) and merge (github.merge) separately. Apply the stricter of the current request and applied policy. An implementation request activates standing preset authority within scope. Autonomous includes merge after successful required checks and reviews. Work leaves every one of these steps to the user. Legacy profiles need delivery approval unless separately authorized. If a local review is requested, stop with unstaged changes unless staging was separately requested. Never bundle an unapproved action into another command, delegate it or substitute a web or provider operation. Use an existing published branch and explicit head for a PR without a push. Treat auto-merge as merge.
