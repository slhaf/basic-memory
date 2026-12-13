#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "basic-memory @ git+https://github.com/basicmachines-co/basic-memory@v1.1.0",
#     "fastmcp==4.2.7",
# ]
# [tool.uv]
# compile-bytecode = true
# override-dependencies = ["fastmcp==4.2.7"]
# ///
"""Native AGY SessionStart adapter; shares upstream BM brief generation."""
import json
import sys
from dataclasses import replace
from pathlib import Path

def settings(directory):
    cfg = {"captureFolder": "agy/" + directory.name}
    paths = [Path.home() / ".gemini/config/basic-memory.json"]
    for parent in (directory, *directory.parents):
        p = parent / ".agents/basic-memory.json"
        if p.is_file():
            paths.append(p)
            break
    found = False
    for p in paths:
        if p.is_file():
            found = True
            try:
                block = json.loads(p.read_text())["basicMemory"]
                if not isinstance(block, dict):
                    raise ValueError("invalid mapping")
                cfg.update(block)
            except (ValueError, KeyError, OSError):
                return {}, True
    return cfg, found

def main():
    from basic_memory.cli.commands import hook
    import remote_search
    payload = json.load(sys.stdin)
    cwd = Path(payload.get("cwd") or Path.cwd()).resolve()
    cfg, configured = settings(cwd)
    remote_search.configure(hook)
    profile = replace(hook.PROFILES[hook.Harness.codex],
        default_capture_folder="agy",
        session_note_type="agy_session",
        recall_session_types=("agy_session",),
        setup_nudge="Run /bm-setup to select a Basic Memory project.",
        status_hint="Run /bm-status to check the connection.",
        pin_tip="Pin a project with /bm-setup.")
    brief = hook._build_brief(profile, cfg, configured)
    print(json.dumps({"injectSteps":[{"systemMessage":{"systemMessage":brief}}]}))

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Basic Memory AGY hook: {type(exc).__name__}", file=sys.stderr)
        print("{}")
