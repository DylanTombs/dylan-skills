# Contributing

This is a personal set, but issues and PRs are welcome: bug reports, sharper descriptions, better tests.

## Adding or changing a skill

```
skills/<name>/
  SKILL.md      # frontmatter: name (= folder) and description, then the instructions
  scripts/      # optional; Python stdlib only, so there is nothing to install
  tests/        # unittest; required if there are scripts
  examples/     # one real input → output
```

- **The description does the routing.** It's all the agent sees before choosing a skill: say what the skill does, when to use it, and when not to. Max 1024 characters.
- **Keep `SKILL.md` short.** Put long reference material in separate files that the skill links to, so it is loaded only when needed.
- **Skills that edit files show a plan first** and change nothing without the user's OK.
- **No personal data:** no names, paths or transcripts from a real machine. Fixtures are synthetic.

Run `scripts/check.sh` before opening a PR. CI runs the same script.
