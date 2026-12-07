# Worked example

Input: the test fixture in [`tests/fixtures/broad/`](../tests/fixtures/broad). It has a project whose settings allow `Bash(python3 *)`, `Bash(curl *)`, a bare `WebFetch` and `mcp__github`, and two short sessions.

## 1. Measure

```
$ python3 -I scripts/usage.py --project repo --dir transcripts
# least-privilege report

settings: repo/.claude/settings.json
evidence: 2 sessions, 10 tool calls, 2026-11-20 to 2026-11-27

## allow
  used 1   Bash(git status)   [settings.json]
  used 3   Bash(python3 *)   [settings.json]
           broad: `python3` with any arguments runs any code
           narrow to: Bash(python3 -m pytest *), Bash(python3 scripts/seed.py *)
  UNUSED  Bash(curl *)   [settings.json]
           broad: `curl` with any arguments can send data anywhere
  used 1   WebFetch   [settings.json]
           broad: fetches from any site
           narrow to: WebFetch(domain:docs.python.org)
  UNUSED  mcp__github   [settings.json]
  used 1   Read(./src/**)   [settings.json]
           note: reads inside the project need no rule

## used but not allowed (prompted, or ran under the permission mode)
  1x  Bash(ruff check *)   e.g. ruff check src
  (and 2 read-only commands such as ls, cat and grep, which need no rule)

## secrets not denied
  Read(./.env)
  Read(./.env.*)
```

## 2. Check a draft proposal

A first draft narrowed `Bash(python3 *)` to pytest only, and added the two deny rules:

```json
{"permissions": {
  "allow": ["Bash(git status)", "Bash(python3 -m pytest *)", "WebFetch(domain:docs.python.org)"],
  "deny": ["Read(./.env)", "Read(./.env.*)"]
}}
```

```
$ python3 -I scripts/usage.py --project repo --dir transcripts --proposed proposed.json
…
## the proposal would stop allowing (these would prompt)
  1x  Bash(python3 scripts/seed.py *)   e.g. python3 scripts/seed.py --rows 5
```

The draft would break `seed.py`, which the user ran. The skill adds `Bash(python3 scripts/seed.py *)` back and checks the proposal again before showing it.

## 3. The plan shown to the user

| Rule | Change | Why |
|---|---|---|
| `Bash(curl *)` | remove | unused in 2 sessions; can send data anywhere |
| `mcp__github` | remove | unused in 2 sessions |
| `Bash(python3 *)` | → `Bash(python3 -m pytest *)`, `Bash(python3 scripts/seed.py *)` | runs any code; only these 2 forms ran |
| `WebFetch` | → `WebFetch(domain:docs.python.org)` | any site; 1 fetch, to that domain |
| `Read(./src/**)` | remove | reads inside the project need no rule |
| — | add deny `Read(./.env)`, `Read(./.env.*)` | `.env` reads aren't denied (the Read tool only; `cat .env` in Bash still prompts) |

**Who loses what:** `curl`, other Python scripts, the GitHub MCP tools and other sites will now ask first. Evidence is thin (2 sessions over a week), so the removals are low-evidence.
