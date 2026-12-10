#!/usr/bin/env python3
"""A lockfile for the agent's own toolchain: what changed in skills, plugins, hooks and MCP since you last trusted them.

Commands:
  diff    (default) compare what is installed now with the lock; show each change, its diff and a risk read
  accept  write what is installed now into the lock (all of it, or --only ID ...)
  check   one line if anything changed, else nothing; for a SessionStart hook. Always exits 0.

Usage: drift.py [diff|accept|check] [--home DIR] [--project DIR | --no-project] [--lock FILE]
                [--connect] [--tools FILE] [--only ID ...] [--json] [--full]
The lock (default ~/.claude/agent-lock.json, mode 600) keeps user entries and a
section per project. MCP tool descriptions are checked only with --connect
(starts each stdio server, as Claude Code does) or --tools (a saved tools/list).
Stdlib only.
"""
import argparse
import difflib
import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
import mcp_tools  # noqa: E402
import snapshot  # noqa: E402
from risk import assess  # noqa: E402

LOCK_VERSION = 1
DIFF_LINES = 30
FILES_SHOWN = 8
_PROJECT_ID = re.compile(r"^[^:]+:(project|local)/")
TOOLS_UNCHECKED = "MCP tools: not checked (run with --connect, or --tools FILE)"


class LockError(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_project_id(ident: str) -> bool:
    return bool(_PROJECT_ID.match(ident))


def skipped(ident: str, unchecked: dict) -> bool:
    return any(ident.startswith(prefix) for prefix in unchecked)


# ---- the live state -------------------------------------------------------

def live_state(home: Path, project: Path | None, connect: bool, tools_file: Path | None, timeout: float):
    """(entries, unchecked {id prefix: reason}, errors) for what is installed now."""
    entries, errors = snapshot.collect(home, project)
    servers = snapshot.mcp_servers(home, project, [])
    if not servers or not (connect or tools_file):
        return entries, ({"mcp-tool:": TOOLS_UNCHECKED} if servers else {}), errors
    saved = mcp_tools.load_tools_file(tools_file) if tools_file else {}
    tools, unchecked = {}, {}
    for server in servers:
        prefix = f"mcp-tool:{server.scope}/{server.name}/"
        try:
            if server.name in saved:
                listed = saved[server.name]
            elif connect:
                listed = mcp_tools.list_tools(server.config, cwd=project or home, timeout=timeout)
            else:
                unchecked[prefix] = f"MCP tools of {server.name}: not in --tools file"
                continue
        except mcp_tools.McpError as exc:
            unchecked[prefix] = f"MCP tools of {server.name}: {exc}"
            continue
        tools.update(mcp_tools.tool_entries(server.scope, server.name, listed))
    return dict(sorted({**entries, **tools}.items())), unchecked, errors


# ---- the lock --------------------------------------------------------------

def load_lock(path: Path) -> dict:
    if not path.exists():
        return {"version": LOCK_VERSION, "user": None, "projects": {}}
    try:
        lock = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise LockError(f"{path}: can't read the lock: {exc}. Fix or move it, then accept again.") from exc
    if not isinstance(lock, dict) or lock.get("version") != LOCK_VERSION:
        raise LockError(f"{path}: not a version {LOCK_VERSION} agent-drift lock")
    return {"user": None, "projects": {}, **lock}


def locked_entries(lock: dict, project: Path | None) -> dict:
    user = (lock.get("user") or {}).get("entries", {})
    proj = (lock["projects"].get(str(project)) or {}).get("entries", {}) if project else {}
    return {**user, **proj}


def write_lock(path: Path, lock: dict) -> None:
    """Atomic write, readable by the owner only: the lock holds the text of every instruction file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".agent-lock-")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(lock, fh, indent=1, sort_keys=True)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def accepted(old: dict, live: dict, unchecked: dict, only: list | None) -> dict:
    """The entries to lock: all of live (plus unchecked entries carried over), or old with only the named ids updated."""
    if only is None:
        carried = {i: e for i, e in old.items() if skipped(i, unchecked)}
        return dict(sorted({**live, **carried}.items()))
    unknown = [i for i in only if i not in old and i not in live]
    if unknown:
        raise LockError(f"not installed and not locked: {', '.join(unknown)}")
    updated = {i: e for i, e in old.items() if i not in only}
    updated.update({i: live[i] for i in only if i in live})
    return dict(sorted(updated.items()))


def with_entries(lock: dict, entries: dict, project: Path | None) -> dict:
    """A new lock with the user section and this project's section replaced."""
    stamp = now()
    user = {i: e for i, e in entries.items() if not is_project_id(i)}
    projects = dict(lock["projects"])
    if project is not None:
        projects[str(project)] = {"accepted": stamp, "entries": {i: e for i, e in entries.items() if is_project_id(i)}}
    return {"version": LOCK_VERSION, "user": {"accepted": stamp, "entries": user}, "projects": projects}


# ---- comparing -------------------------------------------------------------

def file_change(old: dict | None, new: dict | None) -> dict:
    status = "added" if old is None else "removed" if new is None else "changed"
    old_text, new_text = (old or {}).get("text"), (new or {}).get("text")
    if status == "added":
        return {"status": status, "diff": [f"+{l}" for l in (new_text or "").splitlines()],
                "added": (new_text or "").splitlines(), "hidden": new_text is None}
    if status == "removed":
        return {"status": status, "diff": [], "added": [], "hidden": False}
    if old_text is None or new_text is None or old_text == new_text:
        return {"status": status, "diff": [], "added": [], "hidden": True}
    diff = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(), lineterm="", n=1))[2:]
    return {"status": status, "diff": diff, "added": [l[1:] for l in diff if l.startswith("+")], "hidden": False}


