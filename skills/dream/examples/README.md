# Example: one dream on a small session

Input: [`tests/fixtures/session.jsonl`](../tests/fixtures/session.jsonl), a 6-record Claude Code transcript (harness noise, a tool result and three typed messages).

## Step 1: the digest

`python3 -I scripts/dream_digest.py --dir tests/fixtures --context 80` prints only what the user typed, each message with the end of the reply it answered:

```
## session session  (2026-11-30)
  [11-30 09:00] USER: add a retry to the upload step
  [claude, before] …Added 3 retries with a 2s backoff, and saved a memory: always use 3 retries.
  [11-30 09:05] USER: that's only for uploads, don't make it a general rule
  [claude, before] …Got it, scoped the memory to the upload step.
  [12-02 14:00] USER: from now on run the linter before every commit
```

The system reminder and the `pytest` output are gone: they are not the user's words.

## Step 4: the plan it shows before changing anything

Written by hand to show the format; the real plan depends on the project's memory and rule files.

- **Corrected:** memory "always use 3 retries" → "upload step: 3 retries, 2 s backoff". *Evidence: 11-30 09:05, "that's only for uploads, don't make it a general rule".*
- **Captured:** "Run the linter before every commit" added to `CLAUDE.md`. *Evidence: 12-02 14:00, "from now on…".*
- **Needs your call:** none.
