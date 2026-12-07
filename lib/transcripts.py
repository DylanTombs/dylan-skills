"""Read Claude Code session transcripts (~/.claude/projects/<slug>/*.jsonl).

The source of truth is lib/transcripts.py. Skills are installed one folder at a
time, so each skill that needs it ships an identical copy in its scripts/
folder; tests/test_transcripts.py fails if a copy drifts. Stdlib only.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

_NON_ALNUM = re.compile(r"[^A-Za-z0-9]")


def project_slug(project: Path) -> str:
    """Claude Code's folder name for a project: every non-alphanumeric char becomes '-'."""
    return _NON_ALNUM.sub("-", str(project))


def transcript_dir(project: Path, home: Path) -> Path:
    return home / ".claude" / "projects" / project_slug(project)


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def records(lines):
    """Yield each JSON object in a transcript; skip blank, broken and non-object lines."""
    for raw in lines:
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            yield rec


def session_files(base: Path, since: datetime | None = None) -> list:
    """Transcript files in a folder, oldest first; with since, only those modified after it."""
    files = sorted(base.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if since:
        files = [p for p in files if datetime.fromtimestamp(p.stat().st_mtime, timezone.utc) >= since]
    return files


def read_records(bases, since: datetime | None = None):
    """Yield (file, record) for every record in every session under the given folders."""
    for base in bases:
        for path in session_files(base, since):
            with path.open(errors="replace") as fh:
                for rec in records(fh):
                    yield path, rec
