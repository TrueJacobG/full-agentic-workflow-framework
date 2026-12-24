---
name: ff-plan
description: Plan meaningful engineering work, grill open questions, decompose spikes and obtain approval of test boundaries.
---

Read the applicable task and workflow sections. Resolve authorized ticket links and repository evidence first. Use size to scale the plan. Only legacy profiles require a size prompt. Use an approved grilling skill once if installed. Otherwise ask the unresolved questions that affect the outcome, up to four at a time. Recommend a choice with the practical cost. Check the answers against the code and ask again until nothing that affects the outcome is open or the user says to decide for them. List what you decided for them in the plan. Don't ask about formatting. Record only current decisions in the authorized task note.

For S agree on the change and one observable check. For larger tasks outline scope, affected modules and contracts, compatibility, security impact, migration, acceptance examples, delivery boundary and reversal. Identify what each test exercises and misses. For an uncertain spike time-box the investigation and finish with proceed, clarify or stop. Split delivery into verifiable vertical tasks with dependencies. Keep a single PR per repository unless explicitly changed.

Proceed on a clear implementation request under the selected preset. Pause for material open questions, a planning-only request or required approval. Work one failing behavior at a time. Verify it fails for the intended reason and implement only enough to pass. Reopen decisions only for material new evidence. Never infer authority to publish from planning approval unless the chosen delivery policy expressly grants it.

When the proposed implementation conflicts with the objective, explain the concrete failure or unnecessary cost. Give the simplest viable alternative and its trade-off. Prefer evidence from the target repository. Resolve consequential uncertainty before editing. Follow the user's informed decision unless it conflicts with a mandatory boundary. Reopen it only on new evidence.

## Specifications and dependencies

Consult the applied repositories entry for each primary checkout. Trace affected producers, consumers, libraries, integration tests and shared specs before deciding scope. Follow relevant links only. Include existing documentation updates in the implementation plan. Ask before creating a missing specification or resolving a genuine contradiction. A planning request alone never authorizes edits.
