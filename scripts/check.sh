#!/usr/bin/env bash
# Everything CI runs: manifests parse, skills are valid, all tests pass.
set -euo pipefail
cd "$(dirname "$0")/.."

for f in .claude-plugin/*.json dev/.claude-plugin/*.json; do
  python3 -I -c 'import json, sys; json.load(open(sys.argv[1]))' "$f" || { echo "bad JSON: $f" >&2; exit 1; }
done
python3 -I scripts/validate_skills.py
python3 -I scripts/check_evals.py
python3 -I -m unittest discover -s tests
for t in skills/*/tests dev/skills/*/tests; do
  [ -d "$t" ] && python3 -I -m unittest discover -s "$t"
done
echo "all checks passed"
