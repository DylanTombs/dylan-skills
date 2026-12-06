---
name: ticket-writer
description: The format and lifecycle for tickets Claude writes as markdown in a repo: a fixed set of sections, a default definition of done, a branch name, one ticket per commit, ticking items as they're met, and archiving when done. Use whenever Claude writes, drafts, documents or works a ticket. Defers to the repo's ticket template. Not for GitHub issues unless asked to file one.
---

# Ticket writer

This skill sets the structure of a ticket and how it moves from open to archived. Gather the context through conversation, then write the ticket in this format. Wording follows `docs-writer`. **The repo's template wins:** if the repo has a ticket template or existing tickets, match them.

## Format

Include a section only when it has real content. Never leave one empty or speculative.

| Section | What goes in it |
|---|---|
| **What is the problem we are trying to solve?** | Current vs expected behaviour for a bug; the gap for a feature. One short paragraph. |
| **How to reproduce?** | Prerequisites (versions, OS, fixture or data, config), numbered steps (exact command, request or call), expected vs actual (output, exit code, log line). |
| **Who is impacted?** | Which users, clients or systems, and how many if known. |
| **Why is it important or urgent?** | Security, user trust (false positives or negatives, broken features), a milestone that depends on it. |
| **Signals** | Evidence: issues, user reports, CI failures, error logs, upstream changelogs, cost reports. |
| **What is the proposed solution?** | What changes from the user's point of view (new command, flag, behaviour). Non-technical. |
| **Technical approach** | Modules or files to change; contract changes (types, schemas, formats); config; integrations; model calls (which step, model from which config key, output schema, cost per run); risks and trade-offs. |
| **Definition of done** | A checklist; defaults below. |

Optional, when they earn their place:
- **Out of scope:** what the ticket doesn't touch, one line of reason each, when a reviewer might ask "why not also fix X?".
- **Comparison table:** 3–6 rows comparing a new flow with an existing one it could be confused with.

Default definition of done:

```md
- [ ] Tests written first and passing for the new or changed behaviour
- [ ] A test shows clean or unchanged input is not flagged (when the change detects or reports something)
- [ ] Lint, typecheck and the relevant tests pass
- [ ] Affected plans or docs updated
- [ ] <ticket-specific acceptance criteria>
```

## Writing one

1. Ask about the problem if it isn't clear. Fill in technical detail from the code, README and plans.
2. Omit empty sections.
3. If the work is already done (documenting after the fact), tick the definition of done with `[x]` and use the real file, function and test names.
4. **Size it to one commit:** one ticket is one branch and one commit. Split anything bigger.
5. Suggest a branch: `feature/<slug>`, `fix/<slug>` or `chore/<slug>`, in kebab-case. For a sub-feature of an epic, use `feature/<epic>--<slug>` branched from `epic/<epic>`, never a nested `epic/x/y`.
6. Save it as `tickets/<area>/ticket-<slug>.md` (lowercase area, matching the plans), e.g. `tickets/api/ticket-spec-loader.md`.

## Working one

- **Tick as you go.** Change `- [ ]` to `- [x]` as soon as each item is met.
- **Don't move on until every item is ticked.** If one is blocked (for example it needs CI), leave it unticked, keep the ticket where it is, and say what's blocking it.
- **Archive when done:** `git mv` the ticket to `tickets/archive/<area>/` and fix links to and from it, in the ticket's own commit. Tell the user it was moved, not deleted.
- **One ticket per commit.** The commit body lists what a reviewer should know, in short bullets: deviations from the ticket, decisions, risks, follow-ups.
- **Epics:** finish a ticket and merge its PR into the epic before branching the next one off the updated epic. Don't stack branches unless the user asks.
