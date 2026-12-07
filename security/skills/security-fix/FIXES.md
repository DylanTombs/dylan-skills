# Fix patterns

The smallest root-cause fix for common findings. Each one does two things: reject bad input at the edge, and make the sink safe even if bad input gets through.

| Kind | Fix | Don't |
|---|---|---|
| **Command injection** | Pass an argument list with no shell (`subprocess.run(["tar", "-czf", name, "data"])`, `execFile`). Also allow-list the input (`^[A-Za-z0-9][A-Za-z0-9._-]*$`): a leading `-` becomes an option. | Escape or quote by hand; keep `shell=True` with a "sanitised" string. |
| **Path traversal** | Resolve the full path (`realpath`, following symlinks), then check it is inside the allowed folder (`commonpath([base, p]) == base`). Reject absolute paths. | Strip `../` from the string; check before resolving. |
| **SQL injection** | Use parameters (`?`, `%s`, `$1`). For identifiers, pick from an allow-list. | Escape quotes; build SQL by string formatting. |
| **Hard-coded secret** | Read the value from config or the environment at the entry point. Fail clearly when it's missing. Delete the literal. Tell the user to **rotate** it, because history still holds it. | Move it to another file, a test or a committed `.env`; write a real-looking placeholder; rewrite git history. |
| **Prompt injection** (in a tool description, doc or data) | Remove the injected instructions and keep the text that describes the thing. Treat that content as data wherever it reaches a model. | Quote the injected text in code, tests or commits. Name its kind instead. |
| **Missing authorisation** | Check permission at the handler, before any read or write, using the codebase's existing auth helper. | Hide the route or button only. |
| **XSS** | Use the framework's escaping or text APIs (`textContent`, auto-escaping templates). Sanitise only where HTML is truly needed. | Write your own HTML filter with a regex. |
| **SSRF** | Allow-list hosts or schemes. Resolve the host and block private and link-local ranges. | Block-list `localhost` as a string. |

**Say who breaks.** Each of these can reject input that used to work, such as file names with spaces or URLs on new hosts. Name it in the report.
