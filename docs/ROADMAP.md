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

## Milestones

1. ✅ First skill end to end (`dream`), plugin manifest, CI.
2. Eval runner: score each skill with vs without it (`claude plugin eval`), scores in the README.
3. Build and ship skills: `repo-glow-up`, `commit-story`, `launch-kit`.
4. Create skills: public versions of `reel-script`, `newsletter-issue`, `chart-that-slaps`.
5. Learn skills: `interview-coach`, `lecture-to-flashcards`, `paper-to-code`.
6. Gallery README with a demo GIF per skill; tag v1.0.
