---
name: pr-writer
description: The format for a pull request description Claude writes. An overview a newcomer to that part of the repo can follow, then a technical summary, where to look, decisions to check, links and checks. Use whenever Claude writes or updates a PR description, including when opening a PR. Defers to the repo's PR template. Sets the structure only; it doesn't decide when to open a PR.
---

# PR writer

This skill sets the structure and wording of a PR description, not the workflow around it. Write so that someone who has never worked on this part of the repo understands the PR, and a reviewer knows where to look. Wording follows `docs-writer`. **The repo's template wins:** if there is a `.github/pull_request_template.md`, fill that in, using the guidance below for each part.

## Format

Use these sections, in this order. Omit any that would be empty.

```md
## Overview
## Technical summary
## Notes for reviewer
## Decisions to check
## Links
## Checks
```

**Overview:** plain language, no code.
- Start with the problem in one or two sentences: what was missing or broken, and who it affects.
- Then what changes, from the user's or caller's point of view.
- Give a newcomer the context: which area of the repo, and how it fits the bigger picture.
- Explain a project term the first time it's used, in a few words: "a trace (a record of what an agent did in one run)".
- No file paths, type names or code here.

**Technical summary**
- The main entry point by name and file: `runLearningLoop(agent, deps)` in `src/learning-loop.ts`.
- The flow as numbered steps if there is one, otherwise bullets.
- Contract changes: exported functions, types, endpoints, tools, config keys.
- Supporting changes elsewhere, one bullet each.

**Notes for reviewer**
- The files to read first, in reading order, with one line each.
- What needs a careful look: tricky logic, error handling, anything that writes files, touches a repo or calls a model or the network.
- What tests fake, and what isn't built yet.
- Known gaps and follow-ups, with a ticket reference where there is one.

**Decisions to check:** only choices a reviewer could reasonably challenge. One bullet each: what was chosen, the alternative, and why.

```md
- Rollback removes only the lessons this version added, rather than restoring the old file from git. Keeps the change to one file and avoids reading git history.
```

**Links:** the ticket file (open or archived), the branch and its target, the epic and any PRs this depends on or that build on it, and related commits by short hash with one line each.

**Checks:** lint, typecheck and build results; which tests ran (files or folders) and how many passed. Say when only the relevant tests ran and CI runs the rest.

## Steps

1. Find the target branch (`main` or the epic). Read the ticket, `git log <target>..HEAD` and `git diff <target>...HEAD`.
2. Read the project overview and the area's docs, so the overview uses the right terms.
3. Write the description in the format above.
4. Re-read it as a newcomer. If the overview needs a code name to make sense, rewrite it.
5. End with the attribution line the session's instructions specify, if any, and nothing else.
6. Open or update the PR only when asked: `gh pr create --body-file <file>` or `gh pr edit <n> --body-file <file>`.
