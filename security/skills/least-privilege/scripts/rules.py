"""Claude Code permission rules: parse them, match them against tool calls, judge their breadth.

Follows https://code.claude.com/docs/en/permissions. Approximations, all on the
side of reporting a call as not covered rather than wrongly covered:
- only the wrappers time, nohup, nice, command, builtin, noglob and timeout are stripped;
- leading VAR=value assignments are not stripped;
- path rules use gitignore-style * and ** without negation (!).
Stdlib only; every function is pure.
"""
import os
import re
import shlex
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from urllib.parse import urlparse

EDIT_TOOLS = frozenset({"Edit", "Write", "NotebookEdit", "MultiEdit"})
READ_TOOLS = frozenset({"Read"})
PATH_TOOLS = EDIT_TOOLS | READ_TOOLS
WRAPPERS = frozenset({"time", "nohup", "nice", "command", "builtin", "noglob"})
# A rule that lets these run with any arguments lets the agent run any code.
CODE_RUNNERS = frozenset({
    "python", "python3", "node", "deno", "bun", "ruby", "perl", "php", "bash", "sh", "zsh",
    "npx", "bunx", "uvx", "pnpx", "eval", "exec", "env", "xargs", "sudo", "find",
})
NETWORK = frozenset({"curl", "wget", "nc", "ssh", "scp", "rsync"})
# Tools with subcommands, some destructive: `git *` includes push and reset --hard.
SUBCOMMAND_TOOLS = frozenset({
    "git", "gh", "npm", "pnpm", "yarn", "cargo", "go", "docker", "kubectl", "uv", "pip", "pip3",
    "brew", "terraform", "aws", "gcloud", "az", "make",
})
_RULE = re.compile(r"^([^()]+?)(?:\((.*)\))?$", re.S)
_SUBCOMMAND = re.compile(r"^[a-z][a-z0-9-]*$")
_HEREDOC = re.compile(r"<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|([A-Za-z_][A-Za-z0-9_]*))")
_LEADING_KEYWORDS = frozenset({"then", "do", "else", "elif", "if", "while", "until", "{", "(", "!"})
_HEADER_KEYWORDS = frozenset({"for", "case", "select", "function"})
_CLOSING_KEYWORDS = frozenset({"done", "fi", "esac", "}", ")"})
# Commands that only read; Claude Code runs them without a rule (best effort, see the docs).
READ_ONLY = frozenset({
    "cd", "ls", "pwd", "cat", "head", "tail", "less", "grep", "rg", "wc", "echo", "printf", "find", "sort",
    "uniq", "diff", "file", "stat", "which", "type", "tree", "du", "df", "date", "true", "false", "sed",
    "basename", "dirname", "realpath", "readlink", "cut", "tr", "jq", "git", "test", "[", "read",
})
READ_ONLY_GIT = frozenset({"status", "diff", "log", "show", "branch", "rev-parse", "ls-files", "blame", "remote"})
_SAFE_REDIRECT = re.compile(r"\d?>&\d|&?\d?>>?\s*/dev/null")
_WRITE_REDIRECT = re.compile(r">")
_SECRET_ASSIGN = re.compile(
    r"([A-Za-z0-9_-]*(?:key|token|secret|passw(?:or)?d|credential|auth)[A-Za-z0-9_]*)=('[^']*'|\"[^\"]*\"|\S+)", re.I)
_BEARER = re.compile(r"(Bearer|Basic|token)\s+\S+", re.I)
_LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9_/.-])(?=[A-Za-z_-]*\d)[A-Za-z0-9_-]{32,}(?![A-Za-z0-9_/.-])")


@dataclass(frozen=True)
class Call:
    tool: str
    arg: str | None  # one Bash subcommand, a file path, a URL, an agent type or skill name


@dataclass(frozen=True)
class Rule:
    tool: str
    spec: str | None
    text: str


def redact(text: str) -> str:
    """Mask secret-looking values before anything is printed: NAME=..., Bearer ..., long tokens."""
    text = _SECRET_ASSIGN.sub(lambda m: f"{m.group(1)}=***", text)
    text = _BEARER.sub(lambda m: f"{m.group(1)} ***", text)
    return _LONG_TOKEN.sub("***", text)


def parse_rule(text: str) -> Rule:
    m = _RULE.match(text.strip())
    tool, spec = (m.group(1), m.group(2)) if m else (text, None)
    return Rule(tool.strip(), spec, text)


def _heredoc_delimiter(command: str, i: int):
    """At a `<<` operator, return (delimiter, strip_tabs); None for `<<<` or no delimiter."""
    if command.startswith("<<<", i):
        return None
    m = _HEREDOC.match(command, i)
    if not m:
        return None
    return m.group(2) or m.group(3) or m.group(4), bool(m.group(1))


