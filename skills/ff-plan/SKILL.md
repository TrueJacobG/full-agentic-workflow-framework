---
name: ff-plan
description: Plan a change before coding it. Gathers the ticket, code and specs, asks until nothing that matters is open, then agrees on scope and tests. Use for a feature, a spike, a risky change, or "grill me".
---

## 1. Gather

Read the ticket with its comments, epic, linked issues, designs, boards and specs, the note for this task and the code it touches. Follow a link once. Check the repositories mapped to this one for callers, consumers and shared specs. Note what you could not open and what contradicts. For a library or vendor question use guides/research.md.

## 2. Ask, look again, repeat

List what is still open. Ask about it, up to four questions at a time, each with your recommendation and what the answer changes. Check the answers against the code. New questions often appear, so go round again until nothing that affects the outcome is open, or the user says to decide for them.

- Never fill a gap with a guess, a test or a fixture. When it depends on production data, ask for it with a SELECT as in ff-answer.
- Skip questions that change nothing for the user, such as formatting.
- When the request costs more than it gives or breaks something, say so with evidence and offer a simpler way. The user decides.

## 3. Write the plan

Keep it short. What changes and what does not, examples of right behavior, which test proves each one and what it misses, which specifications need an update, risks for data, security and older clients, and how to undo it. End with **Decided for you**: every choice you made without asking. Split large work into pieces that can be checked one at a time. For a spike set a time limit and end with go, ask or stop.

A small change needs two lines: what changes and the one check that proves it.

## 4. Go on or stop

A request to plan stops here. When the user asked for the change itself, go on unless something that matters is still open. Then work one failing test at a time: see it fail for the right reason, then write just enough to pass. Reopen a decision only on new evidence. A yes to the plan is not a yes to publish.
