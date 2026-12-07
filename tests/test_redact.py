import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from redact import redact  # noqa: E402


class Redact(unittest.TestCase):
    def test_masks_secret_assignments_and_flags(self):
        self.assertEqual(redact("API_KEY=abc123 npm test"), "API_KEY=*** npm test")
        self.assertEqual(redact("export GITHUB_TOKEN='x y'"), "export GITHUB_TOKEN=***")
        self.assertEqual(redact("curl -H 'Authorization: Bearer abc.def' x"), "curl -H 'Authorization: Bearer *** x")
        self.assertEqual(redact("mysql --password=hunter2 db"), "mysql --password=*** db")

    def test_masks_long_tokens(self):
        self.assertEqual(redact("gh auth login --with-token ghp_" + "a1" * 18), "gh auth login --with-token ***")

    def test_long_tool_names_are_not_tokens(self):
        self.assertEqual(redact("mcp__claude_ai_Notion__notion-search"), "mcp__claude_ai_Notion__notion-search")

    def test_leaves_ordinary_commands(self):
        for command in ("git commit -m 'fix: parse empty lines'", "python3 -m pytest tests/test_app.py -q",
                        "WebFetch(domain:docs.python.org)"):
            self.assertEqual(redact(command), command)

    def test_masks_quoted_keys_in_prose(self):
        self.assertEqual(redact('PAYMENTS_KEY = "sk_live_51Habc"'), 'PAYMENTS_KEY = ***')


if __name__ == "__main__":
    unittest.main()
