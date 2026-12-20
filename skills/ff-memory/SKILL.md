---
name: ff-memory
description: Maintain a current private ticket note or resume substantial work across sessions.
---

Skip trivial work. Select the authorized vault and task directory. Resolve the real path and enforce exclusions before reading, searching or writing. If access or vault choice is ambiguous, ask. Never publish private content. Use the validated ticket ID as filename, otherwise a short safe slug. Reject separators, traversal and links. Find an existing note before creating another.

Read the task and current evidence. Update one concise Markdown note in place with objective, links, confirmed decisions, findings, current checklist, open questions, specification gaps and final result. Remove obsolete claims. Preserve human notes and stop on concurrent edits. No transcripts or chronological decision logs. Refresh after material decisions and before a handoff. On resume verify against the ticket, specification and actual code. Suggest shared corrections with approval. Use Mermaid for technical diagrams and Canvas for maps. Use Excalidraw only when approved.

From the trusted FF root run `python3 -m scripts.tasks note ABC-123 --vault 0` for the first approved vault. Use the returned version or absent on the same command with `--apply-version VERSION`. Provide a JSON object on stdin with objective and optional references, decisions, findings, plan, progress, questions, gaps, result and next. Use plain strings or lists of one-line strings. Stay within 8,000 UTF-8 bytes including headings. Send the complete current summary. Verify the resulting note. FF only updates its own marked files under Tasks and stops on a version mismatch. The helper requires explicit obsidian.read and permission for the applicable obsidian.create or obsidian.write operation. Never broaden permissions to make a save succeed.

When the exact create or write action is set to ask, the helper displays the complete replacement, target and current version on the controlling terminal. Keep it private. Let the user type APPLY there for this change only. Without a trusted interactive terminal, leave the note unchanged. A refusal, blocked read, changed version or redirected path ends the attempt. Never pipe consent alongside note JSON or save approval for a later write.
