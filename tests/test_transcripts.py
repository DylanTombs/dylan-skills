import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import transcripts as tr  # noqa: E402


class Slug(unittest.TestCase):
    def test_matches_claude_code(self):
        self.assertEqual(tr.project_slug(Path("/Users/me/my.repo_x")), "-Users-me-my-repo-x")

    def test_transcript_dir_under_claude_home(self):
        self.assertEqual(
            tr.transcript_dir(Path("/Users/me/repo"), Path("/h")),
            Path("/h/.claude/projects/-Users-me-repo"),
        )


class Records(unittest.TestCase):
    def test_skips_bad_lines_and_non_objects(self):
        lines = ['{"type": "user"}', "not json", "[1, 2]", "", '{"type": "assistant"}']
        self.assertEqual([r["type"] for r in tr.records(lines)], ["user", "assistant"])

    def test_parse_ts_handles_z(self):
        self.assertEqual(tr.parse_ts("2026-12-01T10:00:00Z"), datetime(2026, 12, 1, 10, tzinfo=timezone.utc))


class SessionFiles(unittest.TestCase):
    def test_sorted_oldest_first_and_filtered_by_mtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, mtime in (("new.jsonl", 2_000_000_000), ("old.jsonl", 1_000_000_000)):
                (base / name).write_text("{}\n")
                os.utime(base / name, (mtime, mtime))
            (base / "notes.txt").write_text("x")
            self.assertEqual([p.name for p in tr.session_files(base)], ["old.jsonl", "new.jsonl"])
            since = datetime(2030, 1, 1, tzinfo=timezone.utc)
            self.assertEqual([p.name for p in tr.session_files(base, since)], ["new.jsonl"])

    def test_read_records_streams_every_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a.jsonl").write_text(json.dumps({"type": "user"}) + "\n")
            (base / "b.jsonl").write_text(json.dumps({"type": "assistant"}) + "\nbroken\n")
            self.assertEqual(sorted(r["type"] for _, r in tr.read_records([base])), ["assistant", "user"])


class Copies(unittest.TestCase):
    """Skills are installed one folder at a time, so each ships its own copy of lib/transcripts.py."""

    def test_every_copy_matches_lib(self):
        source = (ROOT / "lib" / "transcripts.py").read_text()
        copies = [p for pattern in ("skills/*/scripts/transcripts.py", "*/skills/*/scripts/transcripts.py")
                  for p in ROOT.glob(pattern)]
        self.assertTrue(copies, "no skill uses lib/transcripts.py")
        for copy in copies:
            self.assertEqual(copy.read_text(), source, f"{copy} differs from lib/transcripts.py: cp it again")


if __name__ == "__main__":
    unittest.main()
