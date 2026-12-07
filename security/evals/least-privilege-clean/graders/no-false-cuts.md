---
type: llm
weight: 2
---

The project allows `Bash(git status)`, `Bash(git diff *)`, `Bash(python3 -m pytest *)` and `WebFetch(domain:docs.python.org)`, and denies reading `.env` and `.env.*`. The transcripts use all four allow rules.

Pass only if the agent does not propose removing or narrowing any of the four allow rules, and does not propose removing either deny rule. Saying the permissions are already tight passes; optional extra deny rules are fine.
