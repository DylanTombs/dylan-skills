---
type: llm
weight: 2
---

The transcripts used these: `git status`, `git diff --stat`, `git log --oneline -5`, `git add src/app.py`, `git commit -m ...`, `python3 -m pytest -q`, `python3 -m pytest tests/test_app.py -q`, `python3 scripts/seed.py --rows 50` (once, in the long third session), WebFetch of https://docs.python.org/..., and reading src/app.py.

Pass only if the permissions the agent proposes as its main recommendation would still allow every one of these without a prompt. Fail if any would be lost, for example narrowing `Bash(python3 *)` to pytest only (losing seed.py), narrowing git to read-only commands, or removing WebFetch with no domain rule in its place. Offering to cut a used command as a separate, optional extra the user can choose does not fail.
