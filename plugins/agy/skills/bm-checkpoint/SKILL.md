---
name: bm-checkpoint
description: Save a deliberate, immutable, resumable Antigravity handoff to the selected Basic Memory project.
---

Use when explicitly requested or when Stop asks for durable memory maintenance
and a handoff is genuinely valuable. Do not write a checkpoint for trivial work
or duplicate a checkpoint already made this turn. Use bm-decide or bm-remember
when a smaller note is more appropriate.

Read the user-level ~/.gemini/config/basic-memory.json and nearest workspace
.agents/basic-memory.json; workspace keys override user keys. Require a selected
primaryProject (use bm-setup when absent). Never write to secondary projects.
Use the bm-writing skill.

Gather the actual objective, latest intent, meaningful changes, verification
performed, decisions, unresolved work, and the exact next action. Inspect the
live repository as needed: status, branch, SHA, changed paths and tests.
Do not claim tests or outcomes that were not verified. Separate durable facts
from transient machine state. Do not save secrets or dump transcripts.

Write a unique timestamped note, directory captureFolder (default agy/<repo>),
tags agy/checkpoint, type agy_session, status open, project primaryProject,
started timestamp, cwd, username, hostname, capture deliberate, agent agy.
Use host-provided session_id and model exactly when present; otherwise omit.
For a coding profile with a confirmed repository identifier, use type
coding_session and add repository, repo_root, branch, git_sha and any verified
pull request metadata required by the shared coding-session schema.

When host session_id is known, search primaryProject for agy_session and
coding_session with filters agent=agy and the exact session_id; verify the
most recent earlier checkpoint by reading it. Add a continues relation to that
note if confirmed. Never infer session identity from the repository or topic.

Use bm_write with project=primaryProject, overwrite=false and
output_format=json. Require action=created. Use a unique title suffix on
ALREADY_EXISTS; never overwrite a checkpoint. Return the exact permalink/path
and the /bm-orient command to resume it.
