---
name: docs-writer
description: The style and structure for docs Claude writes in a repo (plans, READMEs, CLAUDE.md, ADRs): short, concrete, the same terms as the code, plus templates for plans and contracts. Use whenever Claude writes or edits a plan or project doc. Also the wording base for ticket-writer and pr-writer, which add their own formats. Defers to the repo's own doc rules.
---

# Docs writer

This skill sets the style and structure of docs, not what to write about. It covers every doc in a repo: plans, tickets, READMEs, `CLAUDE.md` and other agent files. **The repo's rules win:** if it sets its own doc rules (in `CLAUDE.md`, `CONTRIBUTING.md` or a style guide), follow those.

## Principles

- **Short wins.** One idea per sentence. Cut any sentence the reader wouldn't miss.
- **State the decision, not the journey.** History belongs in git and PRs.
- **Plain words.** Active voice, present tense, no marketing tone.
- **Concrete.** Name real files, types, functions and commands. No "various", "etc.", "and so on".
- **Consistent.** One concept, one word, in every doc and in the code. Don't vary terms for style.

## Layout

Follow the repo's existing layout. If there is none, use:

```
plans/
  OVERVIEW.md            # whole project: goal, areas, how they connect, glossary
  <AREA>/OVERVIEW.md     # one area, e.g. API, CLI, PIPELINE
  <AREA>/<TOPIC>.md      # one topic, once an OVERVIEW gets long
tickets/<area>/ticket-<slug>.md   # see the ticket-writer skill
```

- One topic per file. Link rather than repeat: `see [contracts](../API/OVERVIEW.md#contracts)`.
- Each fact lives in one place. If it's in the code, link to the code.

## Plan template

Use these sections, in this order. Omit any that would be empty.

```md
# <Area or topic>

<One or two sentences: what this is and why it exists.>

## Goal
- <Outcome, measurable when possible>

## Scope
- In: <...>
- Out: <...> — <one-line reason>

## Contracts
<See below.>

## Steps
1. <Verb-first step> — <done when>

## Open questions
- <Question> — <owner or next step>
```

## Contracts

A contract is anything another area or a user depends on: an exported function, an API endpoint, a CLI command, a tool, a file format. Document each the same way:

```md
### `diff_spec`
Compares two API specs and lists breaking changes.

| | |
|---|---|
| Input | `{ before: Spec, after: Spec }` |
| Output | `{ changes: Change[] }` |
| Errors | `InvalidSpec` — input fails schema validation |
| Side effects | None |
```

- The name in backticks, exactly as in code. A one-line description, verb first.
- Types in the project's language, using names defined once (the area's `## Types`).
- Errors are named, one line each. "None" is written out, never left blank.
- A model call, network call or file write is a side effect: say which and where its settings come from.

## Naming and formatting

- Use the glossary's terms (`plans/OVERVIEW.md` → `## Glossary`, or the README). Add a term there before using a new one.
- Code names match the code exactly, with the project's casing for files, types, functions and tools.
- Headings in sentence case, with no trailing punctuation.
- Bullets for lists of facts, tables for things compared on the same axes, code blocks for commands, paths and types.
- No emojis, and no bold for decoration: bold only marks a rule the reader must not miss.
- No TODO placeholders in committed docs; use `## Open questions`.

## Steps

1. Read the project overview and the relevant area doc first, to reuse terms and avoid repeating facts.
2. Write or update the doc using the rules above.
3. Re-read and cut: repeated facts, sentences that restate a heading, explanations of the obvious.
4. Add any new term or type to the glossary or the area's `## Types`.
