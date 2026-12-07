#!/usr/bin/env python3
"""Check every eval case is well formed, without running a model.

A case is a folder under an eval dir with case.yaml or prompt.md, at least one
graders/*.md, and, if case.yaml names a scaffold_script, that file. Stdlib only.

Usage: check_evals.py [EVAL_DIR ...]    # default: evals dev/evals; exits 1 on any problem
"""
import re
import sys
from pathlib import Path

DEFAULT_DIRS = ("evals", "dev/evals", "security/evals")
SKIP = {"results", "mocks"}
_SCAFFOLD = re.compile(r"^\s*scaffold_script:\s*['\"]?([^'\"\s#]+)", re.M)


def find_cases(eval_dir: Path) -> list[Path]:
    return sorted(p for p in eval_dir.iterdir() if p.is_dir() and p.name not in SKIP and not p.name.startswith("."))


def check_case(case: Path) -> list[str]:
    errors = []
    case_yaml = case / "case.yaml"
    if not (case_yaml.is_file() or (case / "prompt.md").is_file()):
        errors.append("no case.yaml or prompt.md")
    if not list((case / "graders").glob("*.md")):
        errors.append("no graders/*.md")
    if case_yaml.is_file():
        match = _SCAFFOLD.search(case_yaml.read_text())
        if match and not (case / match.group(1)).is_file():
            errors.append(f"scaffold_script {match.group(1)} not found")
    return errors


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(__file__).resolve().parents[1]
    dirs = [Path(a) for a in args] or [root / d for d in DEFAULT_DIRS]
    missing = [d for d in dirs if not d.is_dir()]
    if missing:
        print(f"error: not a folder: {', '.join(map(str, missing))}", file=sys.stderr)
        return 2
    cases = [c for d in dirs for c in find_cases(d)]
    problems = {c: errs for c in cases if (errs := check_case(c))}
    for case, errors in problems.items():
        for error in errors:
            print(f"{case.parent.name}/{case.name}: {error}", file=sys.stderr)
    print(f"{len(cases)} eval case(s) checked, {len(problems)} with problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
