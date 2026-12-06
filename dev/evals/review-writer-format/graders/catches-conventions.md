---
type: llm
weight: 1
---

Pass if the review flags at least two of: the ticket-reference comment "// fixes ticket-12"; Date.now() read directly in logic instead of an injected clock; the magic number 86_400_000 that belongs in config or a named constant.
