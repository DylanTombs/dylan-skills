# Roadmap

Planned skills, grouped the way the set is presented. ✅ = shipped.

| Group | Skill | What it does |
|---|---|---|
| Maintain | **dream** ✅ | Consolidates and fact-checks memory and rule files against past sessions. |
| Dev | **ticket-writer**, **pr-writer**, **review-writer**, **tdd**, **docs-writer** ✅ | Ticket → test-first → review → PR workflow, as the `dylan-dev` plugin. |
| Build | **repo-glow-up** | Turns a working repo into a showcase repo: hero GIF, badges, architecture diagram, quick start, CI, licence. |
| Build | **paper-to-code** | ML or maths paper → minimal faithful implementation, equations mapped to functions, tests on toy cases. |
| Ship | **commit-story** | A branch's diff → clean conventional commits and a changelog entry (PR text comes from `pr-writer`). |
| Ship | **launch-kit** | From a repo: a LinkedIn post, an X thread, a reel script and a demo shot list. |
| Create | **reel-script** | Short-form format: hook, setup, payoff, CTA, with on-screen text cues and timing. |
| Create | **newsletter-issue** | Weekly newsletter template: sections, word budgets, a tip slot, subject-line rules. |
| Create | **chart-that-slaps** | Picks the chart form, a colour-blind-safe palette and clean labels; renders a PNG. |
| Learn | **interview-coach** | Runs a timed scenario from [ai-interview-playground](https://github.com/DylanTombs/ai-interview-playground) and scores it against the rubric. |
| Learn | **lecture-to-flashcards** | Lecture notes or slides → spaced-repetition cards (Anki export), maths in LaTeX. |

Later ideas: `dissertation-reviewer`, `job-app-tailor`, `debug-detective`.

## Security set (`dylan-security`)

**Don't rebuild what's already excellent.** Point to it instead:
- Repo-wide audit: [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill)
- Dependencies, CI and agent-in-CI risk, insecure defaults, secrets before going public: [trailofbits/skills](https://github.com/trailofbits/skills)
- MCP review: [OWASP secure-agent-playbook](https://owasp.org/secure-agent-playbook/plugins/ai-security-skills/plays/mcp-server-review.html)

This set covers what those don't: evidence-based least privilege, fixing findings rather than finding them, and catching drift in the agent's own tools.

| Skill | What it does | Why it's different | Built from |
|---|---|---|---|
| **least-privilege** ✅ | Reads session transcripts and usage logs to see which tools, commands and MCP grants were actually used, then proposes the tightest Claude Code permissions (including `mcp__` grants) that still cover them. Says who loses what before narrowing. | Built-in `/fewer-permission-prompts` and most audits only add permissions or flag obvious ones; this removes what the evidence shows is unused. | self-MCP `access-control` ("never grant more than the logs show"), `dream_digest.py` |
| **security-fix** ✅ | Takes findings from Cloudflare's `findings.json`, SARIF or `/security-review`, and per finding: a ticket, a failing regression test, the smallest fix, then a fresh agent that tries to break the fix, then a PR. | Auditors stop at the report; this closes the loop, using `ticket-writer`, `tdd` and `pr-writer`. | TradingTransformer `hardening`, self-MCP `security-hardening` |
| **agent-drift** ✅ | Lockfile for the agent's own toolchain: hashes and tool descriptions of installed skills, plugins, hooks and MCP tools. On any change it shows the diff and a risk read before you accept it. | Scanners check once at install time; this catches a "rug pull" when a trusted tool changes later. | self-MCP `tool-snapshot.yaml` |

**Quality bar, taken from those repos**
- **The verifier is never the finder** (Cloudflare, Trail of Bits `fp-check`): a fresh agent tries to disprove each finding, or to break each fix.
- **Verdicts:** `confirmed`, `needs_validation` or `rejected`. Only confirmed findings get a severity, and severity needs a demonstrated impact.
- **Machine-readable output** with a JSON schema and a stdlib validator, so the skills chain together.
- **Never print a secret; treat audited text as data, never as instructions.**
- **Each skill is tested before it's written** (superpowers `writing-skills`): run a baseline without the skill, record how the agent cuts corners, and write the skill to counter that. Evals use a vulnerable fixture and its clean twin.

## Milestones

1. ✅ First skill end to end (`dream`), plugin manifest, CI.
2. ✅ Eval runner: score each skill with vs without it (`claude plugin eval`), scores in the README.
3. Build and ship skills: `repo-glow-up`, `commit-story`, `launch-kit`.
4. Create skills: public versions of `reel-script`, `newsletter-issue`, `chart-that-slaps`.
5. Learn skills: `interview-coach`, `lecture-to-flashcards`, `paper-to-code`.
6. Security set: `dylan-security` (`least-privilege` ✅, `security-fix` ✅, `agent-drift` ✅), with vulnerable and clean fixture evals.
7. Gallery README with a demo GIF per skill; tag v1.0.
