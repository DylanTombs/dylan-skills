import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dream_digest as dd  # noqa: E402


def rec(kind, content, ts="2026-11-24T10:00:00Z", **extra):
    return json.dumps({"type": kind, "timestamp": ts, "message": {"content": content}, **extra})


class UserText(unittest.TestCase):
    def test_plain_string(self):
        self.assertEqual(dd.user_text("make it shorter"), "make it shorter")

    def test_strips_system_reminders(self):
        text = "<system-reminder>noise</system-reminder>keep this"
        self.assertEqual(dd.user_text(text), "keep this")

    def test_tool_results_are_dropped(self):
        self.assertEqual(dd.user_text([{"type": "tool_result", "content": "x"}]), "")

    def test_command_wrappers_are_dropped(self):
        self.assertEqual(dd.user_text("<command-name>/dream</command-name>"), "")


class Exchanges(unittest.TestCase):
    def test_pairs_message_with_prior_reply_and_filters_by_date(self):
        lines = [
            rec("user", "old note", ts="2026-11-01T09:00:00Z"),
            rec("assistant", [{"type": "text", "text": "Here is the draft."}]),
            rec("user", [{"type": "tool_result", "content": "ignored"}]),
            rec("user", "too long, cut it", ts="2026-11-24T11:00:00Z"),
            rec("user", "meta", isMeta=True),
            "not json",
        ]
        since = datetime(2026, 11, 20, tzinfo=timezone.utc)
        rows = list(dd.exchanges(lines, since, context=100))
        self.assertEqual(len(rows), 1)
        _, reply, text = rows[0]
        self.assertEqual(reply, "Here is the draft.")
        self.assertEqual(text, "too long, cut it")

    def test_context_zero_hides_reply(self):
        lines = [rec("assistant", "reply"), rec("user", "ok")]
        self.assertEqual(list(dd.exchanges(lines, None, 0))[0][1], "")


class ProjectDir(unittest.TestCase):
    def test_slug_matches_claude_code(self):
        self.assertEqual(dd.project_slug(Path("/Users/me/my.repo_x")), "-Users-me-my-repo-x")

    def test_transcript_dir_under_claude_home(self):
        home = Path("/h")
        self.assertEqual(
            dd.transcript_dir(Path("/Users/me/repo"), home),
            Path("/h/.claude/projects/-Users-me-repo"),
        )


class Since(unittest.TestCase):
    def test_since_last_uses_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "memory").mkdir()
            (base / dd.STATE_FILE).write_text(json.dumps({"last_dream": "2026-12-01T00:00:00+00:00"}))
            self.assertEqual(dd.resolve_since(base, None, True), datetime(2026, 12, 1, tzinfo=timezone.utc))

    def test_since_last_without_mark_falls_back(self):
        now = datetime(2026, 12, 6, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            got = dd.resolve_since(Path(tmp), None, True, now=now)
        self.assertEqual(got, now - timedelta(days=dd.FIRST_RUN_DAYS))

    def test_explicit_date(self):
        self.assertEqual(
            dd.resolve_since(Path("/x"), "2026-11-01", False),
            datetime(2026, 11, 1, tzinfo=timezone.utc),
        )


class Mark(unittest.TestCase):
    def test_mark_creates_memory_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = dd.write_mark(Path(tmp), datetime(2026, 12, 6, tzinfo=timezone.utc))
            self.assertIn("2026-12-06", path.read_text())


if __name__ == "__main__":
    unittest.main()
