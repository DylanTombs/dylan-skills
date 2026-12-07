import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import usage  # noqa: E402
from rules import Call  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def tool_use(name, inp, ts="2026-11-20T09:00:00Z"):
    return {"type": "assistant", "timestamp": ts,
            "message": {"content": [{"type": "text", "text": "hi"}, {"type": "tool_use", "name": name, "input": inp}]}}


class ToolCalls(unittest.TestCase):
    def test_reads_tool_use_blocks_only(self):
        recs = [
            {"type": "user", "message": {"content": "run the tests"}},
            tool_use("Bash", {"command": "python3 -m pytest -q"}),
            tool_use("Read", {"file_path": "/p/src/app.py"}),
            {"type": "assistant", "message": {"content": "plain text"}},
        ]
        self.assertEqual(
            list(usage.tool_calls(recs)),
            [Call("Bash", "python3 -m pytest -q"), Call("Read", "/p/src/app.py")],
        )

    def test_splits_compound_bash(self):
        recs = [tool_use("Bash", {"command": "git add a.py && git commit -m 'x; y'"})]
        self.assertEqual(
            [c.arg for c in usage.tool_calls(recs)],
            ["git add a.py", "git commit -m 'x; y'"],
        )

    def test_args_for_other_tools(self):
        recs = [
            tool_use("WebFetch", {"url": "https://docs.python.org/3/", "prompt": "x"}),
            tool_use("Skill", {"skill": "dream"}),
            tool_use("Agent", {"subagent_type": "Explore", "prompt": "x"}),
            tool_use("mcp__github__create_issue", {"title": "x"}),
        ]
        self.assertEqual(
            list(usage.tool_calls(recs)),
            [Call("WebFetch", "https://docs.python.org/3/"), Call("Skill", "dream"),
             Call("Agent", "Explore"), Call("mcp__github__create_issue", None)],
        )


class Settings(unittest.TestCase):
    def test_loads_rules_by_list_and_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "settings.json")
            path.write_text(json.dumps({"permissions": {"allow": ["Bash(git *)"], "deny": ["Read(./.env)"],
                                                         "defaultMode": "acceptEdits"}}))
            got = usage.load_settings([path, Path(tmp, "missing.json")])
        self.assertEqual([(r.kind, r.rule.text, r.source) for r in got.rules],
                         [("allow", "Bash(git *)", path), ("deny", "Read(./.env)", path)])
        self.assertEqual(got.modes, [(path, "acceptEdits")])
        self.assertEqual(got.errors, [])

    def test_bad_json_is_reported_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "settings.json")
            path.write_text("{oops")
            got = usage.load_settings([path])
        self.assertEqual(got.rules, [])
        self.assertEqual(len(got.errors), 1)


class Report(unittest.TestCase):
    """The broad fixture: what was used, what is unused, what is too wide."""

    @classmethod
    def setUpClass(cls):
        project = FIXTURES / "broad" / "repo"
        settings = usage.load_settings([project / ".claude" / "settings.json"])
        cls.report = usage.build_report(settings, [FIXTURES / "broad" / "transcripts"], project, Path("/home/me"))

    def rule(self, text):
        return next(r for r in self.report["rules"] if r["rule"] == text)

    def test_unused_allows(self):
        unused = [r["rule"] for r in self.report["rules"] if r["kind"] == "allow" and r["used"] == 0]
        self.assertEqual(sorted(unused), ["Bash(curl *)", "mcp__github"])

    def test_counts_and_narrower_rules(self):
        python = self.rule("Bash(python3 *)")
        self.assertEqual(python["used"], 3)
        self.assertEqual(python["narrow_to"], ["Bash(python3 -m pytest *)", "Bash(python3 scripts/seed.py *)"])
        self.assertIn("any code", python["broad"])

    def test_bare_webfetch_narrows_to_domains(self):
        self.assertEqual(self.rule("WebFetch")["narrow_to"], ["WebFetch(domain:docs.python.org)"])

    def test_uncovered_calls_are_grouped(self):
        self.assertEqual(self.report["uncovered"], [{"rule": "Bash(ruff check *)", "count": 1, "example": "ruff check src"}])

    def test_read_only_commands_are_counted_not_listed(self):
        self.assertEqual(self.report["read_only"], 2)

    def test_env_not_denied(self):
        self.assertEqual(self.report["missing_denies"], ["Read(./.env)", "Read(./.env.*)"])

    def test_window(self):
        self.assertEqual(self.report["sessions"], 2)
        self.assertEqual((self.report["first"], self.report["last"]), ("2026-11-20", "2026-11-27"))


