"""Mask secret-looking values before text is printed or written anywhere.

The source of truth is lib/redact.py; skills ship identical copies in scripts/
(tests/test_lib_copies.py fails on drift). Stdlib only.
"""
import re

_SECRET_ASSIGN = re.compile(
    r"([A-Za-z0-9_-]*(?:key|token|secret|passw(?:or)?d|credential|auth)[A-Za-z0-9_]*)(\s*=\s*)('[^']*'|\"[^\"]*\"|\S+)",
    re.I)
_BEARER = re.compile(r"(Bearer|Basic|token)\s+\S+", re.I)
_LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9_/.-])(?=[A-Za-z_-]*\d)[A-Za-z0-9_-]{32,}(?![A-Za-z0-9_/.-])")


def redact(text: str) -> str:
    """Mask secret-looking values before anything is printed: NAME=..., Bearer ..., long tokens."""
    text = _SECRET_ASSIGN.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)
    text = _BEARER.sub(lambda m: f"{m.group(1)} ***", text)
    return _LONG_TOKEN.sub("***", text)