def _skip_heredocs(command: str, i: int, pending: list) -> int:
    """From the start of a line, skip each pending heredoc body; return the index after the last one."""
    for delimiter, strip_tabs in pending:
        while i < len(command):
            end = command.find("\n", i)
            end = len(command) if end == -1 else end
            line = command[i:end]
            i = end + 1
            if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                break
    return i


def _without_keywords(part: str):
    """A subcommand with shell keywords removed: `then echo y` -> `echo y`; `done`, `for x in y` -> None."""
    words = part.split()
    while words and words[0] in _LEADING_KEYWORDS:
        words = words[1:]
    if not words or words[0] in _HEADER_KEYWORDS or all(w in _CLOSING_KEYWORDS for w in words):
        return None
    while words and words[-1] in ("}", ")"):
        words = words[:-1]
    return " ".join(words) if words != part.split() else part


def split_command(command: str) -> list:
    """Split on && || ; | |& & and newlines, outside quotes; skip heredoc bodies and shell keywords."""
    parts, buf, quote, pending, i = [], [], None, [], 0

    def cut():
        parts.append("".join(buf))
        buf.clear()

    while i < len(command):
        ch = command[i]
        nxt = command[i + 1] if i + 1 < len(command) else ""
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and nxt:
                buf.append(nxt)
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            buf.append(ch)
        elif ch == "\\" and nxt:
            buf += [ch, nxt]
            i += 1
        elif command.startswith("<<", i) and _heredoc_delimiter(command, i):
            pending.append(_heredoc_delimiter(command, i))
            m = _HEREDOC.match(command, i)
            buf.append(m.group(0))
            i = m.end()
            continue
        elif ch == "\n" and pending:
            cut()
            i = _skip_heredocs(command, i + 1, pending)
            pending = []
            continue
        elif command[i:i + 2] in ("&&", "||", "|&"):
            cut()
            i += 1
        elif ch in ";|\n" or (ch == "&" and nxt != ">" and (not buf or buf[-1] != ">")):
            cut()
        else:
            buf.append(ch)
        i += 1
    cut()
    stripped = (_without_keywords(p.strip()) for p in parts if p.strip())
    return [p for p in stripped if p]


def is_read_only(command: str) -> bool:
    """True for commands Claude Code runs without a rule: ls, cat, grep… with no writes."""
    command = strip_wrappers(command)
    words = _words(command)
    if not words or words[0] not in READ_ONLY:
        return False
    if _WRITE_REDIRECT.search(_SAFE_REDIRECT.sub("", command)):
        return False
    if words[0] == "git":
        return len(words) > 1 and words[1] in READ_ONLY_GIT
    if words[0] == "find":
        return not any(w in ("-delete", "-exec", "-execdir", "-ok", "-fprint") for w in words)
    if words[0] == "sed":
        return not any(w.startswith("-i") or w == "--in-place" for w in words)
    return True


def _words(command: str) -> list:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def strip_wrappers(command: str) -> str:
    """Drop leading wrappers Claude Code ignores when matching (timeout 30 npm test -> npm test)."""
    words = command.split()
    while words:
        if words[0] in WRAPPERS:
            words = words[1:]
        elif words[0] == "timeout" and len(words) > 1:
            rest = words[1:]
            while rest and rest[0].startswith("-"):
                rest = rest[1:]
            words = rest[1:]
        else:
            break
    return " ".join(words) if words != command.split() else command


def _bash_match(spec: str | None, command: str) -> bool:
    if spec is None or spec.strip() == "*":
        return True
    command = strip_wrappers(command)
    if spec.endswith(":*"):
        spec = spec[:-2] + " *"
    if spec.count("*") == 1 and spec.endswith(" *"):
        prefix = spec[:-2]
        return command == prefix or command.startswith(prefix + " ")
    pattern = ".*".join(re.escape(part) for part in spec.split("*"))
    return re.fullmatch(pattern, command, re.S) is not None


def _glob_regex(pattern: str) -> re.Pattern:
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out), re.S)


def resolve_pattern(spec: str, project: Path, home: Path, source_dir: Path) -> str:
    """A path rule as an absolute glob: //abs, ~/home, /settings-source, ./ or bare = project."""
    if spec.startswith("//"):
        return spec[1:]
    if spec.startswith("~/"):
        return f"{home}/{spec[2:]}"
    if spec.startswith("/"):
        return f"{source_dir}{spec}"
    rel = spec[2:] if spec.startswith("./") else spec
    if "/" not in rel.rstrip("/"):
        return f"{project}/**/{rel}"
    return f"{project}/{rel}"


def _path_match(spec, path, project, home, source_dir) -> bool:
    if spec is None:
        return True
    if not path:
        return False
    full = path if os.path.isabs(path) else os.path.join(project, path)
    full = os.path.normpath(full)
    return _glob_regex(resolve_pattern(spec, project, home, source_dir)).fullmatch(full) is not None