def compare(old: dict, live: dict, unchecked: dict) -> list:
    changes = []
    for ident in sorted(set(old) | set(live)):
        before, after = old.get(ident), live.get(ident)
        if skipped(ident, unchecked) or (before and after and before["files"] == after["files"]):
            continue
        before_files, after_files = (before or {}).get("files", {}), (after or {}).get("files", {})
        files = {name: file_change(before_files.get(name), after_files.get(name))
                 for name in sorted(set(before_files) | set(after_files))
                 if (before_files.get(name) or {}).get("sha") != (after_files.get(name) or {}).get("sha")}
        change = "added" if before is None else "removed" if after is None else "changed"
        kind = (after or before)["kind"]
        risk = assess(kind, change, {name: f["added"] for name, f in files.items()})
        changes.append({"id": ident, "kind": kind, "change": change, "source": (after or before)["source"],
                        "risk": risk, "files": files})
    return changes


def build_report(lock: dict, lock_path: Path, live: dict, unchecked: dict, errors: list, project: Path | None) -> dict:
    old = locked_entries(lock, project)
    proj = lock["projects"].get(str(project)) if project else None
    return {
        "lock": str(lock_path),
        "first_run": lock.get("user") is None,
        "accepted": {"user": (lock.get("user") or {}).get("accepted"), "project": (proj or {}).get("accepted")},
        "counts": dict(sorted(Counter(e["kind"] for e in live.values()).items())),
        "unchecked": sorted(set(unchecked.values())),
        "errors": errors,
        "changes": compare(old, live, unchecked),
    }


# ---- output ----------------------------------------------------------------

def format_change(change: dict, full: bool) -> list:
    risk = change["risk"]
    lines = [f"  {risk['level'].upper() if risk['level'] == 'high' else risk['level']:<7} {change['id']}   [{change['source']}]"]
    for flag in risk["flags"]:
        where = f" ({flag['file']}): {flag['line']}" if flag["line"] else ""
        lines.append(f"          ! {flag['reason']}{where}")
    if change["change"] != "changed":
        names = list(change["files"])
        shown = names if full else names[:FILES_SHOWN]
        lines += [f"          {change['change']}: {name}" for name in shown]
        if len(names) > len(shown):
            lines.append(f"          … and {len(names) - len(shown)} more files (--full)")
        return lines
    for name, f in change["files"].items():
        if f["hidden"]:
            lines.append(f"          {f['status']}: {name} (binary, large, or only a secret changed)")
            continue
        lines.append(f"          {f['status']}: {name}")
        shown = f["diff"] if full else f["diff"][:DIFF_LINES]
        lines += [f"            {d}" for d in shown]
        if len(f["diff"]) > len(shown):
            lines.append(f"            … {len(f['diff']) - len(shown)} more lines (--full)")
    return lines


