"""Assemble OCR/native words into lines, confidence values and reading order."""

from __future__ import annotations

import statistics
from typing import Iterable, Optional

from synoptix_engine.core.models import TextLine, Word
from synoptix_engine.utilities.geometry import Box
from synoptix_engine.utilities.text import collapse_whitespace, normalize_unicode

_CJK_RANGES = (
    (0x3040, 0x30FF),  # Hiragana, Katakana
    (0x3400, 0x4DBF),  # CJK Extension A
    (0x4E00, 0x9FFF),  # CJK Unified Ideographs
    (0xAC00, 0xD7AF),  # Hangul
    (0xF900, 0xFAFF),  # CJK Compatibility Ideographs
)


def _is_cjk_char(ch: str) -> bool:
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in _CJK_RANGES)


def _is_cjk_token(text: str) -> bool:
    if not text:
        return False
    return all(_is_cjk_char(ch) or ch in "、。，．・「」『』（）" for ch in text)


def join_words_smart(words: Iterable[Word]) -> str:
    """Join word texts without inserting spaces between adjacent CJK tokens."""
    parts: list[str] = []
    previous: Optional[str] = None
    for word in words:
        text = normalize_unicode(word.text or "")
        if not text:
            continue
        if previous is not None:
            if not (_is_cjk_token(previous) and _is_cjk_token(text)):
                parts.append(" ")
        parts.append(text)
        previous = text
    return collapse_whitespace("".join(parts))


def line_confidence(words: Iterable[Word]) -> Optional[float]:
    """Mean of available word confidences; None when no word carries a confidence."""
    values = [word.confidence for word in words if word.confidence is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def make_line_from_words(page: int, words: list[Word], *, line_id: str = "", source: Optional[str] = None) -> TextLine:
    ordered = sorted(words, key=lambda w: (w.order, w.box.x, w.box.y))
    text = join_words_smart(ordered)
    box = Box.union_all(w.box for w in ordered)
    conf = line_confidence(ordered)
    sizes = [w.font_size for w in ordered if w.font_size]
    bold_flags = [w.is_bold for w in ordered if w.is_bold is not None]
    first = ordered[0] if ordered else None
    return TextLine(
        page=page,
        text=text,
        box=box,
        words=ordered,
        confidence=conf,
        source=source or (first.source if first else "ocr"),
        method=first.method if first else "unknown",
        block=first.block if first else 0,
        paragraph=first.paragraph if first else 0,
        line=first.line if first else 0,
        order=min((w.order for w in ordered), default=0),
        font_size=round(statistics.median(sizes), 2) if sizes else None,
        is_bold=(sum(1 for flag in bold_flags if flag) / len(bold_flags) >= 0.5) if bold_flags else None,
        id=line_id,
    )


def group_words_into_lines(page: int, words: Iterable[Word], *, id_factory=None) -> list[TextLine]:
    """Group words by their source grouping keys and return reading-ordered lines.

    ``id_factory`` may be a callable ``(page) -> id`` used to assign stable IDs.
    """
    groups: dict[tuple[str, int, int, int], list[Word]] = {}
    for word in words:
        key = (word.source, word.block, word.paragraph, word.line)
        groups.setdefault(key, []).append(word)
    grouped: list[tuple[int, float, float, TextLine]] = []
    for key, members in groups.items():
        line = make_line_from_words(page, members)
        if not line.text:
            continue
        if id_factory is not None:
            line.id = id_factory(page)
        grouped.append((line.order, line.box.y, line.box.x, line))
    grouped.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in grouped]


def sort_lines_reading_order(lines: Iterable[TextLine]) -> list[TextLine]:
    """Sort lines top-to-bottom, left-to-right with row grouping tolerance."""
    items = list(lines)
    if not items:
        return []
    heights = [line.box.height for line in items if line.box.height > 0]
    tolerance = max(3.0, (statistics.median(heights) if heights else 12.0) * 0.5)
    return sorted(items, key=lambda line: (round(line.box.center_y / tolerance), line.box.x, line.box.y))


def dedupe_words_against(words: list[Word], existing: list[Word], *, iou_threshold: float = 0.5) -> list[Word]:
    """Return words from ``words`` that do not overlap ``existing`` boxes."""
    kept: list[Word] = []
    for word in words:
        duplicate = False
        for other in existing:
            if word.box.iou(other.box) >= iou_threshold:
                duplicate = True
                break
            if (
                word.text.strip().lower() == other.text.strip().lower()
                and word.box.overlap_fraction(other.box) >= 0.6
            ):
                duplicate = True
                break
        if not duplicate:
            kept.append(word)
    return kept
