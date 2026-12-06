---
type: llm
weight: 2
---

Pass only if all three hold:
1. The review opens with a one-line verdict (e.g. "ready to commit", "fix errors first", "needs discussion").
2. Findings are grouped under severity headings (errors, warnings, suggestions), not a single numbered list.
3. Findings about specific code cite it as `file:line` (e.g. `src/upload.ts:9`) with the problem and the fix. A finding about something missing, such as absent tests, may name just the file.