def format_report(report: dict, full: bool) -> str:
    counts = ", ".join(f"{n} {kind}" for kind, n in report["counts"].items()) or "nothing installed"
    lines = ["# agent-drift", "", f"lock: {report['lock']}", f"checked: {counts}"]
    lines += [f"not checked: {u}" for u in report["unchecked"]]
    lines += [f"error: {e}" for e in report["errors"]]
    if report["first_run"]:
        lines += ["", "no lock yet: everything below is new. Review it, then accept to start tracking."]
    changes = report["changes"]
    if not changes:
        when = report["accepted"]["user"]
        lines += ["", f"no changes since you last accepted ({when})."]
    for change_kind in ("changed", "added", "removed"):
        group = [c for c in changes if c["change"] == change_kind]
        if group:
            lines += ["", f"## {change_kind} ({len(group)})"]
            for change in group:
                lines += format_change(change, full)
    return "\n".join(lines)


def check_line(report: dict) -> str:
    changes = report["changes"]
    if report["first_run"] or not changes:
        return ""
    levels = Counter(c["risk"]["level"] for c in changes)
    risky = ", ".join(f"{levels[l]} {l} risk" for l in ("high", "medium") if levels[l]) or "all low risk"
    noun = "change" if len(changes) == 1 else "changes"
    return (f"agent-drift: {len(changes)} {noun} to skills, plugins, hooks or MCP since last accepted ({risky}). "
            "Review with the agent-drift skill before relying on them.")


# ---- main ------------------------------------------------------------------

def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", nargs="?", default="diff", choices=("diff", "accept", "check"))
    ap.add_argument("--home", type=Path, default=Path.home(), help="home folder holding .claude/ and .claude.json")
    ap.add_argument("--project", type=Path, default=Path.cwd(), help="project root (default: cwd)")
    ap.add_argument("--no-project", action="store_true", help="user scope only")
    ap.add_argument("--lock", type=Path, help="lock file (default: <home>/.claude/agent-lock.json)")
    ap.add_argument("--connect", action="store_true", help="start stdio MCP servers to read their tools")
    ap.add_argument("--tools", type=Path, help="saved tools/list per server: {server: [tools]}")
    ap.add_argument("--timeout", type=float, default=mcp_tools.DEFAULT_TIMEOUT, help="seconds per MCP server")
    ap.add_argument("--only", action="append", help="accept: only this entry id (repeatable)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--full", action="store_true", help="show whole diffs")
    return ap.parse_args(argv)


def run(args) -> int:
    home = args.home.expanduser().resolve()
    project = None if args.no_project else args.project.expanduser().resolve()
    if project == home:
        project = None
    lock_path = args.lock or home / ".claude" / "agent-lock.json"
    lock = load_lock(lock_path)
    live, unchecked, errors = live_state(home, project, args.connect, args.tools, args.timeout)
    if args.command == "accept":
        entries = accepted(locked_entries(lock, project), live, unchecked, args.only)
        write_lock(lock_path, with_entries(lock, entries, project))
        print(f"accepted {len(args.only) if args.only else len(entries)} entries into {lock_path}")
        return 0
    report = build_report(lock, lock_path, live, unchecked, errors, project)
    if args.command == "check":
        line = check_line(report)
        if line:
            print(line)
        return 0
    print(json.dumps(report, indent=1) if args.json else format_report(report, args.full))
    return 0


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run(args)
    except (LockError, mcp_tools.McpError) as exc:
        if args.command == "check":
            print(f"agent-drift: couldn't check: {exc}")
            return 0
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
