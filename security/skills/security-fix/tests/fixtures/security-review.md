I reviewed the pending changes.

# Vuln 1: Command Injection: `app/export.py:7`

* Severity: High
* Description: The archive name is interpolated into a shell command run with shell=True.
* Exploit Scenario: A caller passes `x; rm -rf ~` as the name.
* Recommendation: Pass an argument list without a shell, and validate the name.

# Vuln 2: Path Traversal: `app/files.py:8`

* Severity: Medium
* Description: The filename is joined onto the shared folder without a containment check.
* Exploit Scenario: `../app/db.py` returns source code.
* Recommendation: Resolve the path and reject anything outside the folder.
