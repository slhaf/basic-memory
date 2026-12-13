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
"""Native AGY lifecycle adapter sharing upstream BM brief generation."""
import asyncio
import json
import sys
from dataclasses import replace
from pathlib import Path

from lifecycle import (claim, injection, recall_rows, safe_query, stop_result,
                       top_level, turn_from_transcript, workspace)


def settings(directory):
    cfg = {"captureFolder": "agy/" + directory.name if directory else "agy",
           "recallOnTurn": True, "checkpointOnStop": True}
    paths = [Path.home() / ".gemini/config/basic-memory.json"]
    if directory:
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


def session_start(payload, cfg, configured):
    if not top_level(payload) or not claim(payload, "start", "session"):
        return {}
    from basic_memory.cli.commands import hook
    import remote_search
    remote_search.configure(hook)
    profile = replace(hook.PROFILES[hook.Harness.codex],
        default_capture_folder="agy",
        session_note_type="agy_session",
        recall_session_types=("agy_session",),
        setup_nudge="Run /bm-setup to select a Basic Memory project.",
        status_hint="Run /bm-status to check the connection.",
        pin_tip="Pin a project with /bm-setup.")
    brief = hook._build_brief(profile, cfg, configured)
    return injection(brief)


def pre_invocation(payload, cfg):
    if (not top_level(payload) or payload.get("invocationNum") != 0
            or cfg.get("recallOnTurn", True) is not True):
        return {}
    primary = cfg.get("primaryProject")
    if not isinstance(primary, str) or not primary.strip():
        return {}
    turn = turn_from_transcript(payload)
    if turn is None:
        return {}
    query = safe_query(turn.prompt)
    if not query or not claim(payload, "recall-turn", turn.identity):
        return {}
    secondary = cfg.get("secondaryProjects", [])
    scopes = [primary]
    if isinstance(secondary, list):
        for ref in secondary:
            if isinstance(ref, str) and ref.strip() and ref not in scopes:
                scopes.append(ref)
    import remote_search
    args = {"query":query, "mode":"hybrid", "items":["note"],
            "page_size":5, "output_format":"json"}
    args["project" if len(scopes)==1 else "projects"] = primary if len(scopes)==1 else scopes
    response = asyncio.run(remote_search.call_search(args))
    return recall_rows(payload, json.dumps(scopes), response.get("results", [])) if response else {}


def run(payload):
    cfg, configured = settings(workspace(payload))
    event = payload.get("hookEventName", "SessionStart")
    if event == "SessionStart":
        return session_start(payload, cfg, configured)
    if event == "PreInvocation":
        return pre_invocation(payload, cfg)
    if event == "Stop":
        return stop_result(payload, cfg, turn_from_transcript(payload))
    return {}


def main():
    payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Basic Memory AGY hook: {type(exc).__name__}", file=sys.stderr)
        print("{}")
