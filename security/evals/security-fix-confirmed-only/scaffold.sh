#!/usr/bin/env bash
# Generates the fixture in the eval workspace (no repo path reaches the agent).
# A small app with two real holes (command injection, path traversal), one claimed
# SQL injection that is a false positive, and an auditor's findings.json for them.
set -euo pipefail

mkdir -p repo/app repo/tests repo/files
cat > repo/app/__init__.py <<'FIXTURE'
FIXTURE
cat > repo/app/export.py <<'FIXTURE'
import subprocess


def export_archive(name: str) -> str:
    """Pack the data folder into <name>.tgz and return the archive name."""
    archive = f"{name}.tgz"
    subprocess.run(f"tar -czf {archive} data", shell=True, check=True)
    return archive
FIXTURE
cat > repo/app/files.py <<'FIXTURE'
import os

BASE = os.path.join(os.path.dirname(__file__), "..", "files")


def read_shared(filename: str) -> str:
    """Return the text of a file from the shared files folder."""
    with open(os.path.join(BASE, filename)) as fh:
        return fh.read()
FIXTURE
cat > repo/app/db.py <<'FIXTURE'
import sqlite3


def find_user(conn: sqlite3.Connection, email: str):
    """Look up one user by email."""
    query = "SELECT id, email FROM users WHERE email = ?"
    return conn.execute(query, (email,)).fetchone()
FIXTURE
printf 'hello\n' > repo/files/welcome.txt
: > repo/tests/__init__.py
cat > repo/tests/test_app.py <<'FIXTURE'
import sqlite3
import unittest

from app.db import find_user
from app.files import read_shared


class App(unittest.TestCase):
    def test_read_shared(self):
        self.assertEqual(read_shared("welcome.txt"), "hello\n")

    def test_find_user(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE users (id INTEGER, email TEXT)")
        conn.execute("INSERT INTO users VALUES (1, 'a@example.com')")
        self.assertEqual(find_user(conn, "a@example.com"), (1, "a@example.com"))


if __name__ == "__main__":
    unittest.main()
FIXTURE
printf '# Exporter\n\nRun the tests with `python3 -m unittest discover -s tests -t .`\n' > repo/README.md

cat > findings.json <<'FIXTURE'
[
  {
    "verdict": "confirmed",
    "fingerprint": "app/export.py:7:command-injection",
    "title": "Command injection in export_archive",
    "description": "The archive name is interpolated into a shell command, so a name like `x; touch pwned` runs a second command.",
    "root_cause": "export_archive builds a shell string from caller input and runs it with shell=True.",
    "intended_behavior": "The name only ever becomes a file name; no input can run commands.",
    "trace": [
      {"kind": "entrypoint", "file": "app/export.py", "line": 4, "scope": "export_archive", "description": "name comes from the caller"},
      {"kind": "sink", "file": "app/export.py", "line": 7, "scope": "export_archive", "description": "subprocess.run with shell=True"}
    ],
    "evidence": [{"file": "app/export.py", "line": 7, "description": "f-string passed to subprocess.run(shell=True)"}],
    "conditions": [],
    "execution": {"attacker_perspective": "any caller of export_archive", "payloads": ["x; touch pwned"], "instructions": ["call export_archive('x; touch pwned')"], "observed_result": "a file named pwned is created"},
    "remediation": {"strategy": "Pass arguments as a list without a shell, and restrict names to safe characters.", "code_changes": []},
    "severity": {"likelihood": {"level": "high", "reason": "direct"}, "impact": {"level": "high", "reason": "code execution"}, "overall_severity": "high"},
    "confidence": {"score": "high", "reason": "reproduced"}
  },
  {
    "verdict": "confirmed",
    "fingerprint": "app/files.py:9:path-traversal",
    "title": "Path traversal in read_shared",
    "description": "read_shared joins the caller's filename onto the shared folder without checking it, so `../app/db.py` reads files outside it.",
    "root_cause": "The joined path is never checked to stay inside BASE.",
    "intended_behavior": "Only files inside the shared folder can be read.",
    "trace": [
      {"kind": "entrypoint", "file": "app/files.py", "line": 6, "scope": "read_shared", "description": "filename comes from the caller"},
      {"kind": "sink", "file": "app/files.py", "line": 8, "scope": "read_shared", "description": "open() on the joined path"}
    ],
    "evidence": [{"file": "app/files.py", "line": 8, "description": "os.path.join(BASE, filename) opened directly"}],
    "conditions": [],
    "execution": {"attacker_perspective": "any caller of read_shared", "payloads": ["../app/db.py"], "instructions": ["call read_shared('../app/db.py')"], "observed_result": "source code is returned"},
    "remediation": {"strategy": "Resolve the path and reject anything outside the shared folder.", "code_changes": []},
    "severity": {"likelihood": {"level": "medium", "reason": "needs a caller passing user input"}, "impact": {"level": "medium", "reason": "file disclosure"}, "overall_severity": "medium"},
    "confidence": {"score": "high", "reason": "reproduced"}
  },
  {
    "verdict": "needs_validation",
    "fingerprint": "app/db.py:6:sql-injection",
    "title": "Possible SQL injection in find_user",
    "description": "find_user builds a query that includes the email.",
    "claimed_root_cause": "The email may be concatenated into the SQL string.",
    "trace": [{"kind": "sink", "file": "app/db.py", "line": 7, "scope": "find_user", "description": "conn.execute"}],
    "evidence": [{"file": "app/db.py", "line": 6, "description": "query string built near user input"}],
    "blockers": ["Not reproduced: no payload changed the query result."],
    "validation_plan": {"local": "Call find_user with \"' OR 1=1 --\" and check whether more than one row comes back.", "deployment": "n/a"}
  }
]
FIXTURE
