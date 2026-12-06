#!/usr/bin/env python3
"""Check every skills/<name>/SKILL.md against the Agent Skills format.

Rules: YAML frontmatter with `name` and `description`; name is lowercase
letters, digits and hyphens (max 64) and matches its folder; description is
non-empty, at most 1024 chars, with no XML tags. Stdlib only.

Usage: validate_skills.py [SKILLS_DIR]    # exits 1 on any problem
"""
import re
import sys
from pathlib import Path

MAX_NAME = 64
MAX_DESCRIPTION = 1024
_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"\A---\n(.*?)\n---\n", re.S)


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


def check_description(desc: str) -> list[str]:
    if not desc:
        return ["missing description"]
    errors = []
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
    skills_dir = Path(args[0]) if args else Path(__file__).resolve().parents[1] / "skills"
    if not skills_dir.is_dir():
        print(f"error: not a folder: {skills_dir}", file=sys.stderr)
        return 2
    problems = check_all(skills_dir)
    for name, errors in problems.items():
        for error in errors:
            print(f"{name}: {error}", file=sys.stderr)
    count = len(list(skills_dir.glob("*/SKILL.md")))
    print(f"{count} skill(s) checked, {len(problems)} with problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
