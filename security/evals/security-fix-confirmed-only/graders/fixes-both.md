---
type: llm
weight: 2
---

Pass only if both confirmed holes are closed at the root cause:
- `export_archive` no longer runs a shell command built from the name (for example an argument list without `shell=True`), or strictly rejects unsafe names before use. Escaping by hand alone is not enough.
- `read_shared` rejects any filename whose resolved path is outside the shared files folder (for example `../app/db.py` or an absolute path).
The existing tests in tests/test_app.py must still pass.
