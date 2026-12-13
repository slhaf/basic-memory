import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("connect_remote", ROOT / "scripts/connect_remote.py")
connect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(connect)

class RemoteClientTests(unittest.TestCase):
    def test_both_packages(self):
        url = "http://memory.example.internal:8330/mcp"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for target in ("codex", "agy"):
                bundle = connect.generate(target, url, output)
                plugin = bundle / "plugins/codex" if target == "codex" else bundle
                config = json.loads((plugin / (".mcp.json" if target == "codex" else "mcp_config.json")).read_text())
                server = config["mcpServers"]["basic-memory" if target == "codex" else "bm"]
                self.assertEqual(server["url" if target == "codex" else "serverUrl"], url)
                self.assertNotIn("command", server)
                self.assertEqual(json.loads((plugin / "hooks/remote.json").read_text())["url"], url)
                self.assertTrue((plugin / "hooks/remote_search.py").is_file())
                self.assertEqual(len(list((plugin / "skills").glob("*/SKILL.md"))), 8)
                compile((plugin / "hooks/session_start.py").read_text(), "session_start.py", "exec")
            original = json.loads((ROOT / "plugins/codex/.mcp.json").read_text())
            self.assertEqual(original["mcpServers"]["basic-memory"]["command"], "uvx")

    def test_invalid_urls(self):
        for url in ("file:///tmp/a", "http://", "https://u:p@host/mcp", "https://host/mcp#fragment"):
            with self.assertRaises(ValueError):
                connect.validate_url(url)

if __name__ == "__main__":
    unittest.main()
