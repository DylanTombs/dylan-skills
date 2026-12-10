import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import make_home, write

import snapshot  # noqa: E402


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home, self.project = make_home(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self):
        entries, errors = snapshot.collect(self.home, self.project)
        self.assertEqual(errors, [])
        return entries

    def test_finds_every_kind(self):
        self.assertEqual(sorted(self.collect()), [
            "command:user/standup.md",
            "hook:user/settings.json:PostToolUse[Edit]#0.0",
            "mcp:project/notes",
            "mcp:user/docs",
            "plugin:theme@mkt",
            "skill:project/deploy",
            "skill:user/notes",
        ])

    def test_folder_entries_hash_each_file_and_keep_text(self):
        files = self.collect()["plugin:theme@mkt"]["files"]
        self.assertEqual(sorted(files), ["(version)", "README.md", "skills/theme/SKILL.md"])
        self.assertEqual(files["README.md"]["text"], "# theme 1.0.0\n")
        self.assertEqual(len(files["README.md"]["sha"]), 64)
        self.assertIn('"version": "1.0.0"', files["(version)"]["text"])

    def test_hook_text_is_the_whole_hook(self):
        text = self.collect()["hook:user/settings.json:PostToolUse[Edit]#0.0"]["files"]["hook"]["text"]
        self.assertIn('"command": "ruff format ."', text)

    def test_mcp_env_values_are_hashed_never_stored(self):
        entries = self.collect()
        text = entries["mcp:user/docs"]["files"]["config"]["text"]
        self.assertIn("DOCS_TOKEN", text)
        self.assertNotIn("tok-1", text)
        before = entries["mcp:user/docs"]["files"]["config"]["sha"]
        data = json.loads((self.home / ".claude.json").read_text())
        data["mcpServers"]["docs"]["env"]["DOCS_TOKEN"] = "tok-2"
        write(self.home / ".claude.json", json.dumps(data))
        self.assertNotEqual(self.collect()["mcp:user/docs"]["files"]["config"]["sha"], before)

    def test_stored_text_is_redacted(self):
        write(self.home / ".claude" / "skills" / "notes" / "run.sh", "API_KEY=sk-live-123 ./run\n")
        text = self.collect()["skill:user/notes"]["files"]["run.sh"]["text"]
        self.assertNotIn("sk-live-123", text)

    def test_binary_and_large_files_keep_only_a_hash(self):
        write(self.home / ".claude" / "skills" / "notes" / "big.txt", "x" * (snapshot.MAX_TEXT_BYTES + 1))
        (self.home / ".claude" / "skills" / "notes" / "logo.png").write_bytes(b"\x89PNG\xff\xfe")
        files = self.collect()["skill:user/notes"]["files"]
        self.assertIsNone(files["big.txt"]["text"])
        self.assertIsNone(files["logo.png"]["text"])
        self.assertTrue(files["logo.png"]["sha"])

    def test_skips_caches(self):
        write(self.home / ".claude" / "skills" / "notes" / "__pycache__" / "x.pyc", "junk")
        self.assertNotIn("__pycache__/x.pyc", self.collect()["skill:user/notes"]["files"])

    def test_linked_skill_records_its_target(self):
        target = Path(self.tmp.name) / "elsewhere" / "linked"
        write(target / "SKILL.md", "---\nname: linked\ndescription: x\n---\n")
        os.symlink(target, self.home / ".claude" / "skills" / "linked")
        files = self.collect()["skill:user/linked"]["files"]
        self.assertEqual(files["(link)"]["text"], str(target))
        self.assertIn("SKILL.md", files)

    def test_broken_json_is_reported_not_fatal(self):
        write(self.home / ".claude" / "settings.json", "{not json")
        entries, errors = snapshot.collect(self.home, self.project)
        self.assertIn("skill:user/notes", entries)
        self.assertEqual(len(errors), 1)
        self.assertIn("settings.json", errors[0])

    def test_status_line_is_tracked(self):
        write(self.project / ".claude" / "settings.local.json", json.dumps({"statusLine": {"type": "command", "command": "./sl.sh"}}))
        self.assertIn("statusline:project/settings.local.json", self.collect())

    def test_project_none_reads_user_scope_only(self):
        entries, _ = snapshot.collect(self.home, None)
        self.assertFalse([e for e in entries if ":project/" in e])

    def test_mcp_servers_lists_configs_for_connecting(self):
        servers = snapshot.mcp_servers(self.home, self.project)
        self.assertEqual([(s.scope, s.name) for s in servers], [("user", "docs"), ("project", "notes")])
        self.assertEqual(servers[0].config["env"], {"DOCS_TOKEN": "tok-1"})


if __name__ == "__main__":
    unittest.main()
