#!/usr/bin/env python3
"""Check every skills/<name>/SKILL.md against the Agent Skills format.

Rules: YAML frontmatter with `name` and `description`; name is lowercase
letters, digits and hyphens (max 64) and matches its folder; description is
non-empty, at most 1024 chars, with no XML tags. Stdlib only.

Usage: validate_skills.py [SKILLS_DIR ...]    # default: skills dev/skills; exits 1 on any problem
"""
import re
import sys
from pathlib import Path

MAX_NAME = 64
DEFAULT_DIRS = ("skills", "dev/skills", "security/skills")
MAX_DESCRIPTION = 1024
_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"\A---\n(.*?)\n---\n", re.S)
_UNSAFE_PLAIN = re.compile(r": | #|:$")


def frontmatter(text: str) -> dict | None:
    """Top-level `key: value` pairs of the frontmatter block, or None if absent."""
    match = _BLOCK.match(text)
    if not match:
        return None
    pairs = (line.split(":", 1) for line in match.group(1).splitlines() if ":" in line and not line[0].isspace())
    return {key.strip(): value.strip() for key, value in pairs}


def check_name(name: str, folder: str) -> list[str]:
    if not name:
        return ["missing name"]
    errors = []
    if len(name) > MAX_NAME or not _NAME.match(name):
        errors.append(f"bad name '{name}': lowercase letters, digits and hyphens, max {MAX_NAME}")
    if name != folder:
        errors.append(f"name '{name}' does not match folder '{folder}'")
    return errors


def unquote(value: str) -> tuple[str, bool]:
    """The value without surrounding quotes, and whether it was quoted."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1], True
    return value, False


def check_description(raw: str) -> list[str]:
    desc, quoted = unquote(raw)
    if not desc:
        return ["missing description"]
    errors = []
    if not quoted and _UNSAFE_PLAIN.search(desc):
        errors.append("description has ': ' or ' #', which strict YAML parsers reject; reword or quote it")
    if len(desc) > MAX_DESCRIPTION:
        errors.append(f"description too long ({len(desc)} > {MAX_DESCRIPTION})")
    if _TAG.search(desc):
        errors.append("description contains XML tags")
    return errors


def check_skill(path: Path) -> list[str]:
    meta = frontmatter(path.read_text())
    if meta is None:
        return ["no frontmatter block (--- name/description ---)"]
    return check_name(meta.get("name", ""), path.parent.name) + check_description(meta.get("description", ""))


def check_all(skills_dir: Path) -> dict[str, list[str]]:
    results = {p.parent.name: check_skill(p) for p in sorted(skills_dir.glob("*/SKILL.md"))}
    return {name: errs for name, errs in results.items() if errs}


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(__file__).resolve().parents[1]
    dirs = [Path(a) for a in args] or [root / d for d in DEFAULT_DIRS]
    missing = [d for d in dirs if not d.is_dir()]
    if missing:
        print(f"error: not a folder: {', '.join(map(str, missing))}", file=sys.stderr)
        return 2
    problems = {f"{d.name}/{name}": errs for d in dirs for name, errs in check_all(d).items()}
    for name, errors in problems.items():
        for error in errors:
            print(f"{name}: {error}", file=sys.stderr)
    count = sum(len(list(d.glob("*/SKILL.md"))) for d in dirs)
    print(f"{count} skill(s) checked, {len(problems)} with problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
