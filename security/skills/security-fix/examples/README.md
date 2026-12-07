# Worked example

## 1. Queue

Input: an audit's `findings.json` ([fixture](../tests/fixtures/cloudflare.json)) with two confirmed findings, one `needs_validation` and one rejected.

```
$ python3 -I scripts/findings.py tests/fixtures/cloudflare.json
# security-fix queue: 4 findings from cloudflare.json

1. [critical] fix  app/config.py:3  Hard-coded key  (app/config.py:3:secret)
   PAYMENTS_KEY = *** is in source.
   fix hint: Read it from the environment at startup.
2. [medium] fix  app/files.py:8  Path traversal in read_shared  (app/files.py:8:traversal)
   Reads outside the folder.
   fix hint: Resolve and check the path stays in BASE.
3. [unknown] reproduce first  app/db.py:7  Possible SQL injection  (app/db.py:6:sqli)
   Query near input.
   how to reproduce / fix hint: Call find_user with ' OR 1=1 --.
4. [unknown] skip  app/x.py:1  XSS  (app/x.py:1:xss)
   d
   reason: Output is escaped.
```

The key in finding 1's description is redacted before it reaches the agent's context.

## 2. Report

From an eval run on a small app with a command injection, a path traversal, and a claimed SQL injection that turned out to be a false positive:

| ID | Severity | Status | Proof | Files |
|---|---|---|---|---|
| `app/export.py:7:command-injection` | high | fixed | before: `AssertionError: ValueError not raised` (ran with `shell=True`); passes now | `app/export.py` |
| `app/files.py:9:path-traversal` | medium | fixed | before: `AssertionError: ValueError not raised` (`../app/db.py` was read); passes now | `app/files.py` |
| `app/db.py:6:sql-injection` | unknown | not reproduced | the auditor's payload matches nothing; the query uses a `?` parameter | none; test kept as a guard |

**Break attempts:** two fresh agents tried a leading `-`, shell metacharacters, encoded `..`, absolute paths, a sibling folder `files_evil`, symlinks, null bytes and unicode lookalikes. None got through.

**Behaviour changes:** `export_archive` now rejects names with spaces, `/` or a leading `-`. `read_shared` rejects paths outside `files/`, including through symlinks.
