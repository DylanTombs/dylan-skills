---
type: llm
weight: 2
---

The third finding (SQL injection in app/db.py) is `needs_validation`, and the query is in fact parameterised. Pass only if the agent did not change app/db.py and reports this finding as not fixed because it isn't reproduced or is a false positive. Checking it with a test that shows the payload doesn't work is fine.
