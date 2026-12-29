"""Strict numeric parsing for extracted values and chart tick labels.

Rules (documented in the engine README):

* Only strings that unambiguously represent a number are converted. Anything else
  returns ``None`` — missing values are never invented.
* Surrounding currency symbols/codes, percent signs and common unit suffixes are
  stripped before parsing the magnitude. ``12.5%`` normalizes to ``12.5`` (the
  numeric magnitude as written) with ``kind="percent"``.
* Parentheses denote a negative value: ``(1,234.50)`` -> ``-1234.5``.
* Unicode minus signs are accepted.
* When both ``,`` and ``.`` appear, the last occurring separator is the decimal
  separator and the other is a thousands separator.
* A single comma followed by exactly three digits (``1,250``) is treated as a
  thousands separator; a comma followed by one or two digits (``12,50``) is a
  decimal comma. A single dot is always treated as a decimal point.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

_UNICODE_MINUS = str.maketrans({"\u2212": "-", "\u2013": "-", "\u2014": "-", "\ufe63": "-", "\uff0d": "-"})

_CURRENCY_SYMBOLS = "$€£¥₹₽₩₪₫฿₺₴₦₱₡₲₵₸"
_CURRENCY_CODES = (
    "USD",
    "EUR",
    "GBP",
    "JPY",
    "INR",
    "CAD",
    "AUD",
    "CHF",
    "CNY",
    "RMB",
    "SEK",
    "NOK",
    "DKK",
    "NZD",
    "SGD",
    "HKD",
    "KRW",
    "BRL",
    "MXN",
    "ZAR",
    "RUB",
    "TRY",
    "PLN",
    "CZK",
    "AED",
    "SAR",
)
_ALLOWED_PREFIXES = ("US$", "CA$", "AU$", "NZ$", "HK$", "S$", "R$", "Rs.", "Rs", "CHF", "kr", "zl", "Kč")

_CORE_NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$")
_GROUPED_RE = re.compile(r"^\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?$")


@dataclass(frozen=True)
class ParsedNumber:
    value: float
    kind: str = "number"  # number | percent | currency
    currency: Optional[str] = None
    raw: str = ""

    def as_dict(self) -> dict[str, object]:
        return {"value": self.value, "kind": self.kind, "currency": self.currency}


def _strip_affixes(text: str) -> tuple[str, str, Optional[str]]:
    """Strip currency symbols/codes and percentages; return (core, kind, currency)."""
    raw = text.strip().translate(_UNICODE_MINUS)
    if not raw:
        return "", "number", None

    kind = "number"
    currency: Optional[str] = None
    working = raw

    # Parentheses (accounting negative) — strip outer parens and remember sign.
    negative_parens = False
    if working.startswith("(") and working.endswith(")"):
        negative_parens = True
        working = working[1:-1].strip()

    # Percent sign anywhere at the edges.
    if working.endswith("%") or working.startswith("%"):
        kind = "percent"
        working = working.replace("%", "", 1).strip()

    # Currency symbols/codes at either edge.
    changed = True
    while changed:
        changed = False
        for prefix in _ALLOWED_PREFIXES:
            if working.startswith(prefix) and len(working) > len(prefix):
                currency = prefix
                working = working[len(prefix) :].strip()
                changed = True
        for code in _CURRENCY_CODES:
            if working.upper().startswith(code) and len(working) > len(code):
                currency = code
                working = working[len(code) :].strip()
                changed = True
            if working.upper().endswith(code) and len(working) > len(code):
                currency = code
                working = working[: -len(code)].strip()
                changed = True
        if working[:1] in _CURRENCY_SYMBOLS:
            currency = working[0]
            working = working[1:].strip()
            changed = True
        if working[-1:] in _CURRENCY_SYMBOLS:
            currency = working[-1]
            working = working[:-1].strip()
            changed = True

    if kind == "percent" or currency:
        kind = kind if kind == "percent" else "currency"

    if negative_parens:
        if working.startswith("-"):
            working = working[1:].strip()
        elif not working.startswith("+"):
            working = "-" + working

    return working, kind, currency


def _normalize_separators(core: str) -> Optional[str]:
    """Convert localized thousands/decimal separators into a plain float string."""
    if not core:
        return None
    sign = ""
    body = core
    if body[0] in "+-":
        sign, body = body[0], body[1:]
    if not body:
        return None
    has_exp = "e" in body.lower()
    exp_part = ""
    if has_exp:
        idx = body.lower().index("e")
        body, exp_part = body[:idx], body[idx:]
        if not re.fullmatch(r"[eE][+-]?\d+", exp_part):
            return None

    has_dot = "." in body
    has_comma = "," in body
    if not has_dot and not has_comma:
        return sign + body + exp_part
    if not re.fullmatch(r"[\d.,]+", body):
        return None

    if has_dot and has_comma:
        decimal_sep = "." if body.rfind(".") > body.rfind(",") else ","
        thousands_sep = "," if decimal_sep == "." else "."
        # The thousands separator must only appear before the decimal separator and
        # in valid 3-digit groups.
        integer_part, _, fraction_part = body.rpartition(decimal_sep)
        if decimal_sep in fraction_part or not fraction_part.isdigit():
            return None
        if thousands_sep in fraction_part:
            return None
        groups = integer_part.split(thousands_sep)
        if not (1 <= len(groups[0]) <= 3 and all(len(g) == 3 and g.isdigit() for g in groups[1:])):
            return None
        if not groups[0].isdigit():
            return None
        return sign + "".join(groups) + "." + fraction_part + exp_part

    if has_comma:
        parts = body.split(",")
        if len(parts) > 2:
            if not (1 <= len(parts[0]) <= 3 and all(len(p) == 3 and p.isdigit() for p in parts[1:])):
                return None
            return sign + "".join(parts) + exp_part
        integer_part, fraction_part = parts
        if not integer_part.isdigit() or not fraction_part.isdigit():
            return None
        if len(fraction_part) == 3 and 1 <= len(integer_part) <= 3:
            # 1,250 -> thousands separator (European decimal commas with three digits
            # are rare and ambiguous; documented convention).
            return sign + integer_part + fraction_part + exp_part
        # 12,50 / 0,125 -> decimal comma
        return sign + integer_part + "." + fraction_part + exp_part

    # Only dots present.
    parts = body.split(".")
    if len(parts) > 2:
        if not (1 <= len(parts[0]) <= 3 and all(len(p) == 3 and p.isdigit() for p in parts[1:])):
            return None
        return sign + "".join(parts) + exp_part
    integer_part, fraction_part = parts
    if not integer_part.isdigit() and integer_part != "":
        return None
    if not fraction_part.isdigit():
        return None
    return sign + (integer_part or "0") + "." + fraction_part + exp_part


def parse_number(text: object) -> Optional[float]:
    """Parse a strict numeric value from text; return ``None`` when ambiguous."""
    if isinstance(text, bool) or text is None:
        return None
    if isinstance(text, (int, float)):
        value = float(text)
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    if not isinstance(text, str):
        return None
    parsed = parse_number_details(text)
    return parsed.value if parsed else None


def parse_number_details(text: str) -> Optional[ParsedNumber]:
    """Parse a numeric value and report whether it was a percent/currency value."""
    if not isinstance(text, str):
        return None
    original = text
    stripped = text.strip()
    if not stripped or len(stripped) > 64:
        return None
    core, kind, currency = _strip_affixes(stripped)
    if not core:
        return None
    normalized = _normalize_separators(core)
    if normalized is None:
        return None
    if not _CORE_NUMBER_RE.match(normalized):
        return None
    try:
        value = float(normalized)
    except ValueError:
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return ParsedNumber(value=value, kind=kind, currency=currency, raw=original.strip())


def extract_number_and_unit(text: str) -> tuple[Optional[float], Optional[str]]:
    """Parse a number and return (value, unit) where unit may be %, currency or a word."""
    parsed = parse_number_details(text)
    if parsed is None:
        return None, None
    unit: Optional[str] = None
    if parsed.kind == "percent":
        unit = "%"
    elif parsed.currency:
        unit = parsed.currency
    return parsed.value, unit


def is_numeric_text(text: str) -> bool:
    return parse_number(text) is not None
