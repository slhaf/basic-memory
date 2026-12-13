---
name: bm-setup
description: Choose the remote Basic Memory project and configure Antigravity memory workflows.
---

Call bm_project_list through the configured MCP server. Show reachable projects
and ask the user to select the primary project and any read-only secondary
projects. Ask whether settings should be user-level
(~/.gemini/config/basic-memory.json) or workspace-level (.agents/basic-memory.json).
Preserve unrelated keys and write a basicMemory object with primaryProject,
secondaryProjects, focus, sessionProfile (general or coding), rememberFolder
(default agy/remember), recallTimeframe (7d), and placementConventions.
Explain and let the user opt out of recallOnTurn (default true; one bounded
remote search for each new user turn) and rememberOnStop (default true;
consider durable knowledge after substantive completed work, not a checkpoint;
use an existing checkpointOnStop value as a fallback when migrating).
Persist both as JSON booleans.
For coding profile verify a stable repository identity with Git and ask the user
to confirm it before writing repository. Use the MCP tools to inspect the chosen
project; seed missing schemas only with user approval, never overwrite existing
schemas automatically. Do not install a local BM database or change the remote URL.
