"""Text normalization helpers."""

from __future__ import annotations

import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_unicode(text: str) -> str:
    """Normalize text to NFC while preserving all printable content."""
    if not text:
        return ""
    return unicodedata.normalize("NFC", text)


def collapse_whitespace(text: str, *, keep_newlines: bool = False) -> str:
    """Collapse repeated whitespace; optionally keep line breaks intact."""
    if not text:
        return ""
    cleaned = _CONTROL_RE.sub("", normalize_unicode(text))
    if keep_newlines:
        lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in cleaned.splitlines()]
        return "\n".join(line for line in lines if line)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def clean_cell_text(text: str) -> str:
    """Normalize an extracted table cell value to one readable line."""
    return collapse_whitespace(text)


def fix_hyphenation_join(left: str, right: str) -> str:
    """Join two wrapped lines, respecting a trailing hyphen."""
    left = left.rstrip()
    right = right.lstrip()
    if not left:
        return right
    if not right:
        return left
    if left.endswith("-") and len(left) > 1 and left[-2].isalpha():
        return left[:-1] + right
    return left + " " + right
