#!/usr/bin/env python3
"""Pull what the user actually said out of Claude Code session transcripts.

The transcripts are the ground truth /dream checks memories and rules against.
They are huge (tool output, API blobs), so this prints only the user's typed
messages, each with the tail of the assistant reply it answered.

Usage:
  dream_digest.py [--project PATH | --dir DIR] [--since YYYY-MM-DD | --since-last] [--context N]
  dream_digest.py --mark          # record now as the last dream
--project defaults to the current directory. Stdlib only; helpers are pure.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = "memory/.dream-state.json"
FIRST_RUN_DAYS = 30
DEFAULT_CONTEXT = 300
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
_WRAPPER = re.compile(r"^\s*<(command-|local-command|bash-|task-notification)")
_NON_ALNUM = re.compile(r"[^A-Za-z0-9]")


def project_slug(project: Path) -> str:
    """Claude Code's folder name for a project: every non-alphanumeric char becomes '-'."""
    return _NON_ALNUM.sub("-", str(project))


def transcript_dir(project: Path, home: Path) -> Path:
    return home / ".claude" / "projects" / project_slug(project)


def user_text(content) -> str:
    """Typed text of a user message; '' for tool results and harness wrappers."""
    if isinstance(content, str):
        parts = [content]
    else:
        parts = [c.get("text", "") for c in content if c.get("type") == "text"]
    text = _REMINDER.sub("", "\n".join(parts)).strip()
    return "" if not text or _WRAPPER.match(text) else text


def assistant_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    return "\n".join(c.get("text", "") for c in content if c.get("type") == "text").strip()


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def exchanges(lines, since: datetime | None, context: int):
    """Yield (timestamp, last assistant text, user message) per typed message."""
    last_reply = ""
    for raw in lines:
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            continue
        kind = rec.get("type")
        msg = rec.get("message") or {}
        if kind == "assistant":
            last_reply = assistant_text(msg.get("content", "")) or last_reply
        elif kind == "user" and not rec.get("isMeta"):
            text = user_text(msg.get("content", ""))
            ts = rec.get("timestamp")
            if not text or not ts:
                continue
            when = parse_ts(ts)
            if since and when < since:
                continue
            yield when, last_reply[-context:] if context else "", text


def read_state(base: Path) -> dict:
    try:
        return json.loads((base / STATE_FILE).read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def resolve_since(base: Path, since: str | None, since_last: bool, now: datetime | None = None):
    """Start of the window: the last mark, else FIRST_RUN_DAYS ago; or an explicit date."""
    if since_last:
        last = read_state(base).get("last_dream")
        if last:
            return parse_ts(last)
        return (now or datetime.now(timezone.utc)) - timedelta(days=FIRST_RUN_DAYS)
    if since:
        return datetime.fromisoformat(since).replace(tzinfo=timezone.utc)
    return None


def write_mark(base: Path, now: datetime) -> Path:
    path = base / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"last_dream": now.isoformat()}) + "\n")
    return path


def print_digest(base: Path, since: datetime | None, context: int) -> None:
    files = sorted(base.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if since:
        files = [p for p in files if datetime.fromtimestamp(p.stat().st_mtime, timezone.utc) >= since]
    for path in files:
        with path.open(errors="replace") as fh:
            rows = list(exchanges(fh, since, context))
        if not rows:
            continue
        print(f"\n## session {path.stem[:8]}  ({rows[0][0]:%Y-%m-%d})")
        for when, reply, text in rows:
            if reply:
                print(f"  [claude, before] …{' '.join(reply.split())}")
            print(f"  [{when:%m-%d %H:%M}] USER: {text}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", type=Path, default=Path.cwd(), help="project root (default: cwd)")
    ap.add_argument("--dir", type=Path, help="transcript folder (overrides --project)")
    ap.add_argument("--since", help="YYYY-MM-DD (UTC)")
    ap.add_argument("--since-last", action="store_true", help=f"since the last --mark, else {FIRST_RUN_DAYS} days")
    ap.add_argument("--context", type=int, default=DEFAULT_CONTEXT, help="chars of the prior reply to show")
    ap.add_argument("--mark", action="store_true", help="record now as the last dream and exit")
    args = ap.parse_args(argv)

    base = args.dir or transcript_dir(args.project.resolve(), Path.home())
    if not base.is_dir():
        print(f"error: transcript folder not found: {base}", file=sys.stderr)
        return 2
    if args.mark:
        print(f"marked {write_mark(base, datetime.now(timezone.utc))}")
        return 0
    try:
        since = resolve_since(base, args.since, args.since_last)
    except ValueError as exc:
        print(f"error: bad --since date: {exc}", file=sys.stderr)
        return 2
    print_digest(base, since, args.context)
    return 0


if __name__ == "__main__":
    sys.exit(main())
