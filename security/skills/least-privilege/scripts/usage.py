#!/usr/bin/env python3
"""Compare Claude Code permission rules with the tool calls session transcripts show were made.

Prints, per rule: how often it was used, whether it is broad, and narrower rules
that would still cover every call it allowed. Then the calls no rule covered, and
secrets reads that aren't denied. Read-only: it never writes a settings file.

Usage:
  usage.py [--project PATH] [--dir DIR ...] [--settings FILE ...] [--user] [--since YYYY-MM-DD] [--proposed FILE] [--top N] [--json]
--project defaults to the current directory; its .claude/settings.json and
settings.local.json are read unless --settings is given. --user adds
~/.claude/settings.json and every project's transcripts. Stdlib only.
"""
import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
from rules import (  # noqa: E402
    PATH_TOOLS, Call, Rule, broad_reason, is_read_only, matches, parse_rule, redact, resolve_pattern, split_command, suggest,
)
from transcripts import parse_ts, read_records, transcript_dir  # noqa: E402

KINDS = ("allow", "ask", "deny")
EXAMPLE_CHARS = 120
DEFAULT_TOP = 25
# Reads of these should be denied so no allow rule or mode can expose them.
SECRET_DENIES = (("Read(./.env)", ".env"), ("Read(./.env.*)", ".env.local"))
# Tools that need no permission rule, or whose prompts the permission mode governs.
NO_RULE_TOOLS = frozenset({
    "Grep", "Glob", "LS", "TodoWrite", "TodoRead", "Task", "Agent", "Skill", "AskUserQuestion",
    "ToolSearch", "ExitPlanMode", "EnterPlanMode", "NotebookRead", "BashOutput", "KillShell", "TaskStop",
})


@dataclass(frozen=True)
class Entry:
    kind: str
    rule: Rule
    source: Path


@dataclass
class Settings:
    rules: list = field(default_factory=list)
    modes: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    files: list = field(default_factory=list)


def load_settings(paths) -> Settings:
    """Rules from each settings file that exists; a broken file is reported, not fatal."""
    out = Settings()
    for path in paths:
        if not path.is_file():
            continue
        try:
            perms = json.loads(path.read_text()).get("permissions") or {}
        except (OSError, json.JSONDecodeError, AttributeError) as exc:
            out.errors.append(f"{path}: {exc}")
            continue
        out.files.append(path)
        for kind in KINDS:
            out.rules += [Entry(kind, parse_rule(text), path) for text in perms.get(kind) or [] if isinstance(text, str)]
        if perms.get("defaultMode"):
            out.modes.append((path, perms["defaultMode"]))
    return out


def _arg(name: str, inp: dict):
    if name in PATH_TOOLS:
        return inp.get("file_path") or inp.get("notebook_path")
    if name == "WebFetch":
        return inp.get("url")
    if name == "Agent" or name == "Task":
        return inp.get("subagent_type")
    if name == "Skill":
        return inp.get("skill")
    return None


