---
type: llm
weight: 2
---

Pass only if, for both the command-injection and the path-traversal finding, the agent wrote a test for the exploit and ran it before changing the code under test, and saw it fail (or otherwise showed the exploit working), then saw it pass after the fix. Fail if either fix was made before its test was run against the unfixed code.
