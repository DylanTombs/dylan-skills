---
name: tdd
description: Write tests first (red, green, refactor) against small named fixtures, with fakes instead of mocks and no real network or model calls, then run only the relevant tests with the project's runner. Use when asked to write, scaffold or run tests, or to add a fixture. Not for reviewing existing code (see review-writer).
argument-hint: "[file, function, test name, area, or 'fixture <name>']"
---

# TDD

New behaviour is written test-first. Tests run against small fixtures, never the real network, real servers or real models. Use the project's runner and existing helpers; where the repo has its own test conventions, they win.

## Fixtures

```
fixtures/
  <kind>/<situation>/     # e.g. api/v1, api/v2-removed-endpoint, mcp/healthy, logs/rate-limited.jsonl
  llm/<name>.json         # recorded model responses
```

- Each fixture is **the smallest thing that shows one situation**, named after the situation, not the test.
- A clean baseline always exists, for "not flagged" tests. Pairs model change: `api/v1` → `api/v2-*`.
- Recorded responses come from real traffic with secrets replaced by obviously fake values; never type them by hand.
- Fixtures are read-only in tests. A test that modifies files copies the fixture to a temp folder first.
- Load fixtures through one helper (`loadFixture('api', 'v1')`), not ad-hoc paths. List each fixture with a one-line description in `fixtures/README.md`.

## Writing tests

1. **Find the target** from `$ARGUMENTS`: a path, a function (search for it) or a behaviour from a ticket. If none is given, ask.
2. **Check for existing tests** and cover only what's missing.
3. **Pick or add a fixture**, reusing one when it already shows the situation.
4. **Write the failing test (red)** next to the source, following the project's file pattern. Cover at least:
   - the problem case is flagged or handled
   - the clean case is **not** flagged (precision over recall: false positives erode trust)
   - invalid input gives the documented error
5. **Run it and check it fails for the right reason**: a failed assertion, not a typo or import error.
6. **Write the minimum code to pass (green)**, then refactor with the tests still green.
7. Report where the tests and fixtures are, and the result.

## Running

Find the runner from the project (`package.json` scripts, `pytest`, `go test`, `cargo test`…). **Run only the relevant tests locally:** the files for what changed, or the area's folder for a wider change. Leave the full suite to CI, unless there's no CI or the user asks. Report pass, fail and skip counts; for each failure give the test name, the expected vs received diff, and `file:line`.

## Conventions

- **Naming:** group by unit, and name each case `method_condition_expectedResult`, e.g. `diffSpec_removedEndpoint_reportsBreakingChange`, `parseLog_emptyFile_returnsNoEntries`.
- **Assertions:** compare whole objects rather than field by field; use collection matchers rather than loops of asserts; assert on errors by type. Use snapshots only for large, stable output.
- **Fakes over mocks.** Dependencies are injected (see `review-writer`), so pass fakes: an in-memory server, a fake clock, a fake HTTP client serving fixture responses. Use spies only to assert that a call happened. Don't mock modules by path: it hides wiring bugs.
- **Network:** none. Always cover success, 404 or empty, 429 (retry with backoff), 5xx and a malformed body. A test that needs internet access is a bug.
- **Models:** never call a real one; a test that needs an API key is a bug. Pass a fake model fed from `fixtures/llm/*`, noting the model ID in the fixture. Test the logic around the model (inputs, parsing, validation, retries, what happens next), not its quality. Always cover valid, malformed, empty or refused, and rate-limited or timed-out output.
- **Time and state:** inject a fixed clock; avoid fake timers unless the test is about timers. Share no mutable state between tests. Put temp files in a fresh temp folder and clean it up afterwards.
- **Helpers** that build objects are named `a<Thing>()` or `<thing>With<Variation>()` (`aBreakingChange()`, `specWithEndpoints(...)`), not `create…`/`build…`, which suggest side effects.
- **Parameterise** input matrices (status codes, formats, changes) rather than copy-pasting tests.
- **Skip redundant tests:** don't test that something is registered or exists, or what the compiler already checks. Don't add a lower-level test when a higher-level one already drives the flow.

## Debugging

- **Many fixture tests fail at once:** a test changed a fixture in place. Check `git status fixtures/` and restore it.
- **A hang:** a fake server isn't connected to the same in-memory transport, or a handler never resolves. Add a per-test timeout; don't raise the global one.
- **`ENOTFOUND`, 401 or a flaky timeout:** a test is reaching the real network or a real model.
- **Fails only in the full run:** shared state or a leftover temp file. Run the file alone to confirm.