class Proposed(unittest.TestCase):
    def test_lists_calls_the_proposal_would_stop_allowing(self):
        project = FIXTURES / "broad" / "repo"
        current = usage.load_settings([project / ".claude" / "settings.json"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "proposed.json")
            path.write_text(json.dumps({"permissions": {"allow": [
                "Bash(git status)", "Bash(python3 -m pytest *)", "WebFetch(domain:docs.python.org)"],
                "deny": ["Read(./.env)", "Read(./.env.*)"]}}))
            proposed = usage.load_settings([path])
        report = usage.build_report(current, [FIXTURES / "broad" / "transcripts"], project, Path("/home/me"),
                                    proposed=proposed)
        self.assertEqual(report["lost"], [{"rule": "Bash(python3 scripts/seed.py *)", "count": 1,
                                           "example": "python3 scripts/seed.py --rows 5"}])
        self.assertEqual(report["missing_denies"], [], "denies are checked against the proposal")

    def test_no_proposal_no_lost_key(self):
        project = FIXTURES / "clean" / "repo"
        settings = usage.load_settings([project / ".claude" / "settings.json"])
        report = usage.build_report(settings, [FIXTURES / "clean" / "transcripts"], project, Path("/home/me"))
        self.assertNotIn("lost", report)


class Clean(unittest.TestCase):
    def test_tight_settings_flag_nothing(self):
        project = FIXTURES / "clean" / "repo"
        settings = usage.load_settings([project / ".claude" / "settings.json"])
        report = usage.build_report(settings, [FIXTURES / "clean" / "transcripts"], project, Path("/home/me"))
        self.assertTrue(all(r["used"] for r in report["rules"] if r["kind"] == "allow"))
        self.assertFalse(any(r["broad"] or r["narrow_to"] for r in report["rules"]))
        self.assertEqual(report["missing_denies"], [])


class Main(unittest.TestCase):
    def test_prints_report(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = usage.main(["--project", str(FIXTURES / "broad" / "repo"),
                               "--dir", str(FIXTURES / "broad" / "transcripts")])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("UNUSED  Bash(curl *)", text)
        self.assertIn("narrow to: Bash(python3 -m pytest *), Bash(python3 scripts/seed.py *)", text)
        self.assertIn("Bash(ruff check *)", text)

    def test_examples_are_one_short_line(self):
        self.assertEqual(usage.example("python3 -c '\nimport x\n'"), "python3 -c ' …")
        self.assertEqual(len(usage.example("x" * 500)), usage.EXAMPLE_CHARS + 1)

    def test_long_lists_are_capped(self):
        report = {"settings": [], "errors": [], "modes": [], "sessions": 1, "calls": 3, "first": None, "last": None,
                  "rules": [], "read_only": 0, "missing_denies": [],
                  "uncovered": [{"rule": f"Bash(t{i} *)", "count": 1, "example": f"t{i}"} for i in range(3)]}
        text = usage.format_report(report, top=2)
        self.assertIn("Bash(t1 *)", text)
        self.assertNotIn("Bash(t2 *)", text)
        self.assertIn("1 more", text)

    def test_never_prints_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "s.jsonl").write_text(json.dumps(tool_use("Bash", {"command": "STRIPE_SECRET_KEY=sk_live_abc deploy"})))
            out = io.StringIO()
            with redirect_stdout(out):
                usage.main(["--project", tmp, "--dir", tmp, "--settings", str(Path(tmp, "none.json"))])
        self.assertNotIn("sk_live_abc", out.getvalue())

    def test_missing_transcripts(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(usage.main(["--project", "/nonexistent", "--dir", "/nonexistent/t"]), 2)


if __name__ == "__main__":
    unittest.main()
