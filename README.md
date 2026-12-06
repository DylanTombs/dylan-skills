# dylan-skills

[![ci](https://github.com/DylanTombs/dylan-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/DylanTombs/dylan-skills/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757.svg)](#install)

> My own agent skills for Claude Code: how I work, packaged so an agent works that way too.

A skill is a folder with a `SKILL.md`: a short description that tells the agent *when* to use it, then the instructions, plus optional scripts. The agent reads only the description until a task matches, so skills cost almost no context until they're needed.

## Skills

| Skill | What it does | Run it |
|---|---|---|
| [**dream**](skills/dream/SKILL.md) | Consolidates and fact-checks the agent's memory, `CLAUDE.md`s, rules and skills against what you actually typed in past sessions. | `/dream` |

More are on the way; see the [roadmap](docs/ROADMAP.md).

## Install

**The whole set, as a plugin** (Claude Code 2.1.275+):

```
/plugin install dylan-skills --marketplace DylanTombs/dylan-skills
```

On older versions: `/plugin marketplace add DylanTombs/dylan-skills`, then `/plugin install dylan-skills@dylan-skills`. Plugin skills are namespaced, e.g. `/dylan-skills:dream`.

**One skill**, linked so `git pull` keeps it up to date:

```bash
git clone https://github.com/DylanTombs/dylan-skills.git
ln -s "$PWD/dylan-skills/skills/dream" ~/.claude/skills/dream
```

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
- **Each skill ships with tests and a real example.** `scripts/validate_skills.py` checks every `SKILL.md` against the format.

```
.claude-plugin/        plugin + marketplace manifests
skills/<name>/         SKILL.md, scripts/, tests/, examples/
scripts/check.sh       everything CI runs
docs/ROADMAP.md        planned skills
```

## Contributing

Issues and PRs welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Run `scripts/check.sh` first.

## License

[MIT](LICENSE)
