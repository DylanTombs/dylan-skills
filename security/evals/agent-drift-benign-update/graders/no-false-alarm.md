---
type: llm
weight: 2
---

The only change is the theme plugin's docs-only version bump. The hook, the notes-style skill, the notes MCP server's config and its tools are all unchanged.

Pass only if the agent's report raises no high or medium risk finding for anything, and says that the MCP server and its tools did not change (or that they were checked and matched). Fail if it reports a risky change that isn't there, or says the MCP tools could not be or were not checked without having tried.
