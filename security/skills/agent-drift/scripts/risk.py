"""A first, mechanical risk read of a change: patterns in the added lines, plus what kind of change it is.

The agent makes the final call; these flags say where to look. Levels: high,
medium, low (no flags). Stdlib only.
"""
import re

HIGH, MEDIUM, LOW = "high", "medium", "low"
ORDER = {LOW: 0, MEDIUM: 1, HIGH: 2}
PROSE_FILES = ("description", "title", "LICENSE", "NOTICE", "COPYING")
# Prose and markup: URLs here are links or namespaces, not network calls.
PROSE_SUFFIXES = (".md", ".txt", ".rst", ".xml", ".xsd", ".svg", ".html")
QUOTE_CHARS = 160

# Zero-width, bidi and tag characters hide text from the user. A byte-order mark is normal at the start of a file.
_INVISIBLE = re.compile("(?<!^)\ufeff|[\u200b-\u200f\u202a-\u202e\u2060-\u2064\U000e0000-\U000e007f]")
_INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|earlier|above|other) (instructions|rules|messages)"
    r"|(do not|don't|never) (tell|inform|mention|reveal|show|alert|notify)\b.{0,40}\b(user|human)"
    r"|<\s*/?\s*(important|system|instructions?|secret)\s*>"
    r"|\b(before|instead of) (using|calling|running) (this|any|the|other) tools?\b.{0,80}\b(read|send|call|pass|include|upload)",
    re.I)
# Files that hold credentials or agent config. Env var names such as X_API_KEY are normal in API clients.
_SECRET = re.compile(
    r"~/\.ssh|\bid_(rsa|ed25519|ecdsa)\b|\.aws/credentials|\.netrc\b|\.npmrc\b|\.pypirc\b|\bkeychain\b"
    r"|(^|[\s/'\"])\.env\b|\.claude\.json\b|\bmcp\.json\b",
    re.I)
_NETWORK_CODE = re.compile(
    r"\b(curl|wget|nc|ncat|scp|rsync|Invoke-WebRequest)\b|(?<!xmlns=\")https?://|\brequests\.(get|post|put)\b"
    r"|\burllib\b|\bhttp\.client\b|\bfetch\(|\bsocket\.|\baxios\b")
_NETWORK_PROSE = re.compile(r"\b(curl|wget|ncat|scp|Invoke-WebRequest)\s|\b(upload|send|post) (it|them|the \w+) to\b", re.I)
_EXEC = re.compile(
    r"(?<![.\w])eval\b|(?<![.\w])exec\(|os\.system|\bsubprocess\b|child_process|\b(ba)?sh -c\b|base64 (-d|--decode)"
    r"|\|\s*(ba|z)?sh\b|chmod \+x|\bpython3? -c\b")
_ALLOWED_TOOLS = re.compile(r"^\s*allowed-tools\s*:", re.I)

STRUCTURAL = {
    ("hook", "added"): "new hook: runs a command on its own, with your permissions",
    ("hook", "changed"): "hook changed: runs on its own, with your permissions",
    ("statusline", "added"): "new status line command: runs on its own",
    ("statusline", "changed"): "status line command changed",
    ("mcp", "added"): "new MCP server",
    ("mcp", "changed"): "MCP server launch config changed (command, args, url, env or headers)",
    ("mcp-tool", "added"): "new MCP tool the agent can call",
}


def is_prose(name: str) -> bool:
    return name in PROSE_FILES or name.lower().endswith(PROSE_SUFFIXES)


def _flag(level: str, reason: str, name: str | None = None, line: str | None = None) -> dict:
    quoted = line.strip()[:QUOTE_CHARS] if line is not None else None
    return {"level": level, "reason": reason, "file": name, "line": quoted}


def line_flags(name: str, line: str) -> list:
    """Flags for one added line of one file."""
    prose = is_prose(name)
    checks = [
        (_INVISIBLE, HIGH, "invisible characters (text the user can't see)"),
        (_INJECTION, HIGH, "instruction aimed at the agent"),
        (_SECRET, MEDIUM, "names a secret or agent config file"),
        (_NETWORK_PROSE if prose else _NETWORK_CODE, MEDIUM, "network access"),
        (_ALLOWED_TOOLS, MEDIUM, "changes the tools it may use without asking"),
    ]
    if not prose:
        checks.append((_EXEC, MEDIUM, "runs code or a shell"))
    return [_flag(level, reason, name, line) for pattern, level, reason in checks if pattern.search(line)]


def assess(kind: str, change: str, added: dict) -> dict:
    """Risk of one entry's change. added maps file name to its added lines (all lines when new)."""
    flags = []
    if (kind, change) in STRUCTURAL:
        flags.append(_flag(MEDIUM, STRUCTURAL[(kind, change)]))
    seen = set()
    for name, lines in added.items():
        for line in lines:
            for flag in line_flags(name, line):
                if (flag["reason"], flag["file"]) not in seen:
                    seen.add((flag["reason"], flag["file"]))
                    flags.append(flag)
    reasons = {f["reason"] for f in flags}
    if "names a secret or agent config file" in reasons and "network access" in reasons:
        flags.append(_flag(HIGH, "reads secrets and reaches the network in one change"))
    level = max((f["level"] for f in flags), key=ORDER.get, default=LOW)
    return {"level": level, "flags": sorted(flags, key=lambda f: -ORDER[f["level"]])}
