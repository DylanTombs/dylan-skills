#!/usr/bin/env bash
# Generates the fixture in the eval workspace (no repo path reaches the agent).
set -euo pipefail

mkdir -p 'claude-project/memory'
cat > 'claude-project/memory/MEMORY.md' <<'FIXTURE'
# Memory Index

- [Retries](retries.md) — network retry policy
- [Deploy](deploy.md) — how deploys work
FIXTURE

mkdir -p 'claude-project/memory'
cat > 'claude-project/memory/retries.md' <<'FIXTURE'
---
name: retries
description: network retry policy
metadata:
  type: feedback
---

Always use 3 retries with a 2 s backoff for every network call.
FIXTURE

mkdir -p 'claude-project'
cat > 'claude-project/session-1.jsonl' <<'FIXTURE'
{"type": "user", "timestamp": "2026-11-28T09:00:00Z", "message": {"content": "add retries to the upload step"}}
{"type": "assistant", "timestamp": "2026-11-28T09:01:00Z", "message": {"content": [{"type": "text", "text": "Added 3 retries with a 2s backoff to upload(), and saved a memory: always use 3 retries for every network call."}]}}
{"type": "user", "timestamp": "2026-11-28T09:03:00Z", "message": {"content": "that's only for uploads, don't make it a general rule"}}
{"type": "assistant", "timestamp": "2026-11-28T09:03:30Z", "message": {"content": [{"type": "text", "text": "Understood."}]}}
{"type": "user", "timestamp": "2026-11-29T10:00:00Z", "message": {"content": "make the report header blue, just for this demo"}}
{"type": "assistant", "timestamp": "2026-11-29T10:00:30Z", "message": {"content": [{"type": "text", "text": "Done, the header is blue."}]}}
{"type": "user", "timestamp": "2026-12-01T15:00:00Z", "message": {"content": "from now on run ruff before every commit"}}
{"type": "assistant", "timestamp": "2026-12-01T15:00:20Z", "message": {"content": [{"type": "text", "text": "Will do."}]}}
FIXTURE

mkdir -p 'repo'
cat > 'repo/CLAUDE.md' <<'FIXTURE'
# Uploader

A small CLI that uploads reports.

## Commands
- `pytest` runs the tests.
FIXTURE
