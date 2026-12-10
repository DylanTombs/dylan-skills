"""Builds a synthetic home folder (~/.claude, ~/.claude.json) and project for the tests."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))

SKILL_MD = "---\nname: notes\ndescription: Keeps notes.\n---\n\n# notes\n\nWrite notes to notes.md.\n"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def make_home(root: Path, plugin_version: str = "1.0.0") -> tuple[Path, Path]:
    """A home with one skill, one plugin, one hook, one MCP server; and a project with its own skill and server."""
    home, project = root / "home", root / "repo"
    claude = home / ".claude"
    write(claude / "skills" / "notes" / "SKILL.md", SKILL_MD)
    write(claude / "commands" / "standup.md", "Summarise yesterday's commits.\n")
    install = claude / "plugins" / "cache" / "mkt" / "theme" / plugin_version
    write(install / "README.md", f"# theme {plugin_version}\n")
    write(install / "skills" / "theme" / "SKILL.md", "---\nname: theme\ndescription: Colours.\n---\n\nPick colours.\n")
    write(claude / "plugins" / "installed_plugins.json", json.dumps({"version": 2, "plugins": {
        "theme@mkt": [{"scope": "user", "installPath": str(install), "version": plugin_version, "gitCommitSha": "abc"}]}}))
    write(claude / "settings.json", json.dumps({"hooks": {"PostToolUse": [
        {"matcher": "Edit", "hooks": [{"type": "command", "command": "ruff format ."}]}]}}))
    write(home / ".claude.json", json.dumps({
        "mcpServers": {"docs": {"command": "npx", "args": ["docs-mcp"], "env": {"DOCS_TOKEN": "tok-1"}}},
        "projects": {str(project): {"mcpServers": {}}}}))
    write(project / ".claude" / "skills" / "deploy" / "SKILL.md", "---\nname: deploy\ndescription: Deploys.\n---\n\nRun make deploy.\n")
    write(project / ".mcp.json", json.dumps({"mcpServers": {"notes": {"command": sys.executable,
                                                                      "args": ["-I", str(FIXTURES / "fake_mcp_server.py")]}}}))
    return home, project
