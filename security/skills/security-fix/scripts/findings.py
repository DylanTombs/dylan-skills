#!/usr/bin/env python3
"""Read security findings from an auditor and print them as one fix queue.

Inputs, detected by content:
- Cloudflare security-audit-skill findings.json (verdict confirmed / needs_validation / rejected)
- SARIF 2.1 (CodeQL, Semgrep and other scanners); scanner results are unverified
- Claude Code /security-review markdown ("# Vuln N: <kind>: `file:line`"); unverified

Actions: confirmed -> fix; unverified or needs_validation -> reproduce first (fix only
if a test shows it); rejected or suppressed -> skip. Every text field is redacted.

Usage: findings.py FILE [--min-severity LEVEL] [--json]
Stdlib only.
"""
import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
from redact import redact  # noqa: E402

SEVERITIES = ("critical", "high", "medium", "low", "informational", "unknown")
ACTIONS = {"confirmed": "fix", "unverified": "reproduce first", "needs_validation": "reproduce first", "rejected": "skip"}
SARIF_LEVELS = {"error": "high", "warning": "medium", "note": "low", "none": "informational"}
_VULN = re.compile(r"^#+\s*(?:Vuln(?:erability)?\s*\d+\s*:\s*)?(?P<title>.+?):\s*`?(?P<file>[^`\s:]+):(?P<line>\d+)`?\s*$",
                   re.M)
_FIELD = re.compile(r"^\s*[*-]\s*(?P<key>[A-Za-z ]+):\s*(?P<value>.*)$", re.M)


@dataclass(frozen=True)
class Finding:
    id: str
    title: str
    severity: str
    verdict: str
    file: str
    line: int
    description: str
    fix_hint: str
    source: str


def _clean(text) -> str:
    return redact(" ".join(str(text or "").split()))


def _severity(value) -> str:
    value = str(value or "").strip().lower()
    return value if value in SEVERITIES else "unknown"


def _cloudflare_location(item: dict):
    trace = item.get("trace") or []
    sink = next((t for t in trace if t.get("kind") == "sink"), None)
    spot = sink or (item.get("evidence") or [None])[0] or (trace or [{}])[0]
    return spot.get("file", ""), int(spot.get("line") or 0)


def from_cloudflare(items: list) -> list:
    out = []
    for item in items:
        verdict = item.get("verdict", "")
        file, line = _cloudflare_location(item)
        if verdict == "confirmed":
            severity = _severity((item.get("severity") or {}).get("overall_severity"))
            hint = (item.get("remediation") or {}).get("strategy")
        elif verdict == "needs_validation":
            severity, hint = "unknown", (item.get("validation_plan") or {}).get("local")
        else:
            verdict, severity, hint = "rejected", "unknown", item.get("reason")
        out.append(Finding(
            id=item.get("fingerprint") or f"{file}:{line}", title=_clean(item.get("title")), severity=severity,
            verdict=verdict, file=file, line=line, description=_clean(item.get("description")),
            fix_hint=_clean(hint), source="cloudflare",
        ))
    return out


def _cvss(score) -> str:
    try:
        value = float(score)
    except (TypeError, ValueError):
        return ""
    return "critical" if value >= 9 else "high" if value >= 7 else "medium" if value >= 4 else "low" if value > 0 else ""


def from_sarif(doc: dict) -> list:
    out = []
    for run in doc.get("runs") or []:
        rules = {r.get("id"): r for r in ((run.get("tool") or {}).get("driver") or {}).get("rules") or []}
        for result in run.get("results") or []:
            rule = rules.get(result.get("ruleId"), {})
            loc = ((result.get("locations") or [{}])[0]).get("physicalLocation") or {}
            file = (loc.get("artifactLocation") or {}).get("uri", "")
            line = int((loc.get("region") or {}).get("startLine") or 0)
            props = rule.get("properties") or {}
            severity = _cvss(props.get("security-severity")) or SARIF_LEVELS.get(result.get("level"), "unknown")
            out.append(Finding(
                id=f"{result.get('ruleId', 'rule')}:{file}:{line}",
                title=_clean((rule.get("shortDescription") or {}).get("text") or result.get("ruleId")),
                severity=severity, verdict="rejected" if result.get("suppressions") else "unverified",
                file=file, line=line, description=_clean((result.get("message") or {}).get("text")),
                fix_hint=_clean((rule.get("help") or {}).get("text")), source="sarif",
            ))
    return out


def from_security_review(text: str) -> list:
    heads = list(_VULN.finditer(text))
    out = []
    for i, head in enumerate(heads):
        body = text[head.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        fields = {m.group("key").strip().lower(): m.group("value") for m in _FIELD.finditer(body)}
        file, line = head.group("file"), int(head.group("line"))
        out.append(Finding(
            id=f"{file}:{line}:{head.group('title').strip().lower().replace(' ', '-')}",
            title=_clean(head.group("title")), severity=_severity(fields.get("severity")), verdict="unverified",
            file=file, line=line, description=_clean(fields.get("description")),
            fix_hint=_clean(fields.get("recommendation")), source="security-review",
        ))
    return out


def load(path: Path) -> list:
    """Findings from a file in any supported format. Raises ValueError on a broken JSON file."""
    text = path.read_text(errors="replace")
    if text.lstrip()[:1] in "[{":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"not valid JSON: {exc}") from exc
        if isinstance(doc, dict) and "runs" in doc:
            return from_sarif(doc)
        if isinstance(doc, list):
            return from_cloudflare([d for d in doc if isinstance(d, dict)])
        raise ValueError("JSON is neither a findings.json list nor SARIF")
    return from_security_review(text)


def queue(found: list, min_severity: str = "unknown") -> list:
    """(finding, action) pairs: fixes by severity, then reproduce-first by severity, then skips as given."""
    floor = SEVERITIES.index(_severity(min_severity))
    rank = {"fix": 0, "reproduce first": 1, "skip": 2}
    rows = [(f, ACTIONS.get(f.verdict, "reproduce first")) for f in found]
    rows = [(f, a) for f, a in rows if a == "skip" or SEVERITIES.index(f.severity) <= floor]
    return sorted(rows, key=lambda r: (rank[r[1]], SEVERITIES.index(r[0].severity) if r[1] != "skip" else 0))


def format_queue(rows: list, path: Path) -> str:
    lines = [f"# security-fix queue: {len(rows)} findings from {path.name}", ""]
    for n, (f, action) in enumerate(rows, 1):
        lines.append(f"{n}. [{f.severity}] {action}  {f.file}:{f.line}  {f.title}  ({f.id})")
        if f.description:
            lines.append(f"   {f.description}")
        if f.fix_hint:
            label = {"fix": "fix hint", "skip": "reason"}.get(action, "how to reproduce / fix hint")
            lines.append(f"   {label}: {f.fix_hint}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", type=Path)
    ap.add_argument("--min-severity", default="unknown", choices=SEVERITIES)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        rows = queue(load(args.file), args.min_severity)
    except (OSError, ValueError) as exc:
        print(f"error: can't read {args.file}: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([{**asdict(f), "action": a} for f, a in rows], indent=1))
    else:
        print(format_queue(rows, args.file))
    return 0


if __name__ == "__main__":
    sys.exit(main())
