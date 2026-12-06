# dylan-skills

> My own set of agent skills: packaged expertise that turns a general AI agent into *my* agent.

**Status:** first skill shipped (`dream`). This doc is the overview and roadmap.

## What a skill is

A skill is a folder with a `SKILL.md` file: YAML frontmatter (a `name` and a `description` saying when to use
it) followed by instructions, plus optional scripts, templates and reference files. The agent only reads a
skill's description up front and loads the rest when a task matches. That means you can install dozens of
skills without bloating the agent's context. Claude Code, the Claude apps and the API all support them, and
the format is an open standard other agents are adopting.

```
skills/
  repo-glow-up/
    SKILL.md            # when to use + the procedure
    templates/          # README skeleton, badge row, CI workflow
    scripts/            # e.g. make_gif.sh
  ...
```

## Why my own set

Anyone can download skills. A curated set that encodes **how I work** is a portfolio piece: it shows taste,
process, and that I understand how agents actually use context. It's also very demo-able: before/after clips
of the same prompt with and without a skill are some of the most shareable AI content around.

## The set (v1)

Grouped the way I'd present them:

### Maintain
| Skill | What it does |
|---|---|
| **[dream](skills/dream/SKILL.md)** | Between-sessions memory consolidation: re-reads what I actually typed in past Claude Code transcripts, then corrects, captures, merges, prunes and reconciles memories, `CLAUDE.md`s, rules and skills. Shows a plan before changing anything. |

### Build
| Skill | What it does |
|---|---|
| **repo-glow-up** | Turns a working repo into a showcase repo: hero image or GIF, badges, a mermaid architecture diagram, a quick start, CI, licence and credits. The procedure I followed on my own repos, written down. |
| **tdd-loop** | Strict red → green → refactor: writes the failing test, runs it, implements, and refuses to mark work done without a passing run and coverage. |
| **paper-to-code** | Reads an ML or maths paper and produces a minimal faithful implementation, with equations mapped to functions and tests on toy cases. |

### Ship
| Skill | What it does |
|---|---|
| **commit-story** | Turns a branch's diff into clean conventional commits, a PR description and a changelog entry. |
| **launch-kit** | From a repo, drafts the launch: a LinkedIn post, an X thread, a reel script with a hook in the first 2 s, and a shot list for the demo. |

### Create
| Skill | What it does |
|---|---|
| **reel-script** | My short-form format: hook, setup, payoff and CTA, in my spoken voice, with on-screen text cues and timing. A public version of the one I already use. |
| **newsletter-issue** | My weekly AI/tech newsletter template: sections, word budgets, a tip slot, subject-line rules. |
| **chart-that-slaps** | Makes data look good: picks the right chart form, a colour-blind-safe palette and clean labels, then renders a PNG ready to post. |

### Learn
| Skill | What it does |
|---|---|
| **interview-coach** | Runs a timed scenario from [ai-interview-playground](https://github.com/DylanTombs/ai-interview-playground), stays quiet while I work, then scores me against the rubric. |
| **lecture-to-flashcards** | Lecture notes or slides become spaced-repetition cards (Anki export), with maths in LaTeX. |

v2 ideas: `dissertation-reviewer` (argues with my chapters), `job-app-tailor` (CV and cover letter from a job
spec, in my writing style), `debug-detective` (a hypothesis-driven debugging log).

## Quality bar: every skill ships with

1. **A tight description.** It's the only part the agent sees before choosing a skill, so it must say exactly
   when to use the skill and when not to.
2. **Examples:** a real input → output pair in `examples/`.
3. **An eval:** 5–10 test prompts with pass criteria, run with and without the skill. A skill that doesn't
   beat the baseline doesn't ship. The README shows the scores.
4. **A demo clip:** a 15-second before/after recording.

## Repo layout

```
dylan-skills/
  skills/<name>/SKILL.md (+ templates/, scripts/, examples/)
  evals/<name>/cases.yaml           # prompts + pass criteria
  evals/run.py                      # runs each case with and without the skill, scores, writes results.md
  docs/demos/                       # GIFs for the README
  .claude-plugin/                   # so others can install the whole set as a Claude Code plugin
  README.md                         # gallery: one card per skill with its demo GIF and eval score
```

## Install (target)

```bash
# Claude Code: add the repo as a plugin marketplace, then install the set
/plugin marketplace add DylanTombs/dylan-skills
/plugin install dylan-skills

# or copy a single skill
cp -r skills/repo-glow-up ~/.claude/skills/
```

## Milestones

0. **First skill:** `dream`, with its script and tests. ✅
1. **Scaffold:** repo layout, the plugin manifest, one skill end to end (`repo-glow-up`) with an example and an eval.
2. **Eval runner:** `evals/run.py` scores with vs without the skill and writes a results table.
3. **Build and ship skills:** `tdd-loop`, `commit-story`, `launch-kit`.
4. **Create skills:** `reel-script`, `newsletter-issue`, `chart-that-slaps` (public versions of my own).
5. **Learn skills:** `interview-coach`, `lecture-to-flashcards`, `paper-to-code`.
6. **Gallery README:** a card per skill with its GIF and score; tag a v1.0 release.
7. **Launch:** use `launch-kit` on this repo itself.

## Showcase plan

- **A gallery README** that reads like a product page, not a file list.
- **"Before/after" reels:** the same prompt in two terminals, one without the skill and one with it.
- **"My agent setup" post:** the stack, the skills, and why each exists. That's the post people bookmark.
- **Eval scores in public:** "repo-glow-up passes 9/10 vs 3/10 without it" is more convincing than any
  adjective.

## Open questions

- Which personal skills go public as-is, and which get a generic version (my writing style is personal)?
- One plugin for the whole set, or one per group (build / ship / create / learn)?
