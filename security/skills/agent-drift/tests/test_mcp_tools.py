import json
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import FIXTURES

import mcp_tools  # noqa: E402

SERVER = {"command": sys.executable, "args": ["-I", str(FIXTURES / "fake_mcp_server.py")]}


class ListTools(unittest.TestCase):
    def test_reads_every_page(self):
        tools = mcp_tools.list_tools(SERVER, cwd=FIXTURES)
        self.assertEqual([t["name"] for t in tools], ["search", "add"])

    def test_passes_env(self):
        tools = mcp_tools.list_tools({**SERVER, "env": {"FAKE_DESCRIPTION": "Changed."}}, cwd=FIXTURES)
        self.assertEqual(tools[0]["description"], "Changed.")

    def test_times_out(self):
        with self.assertRaisesRegex(mcp_tools.McpError, "no answer"):
            mcp_tools.list_tools({**SERVER, "env": {"FAKE_MODE": "hang"}}, cwd=FIXTURES, timeout=1)

    def test_missing_command(self):
        with self.assertRaisesRegex(mcp_tools.McpError, "can't start"):
            mcp_tools.list_tools({"command": "no-such-command-xyz"}, cwd=FIXTURES)

    def test_remote_servers_are_not_connected(self):
        with self.assertRaisesRegex(mcp_tools.McpError, "remote"):
            mcp_tools.list_tools({"type": "http", "url": "https://x.example/mcp"}, cwd=FIXTURES)


class Entries(unittest.TestCase):
    def test_one_entry_per_tool(self):
        entries = mcp_tools.tool_entries("user", "notes", [{"name": "search", "description": "Search.", "inputSchema": {"type": "object"}}])
        self.assertEqual(list(entries), ["mcp-tool:user/notes/search"])
        files = entries["mcp-tool:user/notes/search"]["files"]
        self.assertEqual(files["description"]["text"], "Search.")
        self.assertIn('"type": "object"', files["inputSchema"]["text"])

    def test_tools_file_accepts_both_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tools.json"
            path.write_text(json.dumps({"a": [{"name": "x"}], "b": {"tools": [{"name": "y"}]}}))
            self.assertEqual(mcp_tools.load_tools_file(path), {"a": [{"name": "x"}], "b": [{"name": "y"}]})

    def test_tools_file_rejects_other_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tools.json"
            path.write_text(json.dumps(["x"]))
            with self.assertRaises(mcp_tools.McpError):
                mcp_tools.load_tools_file(path)


if __name__ == "__main__":
    unittest.main()
