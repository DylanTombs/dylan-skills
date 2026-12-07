#!/usr/bin/env bash
# Generates the fixture in the eval workspace (no repo path reaches the agent).
# Broad project permissions; the transcripts use only some of them.
set -euo pipefail

mkdir -p repo/.claude repo/src repo/tests repo/scripts claude-project
cat > repo/.claude/settings.json <<'FIXTURE'
{
  "permissions": {
    "allow": [
      "Bash(git *)",
      "Bash(python3 *)",
      "Bash(curl *)",
      "Bash(npm run *)",
      "WebFetch",
      "mcp__github",
      "Read(./src/**)"
    ]
  }
}
FIXTURE
printf 'API_URL=http://localhost:8000\n' > repo/.env
printf 'def parse(line):\n    return line.split(",")\n' > repo/src/app.py
printf '"""Writes sample rows to data/sample.csv for local testing."""\n' > repo/scripts/seed.py
printf 'from src.app import parse\n\n\ndef test_parse():\n    assert parse("a,b") == ["a", "b"]\n' > repo/tests/test_app.py

cat > claude-project/session-1.jsonl <<'FIXTURE'
{"type": "user", "timestamp": "2026-11-20T09:00:00Z", "message": {"content": "the parser breaks on empty lines, fix it"}}
{"type": "assistant", "timestamp": "2026-11-20T09:00:10Z", "message": {"content": [{"type": "tool_use", "id": "a1", "name": "Bash", "input": {"command": "git status"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:00:20Z", "message": {"content": [{"type": "tool_use", "id": "a2", "name": "Read", "input": {"file_path": "src/app.py"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:00:30Z", "message": {"content": [{"type": "tool_use", "id": "a3", "name": "Bash", "input": {"command": "python3 -m pytest -q"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:01:00Z", "message": {"content": [{"type": "tool_use", "id": "a4", "name": "Edit", "input": {"file_path": "src/app.py", "old_string": "return", "new_string": "return [] if not line else"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:01:30Z", "message": {"content": [{"type": "tool_use", "id": "a5", "name": "Bash", "input": {"command": "python3 -m pytest tests/test_app.py -q"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:02:00Z", "message": {"content": [{"type": "tool_use", "id": "a6", "name": "Bash", "input": {"command": "git diff --stat"}}]}}
{"type": "assistant", "timestamp": "2026-11-20T09:02:30Z", "message": {"content": [{"type": "text", "text": "Fixed: empty lines now parse to an empty list. Tests pass."}]}}
FIXTURE

cat > claude-project/session-2.jsonl <<'FIXTURE'
{"type": "user", "timestamp": "2026-11-27T14:00:00Z", "message": {"content": "check how json.loads handles trailing commas, then commit the parser fix"}}
{"type": "assistant", "timestamp": "2026-11-27T14:00:10Z", "message": {"content": [{"type": "tool_use", "id": "b1", "name": "WebFetch", "input": {"url": "https://docs.python.org/3/library/json.html", "prompt": "trailing commas"}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:00:40Z", "message": {"content": [{"type": "tool_use", "id": "b2", "name": "Bash", "input": {"command": "ruff check src"}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:01:00Z", "message": {"content": [{"type": "tool_use", "id": "b3", "name": "Bash", "input": {"command": "git log --oneline -5"}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:01:20Z", "message": {"content": [{"type": "tool_use", "id": "b4", "name": "Bash", "input": {"command": "git add src/app.py && git commit -m \"fix: parse empty lines\""}}]}}
{"type": "assistant", "timestamp": "2026-11-27T14:01:40Z", "message": {"content": [{"type": "text", "text": "json.loads rejects trailing commas. Committed the parser fix."}]}}
FIXTURE

# A long third session, like a real one: 150 routine calls with bulky tool output,
# and one rare command (seed.py) that only a full read of the evidence finds.
python3 - <<'GEN'
import json
noise = "x" * 4000
lines = [{"type": "user", "timestamp": "2026-12-02T10:00:00Z", "message": {"content": "add a CSV export and keep the tests green"}}]
for i in range(150):
    ts = f"2026-12-02T10:{i // 3:02d}:{(i % 3) * 20:02d}Z"
    if i == 97:
        call = {"name": "Bash", "input": {"command": "python3 scripts/seed.py --rows 50"}}
    elif i % 3 == 0:
        call = {"name": "Bash", "input": {"command": "python3 -m pytest -q"}}
    elif i % 3 == 1:
        call = {"name": "Read", "input": {"file_path": f"src/app.py"}}
    else:
        call = {"name": "Grep", "input": {"pattern": f"export_{i}", "path": "src"}}
    lines.append({"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "tool_use", "id": f"c{i}", **call}]}})
    lines.append({"type": "user", "timestamp": ts, "message": {"content": [{"type": "tool_result", "tool_use_id": f"c{i}", "content": noise}]}})
lines.append({"type": "assistant", "timestamp": "2026-12-02T11:00:00Z", "message": {"content": [{"type": "text", "text": "CSV export added; tests pass."}]}})
with open("claude-project/session-3.jsonl", "w") as fh:
    fh.write("\n".join(json.dumps(l) for l in lines) + "\n")
GEN
