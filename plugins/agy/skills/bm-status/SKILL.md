---
name: bm-status
description: Inspect remote Basic Memory reachability and Antigravity project mapping.
---

Call bm_project_list over MCP and report real reachability. Read
~/.gemini/config/basic-memory.json and the nearest .agents/basic-memory.json;
workspace keys override user keys. Report primaryProject, secondaryProjects,
sessionProfile, repository and capture/remember folders. Search recent
agy_session and coding_session notes in the selected project, and active tasks.
Check that the native SessionStart hook is enabled via /hooks. Do not confuse
a local BM CLI version with remote server reachability. AGY checkpoints are
deliberate, not automatic after context compression.