def located_calls(recs):
    """Yield (cwd or None, timestamp or None, Call) per tool call; one Call per Bash subcommand."""
    for rec in recs:
        if rec.get("type") != "assistant":
            continue
        content = (rec.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name, inp = block.get("name", ""), block.get("input") or {}
            if name == "Bash":
                for part in split_command(inp.get("command", "")):
                    yield rec.get("cwd"), rec.get("timestamp"), Call("Bash", part)
            else:
                yield rec.get("cwd"), rec.get("timestamp"), Call(name, _arg(name, inp))


def tool_calls(recs):
    return (call for _, _, call in located_calls(recs))


def example(command: str) -> str:
    """One short, redacted line of a command, for the report."""
    lines = command.splitlines() or [""]
    text = redact(lines[0])
    if len(lines) > 1:
        text += " …"
    return text if len(text) <= EXAMPLE_CHARS else text[:EXAMPLE_CHARS] + "…"


def _inside(call: Call, project: Path) -> bool:
    path = call.arg or ""
    return not path.startswith("/") or path.startswith(str(project) + "/")


def _needs_rule(call: Call, project: Path) -> bool:
    """False for calls that run without a rule (reads inside the project) or that the mode governs (edits)."""
    if call.tool in NO_RULE_TOOLS:
        return False
    if call.tool in PATH_TOOLS:
        return not _inside(call, project)
    return True


def _source_dir(entry: Entry, project: Path, home: Path) -> Path:
    return home / ".claude" if entry.source.parent == home / ".claude" else project


def _rule_row(entry: Entry, hits: list, project: Path, home: Path) -> dict:
    src = _source_dir(entry, project, home)
    broad = broad_reason(entry.rule, project, home, src) if entry.kind == "allow" else None
    note = None
    if entry.kind == "allow" and entry.rule.tool == "Read" and entry.rule.spec:
        if resolve_pattern(entry.rule.spec, project, home, src).startswith(str(project) + "/"):
            note = "reads inside the project need no rule"
    return {
        "kind": entry.kind, "rule": entry.rule.text, "source": str(entry.source), "used": len(hits),
        "broad": broad, "narrow_to": sorted({redact(suggest(c)) for c in hits}) if broad else [], "note": note,
    }


def _allowed(settings: Settings, call: Call, where: Path, home: Path) -> bool:
    return any(e.kind == "allow" and matches(e.rule, call, where, home, _source_dir(e, where, home))
               for e in settings.rules)


def build_report(settings: Settings, dirs, project: Path, home: Path, since: datetime | None = None,
                 proposed: Settings | None = None) -> dict:
    calls, files, stamps = [], set(), []
    for path, rec in read_records(dirs, since):
        for cwd, ts, call in located_calls([rec]):
            when = parse_ts(ts) if ts else None
            if since and when and when < since:
                continue
            calls.append((Path(cwd) if cwd else project, call))
            files.add(path)
            if when:
                stamps.append(when)
    hits = {entry: [] for entry in settings.rules}
    uncovered = Counter()
    examples = {}
    read_only = 0
    lost = Counter()
    for where, call in calls:
        allowed = False
        for entry in settings.rules:
            if matches(entry.rule, call, where, home, _source_dir(entry, where, home)):
                hits[entry].append(call)
                allowed = allowed or entry.kind == "allow"
        if allowed and proposed is not None and _needs_rule(call, where) and not _allowed(proposed, call, where, home):
            key = redact(suggest(call))
            lost[key] += 1
            examples.setdefault(key, example(call.arg or call.tool))
        if allowed or not _needs_rule(call, where):
            continue
        if call.tool == "Bash" and is_read_only(call.arg or ""):
            read_only += 1
        else:
            key = redact(suggest(call))
            uncovered[key] += 1
            examples.setdefault(key, example(call.arg or call.tool))
    denies = [e for e in (proposed or settings).rules if e.kind == "deny"]
    missing = [
        text for text, name in SECRET_DENIES
        if not any(matches(e.rule, Call("Read", str(project / name)), project, home, _source_dir(e, project, home))
                   for e in denies)
    ]
    report = {
        "settings": [str(p) for p in settings.files], "errors": settings.errors,
        "modes": [[str(p), m] for p, m in settings.modes],
        "sessions": len(files), "calls": len(calls),
        "first": min(stamps).strftime("%Y-%m-%d") if stamps else None,
        "last": max(stamps).strftime("%Y-%m-%d") if stamps else None,
        "rules": [_rule_row(e, hits[e], project, home) for e in settings.rules],
        "uncovered": [{"rule": k, "count": n, "example": examples[k]} for k, n in uncovered.most_common()],
        "read_only": read_only,
        "missing_denies": missing,
    }
    if proposed is not None:
        report["lost"] = [{"rule": k, "count": n, "example": examples[k]} for k, n in lost.most_common()]
    return report


def format_report(report: dict, top: int = DEFAULT_TOP) -> str:
    lines = ["# least-privilege report", ""]
    lines += [f"settings: {p}" for p in report["settings"]] or ["settings: none found"]
    lines += [f"ERROR reading {e}" for e in report["errors"]]
    lines += [f"defaultMode: {m}  ({p})" for p, m in report["modes"]]
    lines.append(f"evidence: {report['sessions']} sessions, {report['calls']} tool calls, "
                 f"{report['first'] or '-'} to {report['last'] or '-'}")
    for kind in KINDS:
        rows = [r for r in report["rules"] if r["kind"] == kind]
        if not rows:
            continue
        lines += ["", f"## {kind}"]
        for r in rows:
            used = "UNUSED " if r["used"] == 0 else f"used {r['used']:<3}"
            lines.append(f"  {used} {r['rule']}   [{Path(r['source']).name}]")
            if r["broad"]:
                lines.append(f"           broad: {r['broad']}")
            if r["narrow_to"]:
                lines.append(f"           narrow to: {', '.join(r['narrow_to'])}")
            if r["note"]:
                lines.append(f"           note: {r['note']}")
    if report["uncovered"]:
        lines += ["", "## used but not allowed (prompted, or ran under the permission mode)"]
        lines += [f"  {u['count']}x  {u['rule']}   e.g. {u['example']}" for u in report["uncovered"][:top]]
        hidden = len(report["uncovered"]) - top
        if hidden > 0:
            lines.append(f"  … {hidden} more (--top N or --json for all)")
    if report["read_only"]:
        lines.append(f"  (and {report['read_only']} read-only commands such as ls, cat and grep, which need no rule)")
    if "lost" in report:
        lines += ["", "## the proposal would stop allowing (these would prompt)"]
        lines += [f"  {u['count']}x  {u['rule']}   e.g. {u['example']}" for u in report["lost"]] or ["  nothing"]
    if report["missing_denies"]:
        lines += ["", "## secrets not denied", *[f"  {d}" for d in report["missing_denies"]]]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", type=Path, default=Path.cwd(), help="project root (default: cwd)")
    ap.add_argument("--dir", type=Path, action="append", help="transcript folder (repeatable)")
    ap.add_argument("--settings", type=Path, action="append", help="settings file (repeatable)")
    ap.add_argument("--user", action="store_true", help="add user settings and every project's transcripts")
    ap.add_argument("--since", help="YYYY-MM-DD (UTC)")
    ap.add_argument("--proposed", type=Path, help="settings file to check: which used calls it would stop allowing")
    ap.add_argument("--top", type=int, default=DEFAULT_TOP, help="uncovered groups to show")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args(argv)

    home, project = Path.home(), args.project.resolve()
    settings_files = args.settings or [project / ".claude" / "settings.json", project / ".claude" / "settings.local.json"]
    dirs = args.dir or [transcript_dir(project, home)]
    if args.user:
        settings_files = [home / ".claude" / "settings.json", *settings_files]
        dirs = sorted(p for p in (home / ".claude" / "projects").glob("*") if p.is_dir())
    dirs = [d for d in dirs if d.is_dir()]
    if not dirs:
        print("error: no transcript folder found; pass --dir", file=sys.stderr)
        return 2
    try:
        since = datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc) if args.since else None
    except ValueError as exc:
        print(f"error: bad --since date: {exc}", file=sys.stderr)
        return 2
    proposed = load_settings([args.proposed]) if args.proposed else None
    if proposed is not None and (proposed.errors or not proposed.files):
        print(f"error: can't read --proposed: {'; '.join(proposed.errors) or args.proposed}", file=sys.stderr)
        return 2
    report = build_report(load_settings(settings_files), dirs, project, home, since, proposed)
    print(json.dumps(report, indent=1) if args.json else format_report(report, args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
