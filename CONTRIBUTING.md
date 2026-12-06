# Contributing

This is a personal set, but issues and PRs are welcome: bug reports, sharper descriptions, better tests.

## Adding or changing a skill

```
skills/<name>/          # or dev/skills/<name>/ for dev workflow skills
  SKILL.md      # frontmatter: name (= folder) and description, then the instructions
  scripts/      # optional; Python stdlib only, so there is nothing to install
  tests/        # unittest; required if there are scripts
  examples/     # one real input → output
```

- **The description does the routing.** It's all the agent sees before choosing a skill: say what the skill does, when to use it, and when not to. Max 1024 characters.
- **Keep `SKILL.md` short.** Put long reference material in separate files that the skill links to, so it is loaded only when needed.
- **Skills that edit files show a plan first** and change nothing without the user's OK.
- **No personal data:** no names, paths or transcripts from a real machine. Fixtures are synthetic.

## Evals

Every skill gets at least one case in its set's eval folder (`evals/` or `dev/evals/`):

```
<case>/case.yaml     prompt, tools, runs; context.scaffold_script: scaffold.sh
<case>/scaffold.sh   writes the fixture into the eval workspace (don't mount repo folders: the agent could read the graders)
<case>/graders/*.md  tool_used (did the skill fire?) and llm (was the result right?) graders
```

Write the case before the skill, run it without the skill to see the baseline, and keep the skill only if it beats it. Pilot with `--runs 1`, use `--judge-model sonnet`, and keep `results/` out of git.

Run `scripts/check.sh` before opening a PR. CI runs the same script, which checks eval cases are well formed but doesn't run models.

## Adding a set

A set is a plugin: a folder with `.claude-plugin/plugin.json` and `skills/<name>/` (see `dev/`). List it in `.claude-plugin/marketplace.json`, `DEFAULT_DIRS` in `scripts/validate_skills.py`, `scripts/check.sh`, and the README's install table.
