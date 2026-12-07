import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import findings as fd  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load(name):
    return fd.load(FIXTURES / name)


class Cloudflare(unittest.TestCase):
    def setUp(self):
        self.items = {f.id: f for f in load("cloudflare.json")}

    def test_confirmed_uses_sink_and_overall_severity(self):
        f = self.items["app/files.py:8:traversal"]
        self.assertEqual((f.verdict, f.severity, f.file, f.line), ("confirmed", "medium", "app/files.py", 8))
        self.assertEqual(f.fix_hint, "Resolve and check the path stays in BASE.")
        self.assertEqual(f.source, "cloudflare")

    def test_needs_validation_carries_the_validation_plan(self):
        f = self.items["app/db.py:6:sqli"]
        self.assertEqual((f.verdict, f.severity), ("needs_validation", "unknown"))
        self.assertIn("OR 1=1", f.fix_hint)

    def test_rejected_keeps_reason(self):
        f = self.items["app/x.py:1:xss"]
        self.assertEqual(f.verdict, "rejected")
        self.assertEqual(f.fix_hint, "Output is escaped.")

    def test_secrets_are_redacted(self):
        self.assertNotIn("sk_live_51Habc", self.items["app/config.py:3:secret"].description)


class Sarif(unittest.TestCase):
    def setUp(self):
        self.items = load("scan.sarif")

    def test_security_severity_and_location(self):
        f = self.items[0]
        self.assertEqual((f.verdict, f.severity, f.file, f.line), ("unverified", "high", "app/export.py", 7))
        self.assertEqual(f.title, "subprocess with shell=True")
        self.assertEqual(f.source, "sarif")

    def test_level_maps_when_no_security_severity(self):
        self.assertEqual(self.items[1].severity, "low")

    def test_suppressed_is_rejected(self):
        self.assertEqual(self.items[2].verdict, "rejected")

    def test_ids_are_unique(self):
        self.assertEqual(len({f.id for f in self.items}), 3)


class SecurityReview(unittest.TestCase):
    def test_parses_each_vuln(self):
        items = load("security-review.md")
        self.assertEqual([(f.title, f.severity, f.file, f.line, f.verdict) for f in items], [
            ("Command Injection", "high", "app/export.py", 7, "unverified"),
            ("Path Traversal", "medium", "app/files.py", 8, "unverified"),
        ])
        self.assertIn("argument list", items[0].fix_hint)
        self.assertEqual(items[0].source, "security-review")

    def test_text_without_findings_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "review.md")
            path.write_text("No vulnerabilities found.\n")
            self.assertEqual(fd.load(path), [])


class Queue(unittest.TestCase):
    def test_order_and_actions(self):
        queue = fd.queue(load("cloudflare.json") + load("scan.sarif"))
        self.assertEqual([(f.severity, a) for f, a in queue], [
            ("critical", "fix"), ("medium", "fix"),
            ("high", "reproduce first"), ("low", "reproduce first"), ("unknown", "reproduce first"),
            ("unknown", "skip"), ("high", "skip"),
        ])

    def test_min_severity_drops_lower_actionable_findings(self):
        queue = fd.queue(load("scan.sarif"), min_severity="medium")
        self.assertEqual([f.file for f, _ in queue], ["app/export.py", "scripts/dev.py"])


class Main(unittest.TestCase):
    def run_main(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = fd.main(list(args))
        return code, out.getvalue()

    def test_prints_queue(self):
        code, text = self.run_main(str(FIXTURES / "cloudflare.json"))
        self.assertEqual(code, 0)
        self.assertIn("1. [critical] fix  app/config.py:3  Hard-coded key", text)
        self.assertNotIn("sk_live_51Habc", text)

    def test_json(self):
        code, text = self.run_main(str(FIXTURES / "security-review.md"), "--json")
        self.assertEqual([row["action"] for row in json.loads(text)], ["reproduce first", "reproduce first"])

    def test_missing_or_broken_input(self):
        self.assertEqual(self.run_main("/nonexistent.json")[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "f.json")
            path.write_text("{broken")
            self.assertEqual(self.run_main(str(path))[0], 2)


if __name__ == "__main__":
    unittest.main()