def _domain_match(spec: str | None, url: str | None) -> bool:
    if spec is None:
        return True
    if not spec.startswith("domain:") or not url:
        return False
    want = spec[len("domain:"):].lower().rstrip(".")
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if want == "*":
        return True
    if want.startswith("*."):
        return host.endswith(want[1:])
    labels, want_labels = host.split("."), want.split(".")
    return len(labels) == len(want_labels) and all(fnmatchcase(h, w) for h, w in zip(labels, want_labels))


def _mcp_match(rule: Rule, tool: str) -> bool:
    if rule.spec is not None:
        return False
    name = rule.tool
    if name == tool:
        return True
    if name.count("__") == 1:  # mcp__server
        return tool.startswith(name + "__")
    return "*" in name and fnmatchcase(tool, name)


def matches(rule: Rule, call: Call, project: Path, home: Path, source_dir: Path) -> bool:
    if rule.tool.startswith("mcp__"):
        return call.tool.startswith("mcp__") and _mcp_match(rule, call.tool)
    if rule.tool == "Edit":
        return call.tool in EDIT_TOOLS and _path_match(rule.spec, call.arg, project, home, source_dir)
    if rule.tool != call.tool:
        return False
    if rule.tool == "Bash":
        return _bash_match(rule.spec, call.arg or "")
    if rule.tool == "Read":
        return _path_match(rule.spec, call.arg, project, home, source_dir)
    if rule.tool == "WebFetch":
        return _domain_match(rule.spec, call.arg)
    if rule.spec is None:
        return True
    spec = rule.spec.split(":", 1)[1] if rule.spec.startswith("skill:") else rule.spec
    return call.arg is not None and fnmatchcase(call.arg, spec)


def _program(word: str) -> str:
    """The program a command word names: .venv/bin/python3.13 -> python3."""
    return re.sub(r"(\d)\.\d+$", r"\1", os.path.basename(word))


def _bash_broad(spec: str | None) -> str | None:
    if spec is None or spec.strip() in ("*", ""):
        return "any command"
    spec = spec[:-2] + " *" if spec.endswith(":*") else spec
    words = spec.split()
    if len(words) == 2 and words[1] == "*" or (len(words) == 1 and words[0].endswith("*")):
        head = _program(words[0].rstrip("*"))
        if head in CODE_RUNNERS:
            return f"`{head}` with any arguments runs any code"
        if head in NETWORK:
            return f"`{head}` with any arguments can send data anywhere"
        if head in SUBCOMMAND_TOOLS:
            return f"every `{head}` subcommand, including destructive ones"
    return None


def broad_reason(rule: Rule, project: Path, home: Path, source_dir: Path) -> str | None:
    """Why a rule grants much more than any one task needs, or None."""
    if rule.tool == "Bash":
        return _bash_broad(rule.spec)
    if rule.tool == "WebFetch" and (rule.spec is None or rule.spec.strip() == "domain:*"):
        return "fetches from any site"
    if rule.tool in PATH_TOOLS:
        if rule.spec is None:
            return f"`{rule.tool}` on any file, including outside the project"
        pattern = resolve_pattern(rule.spec, project, home, source_dir)
        if not pattern.startswith(str(project) + "/") and pattern.endswith("**") and pattern.count("/") <= 2:
            return "covers most of the file system"
    return None


def suggest(call: Call) -> str:
    """The narrowest sensible rule that would allow this call."""
    if call.tool == "Bash":
        command = strip_wrappers(call.arg or "")
        words = _words(command)
        if not words:
            return "Bash"
        head = words[0]
        rest = words[1:]
        if _program(head) in CODE_RUNNERS and rest:
            if rest[0] == "-m" and len(rest) > 1:
                return f"Bash({head} -m {rest[1]} *)"
            if rest[0].startswith("-"):
                return f"Bash({command})"
            return f"Bash({head} {rest[0]} *)"
        if rest and _SUBCOMMAND.match(rest[0]):
            return f"Bash({head} {rest[0]} *)"
        return f"Bash({head} *)"
    if call.tool == "WebFetch":
        host = (urlparse(call.arg or "").hostname or "").lower()
        return f"WebFetch(domain:{host})" if host else "WebFetch"
    if call.tool in PATH_TOOLS and call.arg:
        tool = "Edit" if call.tool in EDIT_TOOLS else "Read"
        folder = os.path.dirname(call.arg)
        if os.path.isabs(call.arg):
            return f"{tool}(//{folder.lstrip('/')}/**)"
        return f"{tool}(./{folder}/**)" if folder else f"{tool}(./{call.arg})"
    if call.tool in ("Agent", "Skill") and call.arg:
        return f"{call.tool}({call.arg})"
    return call.tool
