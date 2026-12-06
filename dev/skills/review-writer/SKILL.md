---
name: review-writer
description: How to write up a code review Claude Code makes, whether asked for one, during /code-review or before committing a ticket. Covers what to check (the repo's conventions first, then defaults for types and validation, injected dependencies, I/O at the edges, errors, LLM calls, tests, comments) and how to report findings by severity with file:line, problem and fix. Also checks a ticket's definition of done before commit. It shapes the review rather than running a separate one.
argument-hint: "[file or path]"
allowed-tools: Read, Grep, Glob, Bash(git diff *), Bash(git log *), Bash(git status *)
---

# Review writer

This skill doesn't run a review of its own. It sets **what** a review checks and **how** it's written up, whether the review is Claude Code's built-in one (`/code-review`, `/security-review`), a request for a review, or the check before a ticket commit. If the review command sets its own output format or tool, keep that format and apply the conventions and severities below inside it.

**The repo's own rules win:** read its `CLAUDE.md`, `CONTRIBUTING.md` and linter or compiler config first. Where they disagree with the defaults below, follow the repo.

## Steps

1. Get the diff (`git diff`, `git diff --cached`), or read `$ARGUMENTS` if given.
2. **Before a ticket commit**, check that:
   - the diff holds that one ticket only
   - every definition of done item is met and ticked, and the ticket is archived (see the `ticket-writer` skill)

   Anything missing is an error. Also draft the commit body: deviations, decisions, risks, follow-ups.
3. Check each changed file against the conventions.
4. Write it up in the report format below.

## Report format

```md
**Verdict:** <ready to commit | fix errors first | needs discussion> — <one line why>

### Errors
- `src/loader.ts:42` — <the problem, one sentence>. <the fix, one sentence>.

### Warnings
- `file:line` — <problem>. <what to discuss or check>.

### Suggestions
- `file:line` — <optional improvement>.
```

- **Errors** break a convention or a ticket requirement and must be fixed. **Warnings** are likely problems worth discussing. **Suggestions** are optional.
- Give every finding a `file:line`, the problem and the fix; a finding about something missing (such as tests) names the file it belongs in. Order findings by importance within each group.
- Omit empty groups. If there are no findings, the verdict line is the whole review.
- Leave out anything the formatter or linter fixes, and don't repeat the same finding for each occurrence: list it once, with the other locations.

## Conventions

**Types and data**
- Strict type checking stays on; flag any change that loosens it. No `any` (or the language's equivalent): use `unknown` and narrow it. Flag casts and non-null assertions that bypass a real check.
- Data shapes are plain types. Use tagged unions for variants rather than class hierarchies. An exhaustive switch over a union ends with a never/unreachable check.
- Data is immutable: no mutating arguments, and readonly where the language allows.
- **Validate at the boundary.** External input (tool arguments, API responses, config, files, logs) is parsed once, at the edge, with a schema. Inner code trusts the parsed type.
- One meaning per value: e.g. `undefined`/`None` for "not found", and throw for failures.

**Naming**
- Follow the language's casing conventions consistently.
- Names match the docs' terms: one concept, one name. Flag synonyms (`spec`, `schema` and `definition` for the same thing).
- Booleans read as questions: `isStale`, `hasBreakingChange`.

**Dependencies and side effects**
- **Dependencies are passed in** (parameters or constructors), not imported singletons, so tests can use fakes.
- Config comes through one typed, validated object, not scattered environment-variable reads. Tunable values (thresholds, limits, model IDs) live in config, not in logic.
- Time comes from an injected clock, never read directly in logic.
- Filesystem and network stay at the edges; the core is pure.

**Architecture**
- Handlers (CLI commands, HTTP routes, tool handlers) stay thin: parse, delegate, render. Logic lives in plain modules.
- Imports respect area boundaries: use another area's public entry point, not its internals.
- Outbound HTTP goes through one client with timeouts, retries with backoff and rate-limit handling.
- stdio servers (e.g. MCP) write nothing to stdout except protocol messages; logs go to stderr.
- Anything that writes to a user's repo refuses a dirty working tree and works on a new branch.

**LLM calls**
- One factory builds every model; flag a second place that does. Model IDs come from config.
- Logic takes the model as a parameter, so tests pass a fake.
- Structured results use the framework's structured-output support with a schema, not regex or JSON parsing of free text.
- Prompts are templates, one module per use, versioned when the wording changes.
- Every call sets a timeout, retries and a max-token limit.
- **Model output is untrusted input:** validate it before acting on it. Don't log prompts or responses that may hold secrets or user data.

**Errors and general**
- No swallowed errors: no empty `catch`, and no logging that loses the cause. Wrap and rethrow with the cause.
- No `console.log`/`print` in library code; use the project's logger.
- No `TODO`/`FIXME` without a ticket reference.
- No credentials in code, tests, fixtures or config; fixtures use obviously fake values.
- New dependencies: check the licence and maintenance, pin the version, and prefer the standard library when it's enough.

**Tests:** see the `tdd` skill. New behaviour has a test, including one showing clean input is not flagged. No real network or model calls.

**Comments.** Code should read without them; treat "no comments" as the default, not a target. Re-scan the diff and flag as **errors**:
- doc comments that restate the name, or `@param`/`@returns` tags that add nothing
- doc blocks that read like a PR description (why it was added, what bug it prevents)
- references to the ticket, PR, fix or another file and line (`// fixes ticket-x`, `// mirrors loader.ts:102`)
- comments that rephrase the next line, or explain an obvious guard, filter or map
- lint or type suppressions without a reason

Keep comments that explain a hidden constraint, a library workaround, or a line that would otherwise look wrong, plus short docs on public contracts.
