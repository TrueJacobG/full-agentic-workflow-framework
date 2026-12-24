---
name: ff-notes
description: Keep one short private note per task and use it to continue in another session or AI tool. Also stores lasting facts about a repository or domain.
---

Skip it for small work. Notes are plain Markdown files. Obsidian is optional.

**What goes in.** Goal, links, decisions, findings, plan, progress, open questions, gaps in the specification, result and next step. For a handoff add the branch and worktree per repository, running services, session IDs and which checks passed. Replace what is out of date. No transcripts, logs, logins or personal data. Draw diagrams with Mermaid only. Link to the source instead of copying it.

**When.** After a decision that matters, before the context gets compacted and before a handoff.

**Save it** from the FF root:

1. `python3 -m scripts.tasks note ABC-123 --repo /absolute/primary` shows the current note and its version. Use the ticket ID, or a short slug. Add `--related PATH` for each other repository.
2. Run it again with `--apply-version VERSION`, or `absent` for a new note. Send a JSON object on stdin with objective and, as needed, references, decisions, findings, plan, progress, questions, gaps, result and next. Use strings or lists of one-line strings, at most 8,000 bytes. Send the whole current note, not a change to it.
3. FF writes under Tasks. For lasting facts use `--folder Repositories` or `--folder Domains` with a stable lowercase name, and link to the proof.

When projects use different note folders ask which one and pass `--vault INDEX`, counted from zero. When a project has none, ask where its notes belong and add it with ff-setup. Never use another project's folder. When FF asks for `APPLY` on the terminal, the user types it. A refusal or a changed version means stop: someone else edited the note. Keep what people wrote by hand. Never loosen a permission to save a note.

**Continue from a note.** Check the branch, local edits, the ticket, the specification and who else is working before acting. Do not ask again what is settled. Ask only about what changed. Permissions never carry over from another machine or session. Without a notes folder give the handoff in chat.
