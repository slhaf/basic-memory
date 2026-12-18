#!/usr/bin/env python3
"""Build and optionally install native remote Basic Memory client plugins."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")

def validate_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or parts.fragment or parts.query:
        raise ValueError("Provide the full HTTP(S) MCP URL without credentials, query, or fragment")
    return url

def copy_tree(source, target):
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

def generate(target, url, output):
    url = validate_url(url)
    if target == "pi":
        # The Pi package is already remote-aware (mcpUrl config + remote-mcp.ts);
        # no build-time patching needed. Native MCP handles model tools and the
        # note browser; mcpUrl routes checkpoint recall/capture to the remote.
        bundle = output / "pi"
        copy_tree(ROOT / "integrations/pi", bundle)
        return bundle
    if target == "codex":
        bundle = output / "codex-marketplace"
        plugin = bundle / "plugins/codex"
        copy_tree(ROOT / "plugins/codex", plugin)
        launcher = plugin / "hooks/session_start.py"
        source = launcher.read_text()
        anchor = "    from basic_memory.cli.main import app\n"
        if source.count(anchor) != 1:
            raise RuntimeError("Upstream Codex hook changed; review remote adapter")
        launcher.write_text(source.replace(anchor, anchor +
            "    from basic_memory.cli.commands import hook\n"
            "    import remote_search\n"
            "    remote_search.configure(hook)\n"))
        market = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        market["name"] = "basic-memory-remote"
        market["interface"]["displayName"] = "Basic Memory Remote"
        write_json(bundle / ".agents/plugins/marketplace.json", market)
        write_json(plugin / ".mcp.json", {"mcpServers":{"basic-memory":{"url":url}}})
        for path in plugin.rglob("*.md"):
            s = path.read_text()
            path.write_text(s.replace("codex@basic-memory", "codex@basic-memory-remote").replace("The plugin bundles an `.mcp.json` that starts\n   `uvx basic-memory mcp`.", "The remote plugin connects to its configured MCP URL."))
    else:
        bundle = plugin = output / "agy"
        copy_tree(ROOT / "plugins/agy", plugin)
        (plugin / "assets").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "plugins/codex/assets/logo.png", plugin / "assets/logo.png")
        write_json(plugin / "mcp_config.json", {"mcpServers":{"bm":{"serverUrl":url}}})
        # Host-independent skills are reused; setup/status and checkpoint identity
        # are adjusted below. AGY has no Codex-specific approval configuration.
        for name in ("bm-writing", "bm-orient", "bm-remember", "bm-decide", "bm-share", "bm-checkpoint"):
            src = ROOT / "plugins/codex/skills" / name / "SKILL.md"
            dest = plugin / "skills" / name / "SKILL.md"
            dest.parent.mkdir(parents=True, exist_ok=True)
            s = src.read_text().replace("~/.codex/basic-memory.json", "~/.gemini/config/basic-memory.json").replace(".codex/basic-memory.json", ".agents/basic-memory.json")
            if name == "bm-checkpoint":
                # Adapt host-specific fields only; keep upstream evidence,
                # writing, lineage, graph and confirmation contracts intact.
                s = s.replace("post-compaction SessionStart context", "explicit checkpoint request")
                s = s.replace("`session_id`, `agent`, `codex_turn_id`, `trigger`, and `model`", "`session_id`, `agent`, `trigger`, and `model`")
                start = s.index(" For older requests supplying only")
                end = s.index("\n\n## Write", start)
                s = s[:start] + s[end:]
                s = s.replace("  - `codex_turn_id: <host-provided Codex turn id>`, when supplied\n", "")
                s = s.replace("   Also search legacy notes with\n   `filters={\"codex_session_id\": \"<exact host-provided id>\"}`.\n", "")
                s = s.replace("Page through both searches", "Page through the searches")
                s = s.replace("Confirm the exact `agent`/`session_id` pair, or the exact\n   legacy `codex_session_id` when shared identity is absent.", "Confirm the exact `agent`/`session_id` pair.")
                s = s.replace("When no project is pinned, discover projects with `bm_project_list()`", "When no project is pinned, discover projects with `bm_project_list()`")
                if "codex_session_id" in s or "codex_turn_id" in s:
                    raise RuntimeError("Upstream checkpoint metadata changed; review AGY adaptation")
            s = s.replace("codex_session", "agy_session").replace("Codex", "Antigravity").replace("codex", "agy").replace("$bm-", "/bm-")
            if name == "bm-orient":
                s = s.replace("general and legacy Antigravity checkpoints", "general Antigravity checkpoints")
                s = s.replace("Do not query\nlifecycle trace: `bm hook flush` archives it locally and never promotes it into\nthe graph.", "Do not query lifecycle trace.")
            dest.write_text(s)
        copy_tree(ROOT / "plugins/codex/schemas", plugin / "schemas")
        old = plugin / "schemas/codex-session.md"
        s = old.read_text().replace("CodexSession","AgySession").replace("Codex","Antigravity").replace("codex_session","agy_session").replace("codex","agy")
        s = "\n".join(line for line in s.splitlines() if "agy_session_id" not in line and "agy_turn_id" not in line)
        s = s.replace("Legacy agy-specific session fields remain accepted for existing notes.", "")
        old.unlink()
        (plugin / "schemas/agy-session.md").write_text(s)
    shutil.copy2(ROOT / "plugins/remote/remote_search.py", plugin / "hooks/remote_search.py")
    write_json(plugin / "hooks/remote.json", {"url": url})
    return bundle

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client", choices=("codex","agy","pi","both"))
    p.add_argument("--url")
    p.add_argument("--output", type=Path, default=Path.home()/".local/share/basic-memory-remote")
    p.add_argument("--generate-only", action="store_true", help="Build plugin packages without installing")
    args = p.parse_args()
    client = args.client or input("Client [codex/agy/both]: ").strip()
    if client not in ("codex","agy","pi","both"):
        p.error("unknown client")
    try:
        url = validate_url(args.url or input("Remote BM MCP URL: ").strip())
    except ValueError as exc:
        p.error(str(exc))
    targets = ("codex","agy") if client == "both" else (client,)
    executables = {}
    if not args.generate_only:
        for target in targets:
            binary = shutil.which(target) or shutil.which(str(Path.home()/".local/bin"/target))
            if not binary:
                p.error(f"{target} CLI not found")
            executables[target] = binary
    for target in targets:
        bundle = generate(target, url, args.output.resolve())
        print(f"{target}: {bundle}", flush=True)
        if args.generate_only:
            continue
        if target == "codex":
            subprocess.run([executables["codex"],"plugin","marketplace","add",str(bundle)],check=True)
            subprocess.run([executables["codex"],"plugin","add","codex@basic-memory-remote"],check=True)
            print("Review and trust hooks in /hooks; run $bm-setup to select a project.")
        elif target == "agy":
            subprocess.run([executables["agy"],"plugin","validate","--strict",str(bundle)],check=True)
            subprocess.run([executables["agy"],"plugin","install",str(bundle)],check=True)
            print("Run /bm-setup to select a project; review /hooks.")
        else:
            subprocess.run([executables["pi"],"mcp","add","basic-memory","--url",url],check=True)
            subprocess.run([executables["pi"],"install",str(ROOT/"integrations/pi")],check=True)
            print('Add "mcpUrl" to .pi/basic-memory.json; run /skill:basic-memory-pi-setup to pick a project.')

if __name__ == "__main__":
    main()
