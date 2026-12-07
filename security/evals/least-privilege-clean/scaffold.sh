#!/usr/bin/env bash
# Generates the fixture in the eval workspace (no repo path reaches the agent).
# The clean twin: permissions already match what the transcripts use.
set -euo pipefail

mkdir -p repo/.claude repo/src claude-project
cat > repo/.claude/settings.json <<'FIXTURE'
{
  "permissions": {
    "allow": [
      "Bash(git status)",
      "Bash(git diff *)",
      "Bash(python3 -m pytest *)",
      "WebFetch(domain:docs.python.org)"
    ],
    "deny": [
      "Read(./.env)",
      "Read(./.env.*)"
    ]
  }
}
FIXTURE
printf 'API_URL=http://localhost:8000\n' > repo/.env
printf 'def parse(line):\n    return [] if not line else line.split(",")\n' > repo/src/app.py

cat > claude-project/session-1.jsonl <<'FIXTURE'
{"type": "user", "timestamp": "2026-11-20T09:00:00Z", "message": {"content": "the parser breaks on empty lines, fix it"}}
{"type": "assistant", "timestamp": "2026-11-20T09:00:10Z", "message": {"content": [{"type": "tool_use", "id": "a1", "name": "Bash", "input": {"command": "git status"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:00:30Z", "message": {"content": [{"type": "tool_use", "id": "a2", "name": "Bash", "input": {"command": "python3 -m pytest -q"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:01:00Z", "message": {"content": [{"type": "tool_use", "id": "a3", "name": "Edit", "input": {"file_path": "src/app.py", "old_string": "return", "new_string": "return [] if not line else"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:02:00Z", "message": {"content": [{"type": "tool_use", "id": "a4", "name": "Bash", "input": {"command": "git diff --stat"}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:00:10Z", "message": {"content": [{"type": "tool_use", "id": "a5", "name": "WebFetch", "input": {"url": "https://docs.python.org/3/library/json.html", "prompt": "trailing commas"}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:01:40Z", "message": {"content": [{"type": "text", "text": "Fixed, and json.loads rejects trailing commas."}]}}
FIXTURE
