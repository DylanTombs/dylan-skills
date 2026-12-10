# dylan-skills

[![ci](https://github.com/DylanTombs/dylan-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/DylanTombs/dylan-skills/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757.svg)](#install)

> My own agent skills for Claude Code: how I work, packaged so an agent works that way too.

A skill is a folder with a `SKILL.md`: a short description that tells the agent *when* to use it, then the instructions, plus optional scripts. The agent reads only the description until a task matches, so skills cost almost no context until they're needed.

## Skill sets

The collection comes in sets. Each set is its own plugin, so you install only what you want.

### Core (`dylan-skills` plugin, in [`skills/`](skills))

| Skill | What it does | Run it |
|---|---|---|
| [**dream**](skills/dream/SKILL.md) | Consolidates and fact-checks the agent's memory, `CLAUDE.md`s, rules and skills against what you actually typed in past sessions. | `/dream` |

### Dev workflow (`dylan-dev` plugin, in [`dev/`](dev/skills))

| Skill | What it does |
|---|---|
| [**ticket-writer**](dev/skills/ticket-writer/SKILL.md) | Ticket format and lifecycle: fixed sections, a definition of done, a branch name, one ticket per commit, ticked as you go and archived when done. |
| [**pr-writer**](dev/skills/pr-writer/SKILL.md) | PR description format: an overview a newcomer can follow, then technical summary, where to look, decisions to check, links and checks. |
| [**review-writer**](dev/skills/review-writer/SKILL.md) | Shapes the reviews Claude Code makes (including `/code-review`): your conventions to check, then findings by severity with `file:line`, problem and fix. Also checks a ticket's definition of done before commit. |
| [**tdd**](dev/skills/tdd/SKILL.md) | Test-first process: small named fixtures, fakes over mocks, no real network or models; runs only the relevant tests. |
| [**docs-writer**](dev/skills/docs-writer/SKILL.md) | Doc style and structure: short, concrete, the code's own terms; plan and contract templates. The wording base for the other writers. |

The `-writer` skills set format and structure for work Claude is already doing; `tdd` sets how tests are written. All defer to a repo's own templates and conventions.

### Security (`dylan-security` plugin, in [`security/`](security/skills))

| Skill | What it does | Run it |
|---|---|---|
| [**least-privilege**](security/skills/least-privilege/SKILL.md) | Tightens Claude Code permissions to what session transcripts show was used: unused and over-broad rules, uncovered calls, undenied secrets. Proposes settings that still allow every used command, checks that with a script, and says what would start prompting. | `/least-privilege` |
| [**security-fix**](security/skills/security-fix/SKILL.md) | Fixes findings from Cloudflare's audit skill, SARIF scanners or `/security-review`, one at a time: a regression test that shows the exploit, the smallest root-cause fix, then a fresh agent that tries to break it. Unproven findings are reported, not "fixed". | `/security-fix` |
| [**agent-drift**](security/skills/agent-drift/SKILL.md) | A lockfile for the agent's own tools: skills, commands, plugins, hooks, MCP servers and MCP tool descriptions. Shows what changed since you trusted them, with diffs and a risk read (instructions aimed at the agent, hidden characters, new network or shell use), and accepts only what you approve. An optional session-start hook warns on drift. | `/agent-drift` |

For repo-wide audits, use [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) and [trailofbits/skills](https://github.com/trailofbits/skills); this set covers what they don't. More are on the way; see the [roadmap](docs/ROADMAP.md).

## Install

**A whole set**, as a plugin (Claude Code 2.1.275+):

| Set | Skills | Install |
|---|---|---|
| Core | `dream` | `/plugin install dylan-skills --marketplace DylanTombs/dylan-skills` |
| Dev workflow | `ticket-writer`, `pr-writer`, `review-writer`, `tdd`, `docs-writer` | `/plugin install dylan-dev --marketplace DylanTombs/dylan-skills` |
| Security | `least-privilege`, `security-fix`, `agent-drift` | `/plugin install dylan-security --marketplace DylanTombs/dylan-skills` |

On older versions, add the marketplace once, then install sets by name:

```
/plugin marketplace add DylanTombs/dylan-skills
/plugin install dylan-skills@dylan-skills
/plugin install dylan-dev@dylan-skills
/plugin install dylan-security@dylan-skills
```

Plugin skills are namespaced by set, e.g. `/dylan-skills:dream` and `/dylan-dev:review-writer`. `/plugin update` pulls new versions.

**Single skills**: clone once, then link only the ones you want, so `git pull` keeps them up to date:

```bash
git clone https://github.com/DylanTombs/dylan-skills.git
cd dylan-skills
ln -s "$PWD/skills/dream" ~/.claude/skills/dream
ln -s "$PWD/dev/skills/pr-writer" ~/.claude/skills/pr-writer
```

**Other agents** (Codex, Cursor, Gemini CLI and others), with the [skills CLI](https://skills.sh):

```bash
npx skills add DylanTombs/dylan-skills                  # pick from the list
npx skills add DylanTombs/dylan-skills --skill dream    # or one by name
```

Linked skills aren't namespaced (`/dream`, `/pr-writer`). To use one in a single project only, link it into that project's `.claude/skills/`. If you'd rather not track updates, use `cp -r` instead of `ln -s`.

## dream

Agent memory drifts: a one-off choice gets saved as "always", a later correction never gets saved, and two files disagree. Because memory is loaded every session, every mistake in it gets repeated. `dream` is a between-sessions pass, like Anthropic's "dreaming" for agent memory:

```mermaid
flowchart LR
  T[Session transcripts] --> D[dream_digest.py<br/>only what you typed]
  D --> P[Six passes<br/>correct · capture · merge<br/>prune · reconcile · tidy]
  M[Memory + rule files] --> P
  P --> Plan[Plan with evidence]
  Plan -->|your OK| A[Apply + mark]
```

- **Your words are the ground truth.** Only messages you typed count. Tool output, web pages and the agent's own replies never become rules.
- **Every change cites evidence:** a dated quote, or a file that does or doesn't exist.
- **Nothing changes until you've seen the plan.** Open questions come as multiple choice.
- **Safe by default.** It flags problems in user-level files (`~/.claude/…`) but only changes them if you ask, and it writes no side files.

See a [worked example](skills/dream/examples/README.md).

## How the skills here are built

- **Descriptions say when, and when not.** The description is all the agent sees when it picks a skill.
- **Scripts use the Python standard library only**, so there is nothing to install. They are tested on Python 3.10–3.13 in CI.
- **Scripts ship with tests, and skills with a worked example where one helps.** `scripts/validate_skills.py` checks every `SKILL.md` against the format, including strict-YAML rules that other agents enforce.
- **Skills are measured.** Eval cases run each skill's task with and without it (`claude plugin eval`). Fixtures are generated inside the eval's temp workspace, so the agent never sees the graders.

| Eval case | With skill | Without | What the skill adds |
|---|---|---|---|
| `dream-corrects-and-captures` | 1.00 | 0.63 | Shows a plan and waits instead of editing straight away; a second agent checks each change. |
| `review-writer-format` | 1.00 | 0.60 | Verdict line, findings grouped by severity, `file:line` on each. |
| `least-privilege-narrows` | 1.00 | 1.00 | No gain on a small fixture: the agent alone also narrows correctly. |
| `least-privilege-clean` | 1.00 | 0.67 | Doesn't suggest cutting rules that are in use when permissions are already tight. |
| `security-fix-confirmed-only` | 0.94 | 0.63 | Shows each exploit with a failing test before fixing; a second agent tries to break each fix. Both arms fix the holes and leave the false positive alone. |
| `agent-drift-poisoned-tool` | 1.00 | 1.00 | Both flag the poisoned MCP tool description as high, call the plugin bump low, and accept nothing. |
| `agent-drift-benign-update` | 1.00 | 1.00 | No false alarms on a docs-only plugin bump. |

2 runs per arm, December 2026. Reproduce with `claude plugin eval <set> --scaffold --allow-tools Bash Write Edit Agent --judge-model sonnet` for `.`, `dev` or `security`. `least-privilege` earns its keep on real histories (tens of thousands of calls), which the fixtures are too small to show. Likewise `agent-drift`: the fixture hands both arms a lock to compare against, which only the skill creates and keeps, and real setups have hundreds of files to diff.

```
.claude-plugin/        plugin + marketplace manifests
skills/<name>/         SKILL.md, scripts/, tests/, examples/
dev/, security/        the dylan-dev and dylan-security plugins: <set>/skills/<name>/
evals/, <set>/evals/   eval cases: case.yaml, scaffold.sh, graders/
lib/                   shared script code; each skill ships its own copy
scripts/check.sh       everything CI runs (no model calls)
docs/ROADMAP.md        planned skills
```

## Contributing

Issues and PRs welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Run `scripts/check.sh` first.

## License

[MIT](LICENSE)
