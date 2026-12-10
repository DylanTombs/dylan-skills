"""Collect the agent's toolchain as lock entries: skills, commands, agents, plugins, hooks and MCP servers.

An entry is {"kind", "source", "files": {name: {"sha", "text"}}}. Every file is
hashed; text is kept (redacted) only for small UTF-8 files, so a later diff can
show what changed. MCP env and header values are hashed, never stored. Stdlib only.
"""
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
from redact import redact  # noqa: E402

MAX_TEXT_BYTES = 64 * 1024
SKIP_NAMES = frozenset({".git", "__pycache__", ".DS_Store", "node_modules"})
SETTINGS_FILES = ("settings.json", "settings.local.json")
MCP_CONFIG_KEYS = ("type", "command", "args", "url")
MCP_SECRET_KEYS = ("env", "headers")


@dataclass(frozen=True)
class Server:
    scope: str
    name: str
    config: dict
    source: Path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_record(data: bytes) -> dict:
    """Hash always; text only when small and UTF-8."""
    text = None
    if len(data) <= MAX_TEXT_BYTES:
        try:
            text = redact(data.decode("utf-8"))
        except UnicodeDecodeError:
            text = None
    return {"sha": sha(data), "text": text}


def text_record(text: str) -> dict:
    return file_record(text.encode("utf-8"))


def entry(kind: str, source: Path, files: dict) -> dict:
    return {"kind": kind, "source": str(source), "files": files}


def read_file(path: Path) -> dict:
    try:
        return file_record(path.read_bytes())
    except OSError as exc:
        return {"sha": f"unreadable: {exc.strerror}", "text": None}


def folder_files(root: Path) -> dict:
    """Every file under root (symlinks to folders not followed), by POSIX relative path."""
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES)
        for name in sorted(n for n in names if n not in SKIP_NAMES):
            path = Path(folder) / name
            files[path.relative_to(root).as_posix()] = read_file(path)
    return dict(sorted(files.items()))


def folder_entry(kind: str, path: Path) -> dict:
    link = {"(link)": text_record(os.readlink(path))} if path.is_symlink() else {}
    return entry(kind, path, {**link, **folder_files(path.resolve())})


def load_json(path: Path, errors: list) -> dict:
    """The file's JSON object, {} if absent; a broken file is noted in errors, not fatal."""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        errors.append(f"{path}: can't read: {exc}")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{path}: expected a JSON object")
        return {}
    return data


def instruction_entries(claude_dir: Path, scope: str) -> dict:
    """Skills (one entry per folder), and commands and agents (one per .md file)."""
    out = {}
    skills = claude_dir / "skills"
    if skills.is_dir():
        for path in sorted(skills.iterdir()):
            if path.is_dir() and not path.name.startswith("."):
                out[f"skill:{scope}/{path.name}"] = folder_entry("skill", path)
    for kind, sub in (("command", "commands"), ("agent", "agents")):
        base = claude_dir / sub
        for path in sorted(base.rglob("*.md")) if base.is_dir() else []:
            rel = path.relative_to(base).as_posix()
            out[f"{kind}:{scope}/{rel}"] = entry(kind, path, {path.name: read_file(path)})
    return out


def plugin_entries(claude_dir: Path, errors: list) -> dict:
    """Installed plugins: version metadata plus every file in the install folder."""
    path = claude_dir / "plugins" / "installed_plugins.json"
    installed = load_json(path, errors).get("plugins", {})
    out = {}
    for key, installs in sorted(installed.items()):
        installs = installs if isinstance(installs, list) else [installs]
        for i, install in enumerate(i for i in installs if isinstance(i, dict)):
            ident = f"plugin:{key}" + (f"#{i}" if i else "")
            meta = {k: install.get(k) for k in ("version", "gitCommitSha", "scope", "projectPath") if install.get(k)}
            folder = Path(install.get("installPath", ""))
            files = folder_files(folder) if folder.is_dir() else {"(missing)": text_record(str(folder))}
            out[ident] = entry("plugin", folder, {"(version)": text_record(json.dumps(meta, indent=1, sort_keys=True)), **files})
    return out


def settings_entries(path: Path, scope: str, errors: list) -> dict:
    """One entry per hook command, plus the status line, from one settings file."""
    data = load_json(path, errors)
    out = {}
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    for event, groups in sorted(hooks.items()):
        for gi, group in enumerate(groups if isinstance(groups, list) else []):
            matcher = group.get("matcher", "") if isinstance(group, dict) else ""
            for hi, hook in enumerate(group.get("hooks", []) if isinstance(group, dict) else []):
                ident = f"hook:{scope}/{path.name}:{event}[{matcher}]#{gi}.{hi}"
                out[ident] = entry("hook", path, {"hook": text_record(json.dumps(hook, indent=1, sort_keys=True))})
    if data.get("statusLine"):
        text = json.dumps(data["statusLine"], indent=1, sort_keys=True)
        out[f"statusline:{scope}/{path.name}"] = entry("statusline", path, {"hook": text_record(text)})
    return out


def mcp_servers(home: Path, project: Path | None, errors: list | None = None) -> list:
    """Configured MCP servers in Claude Code's precedence order: user, then local, then project."""
    errors = [] if errors is None else errors
    claude_json = load_json(home / ".claude.json", errors)
    found = [("user", claude_json.get("mcpServers"), home / ".claude.json")]
    if project is not None:
        local = claude_json.get("projects", {}).get(str(project), {})
        found += [("local", local.get("mcpServers") if isinstance(local, dict) else None, home / ".claude.json"),
                  ("project", load_json(project / ".mcp.json", errors).get("mcpServers"), project / ".mcp.json")]
    return [Server(scope, name, cfg, source)
            for scope, servers, source in found if isinstance(servers, dict)
            for name, cfg in sorted(servers.items()) if isinstance(cfg, dict)]


def mcp_entry(server: Server) -> dict:
    """The server's launch config; env and header values reduced to short hashes."""
    config = {k: server.config[k] for k in MCP_CONFIG_KEYS if k in server.config}
    for key in MCP_SECRET_KEYS:
        values = server.config.get(key)
        if isinstance(values, dict):
            config[key] = {k: "sha256:" + sha(str(v).encode())[:12] for k, v in sorted(values.items())}
    return entry("mcp", server.source, {"config": text_record(json.dumps(config, indent=1, sort_keys=True))})


def collect(home: Path, project: Path | None) -> tuple[dict, list]:
    """Every entry for the user scope, and for the project when given; plus read errors."""
    errors: list = []
    claude = home / ".claude"
    entries = {**instruction_entries(claude, "user"), **plugin_entries(claude, errors)}
    for name in SETTINGS_FILES:
        entries.update(settings_entries(claude / name, "user", errors))
    if project is not None:
        entries.update(instruction_entries(project / ".claude", "project"))
        for name in SETTINGS_FILES:
            entries.update(settings_entries(project / ".claude" / name, "project", errors))
    for server in mcp_servers(home, project, errors):
        entries[f"mcp:{server.scope}/{server.name}"] = mcp_entry(server)
    return dict(sorted(entries.items())), errors
