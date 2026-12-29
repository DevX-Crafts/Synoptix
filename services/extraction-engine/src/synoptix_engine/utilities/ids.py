"""Identifier helpers."""

from __future__ import annotations

import uuid


def new_id(prefix: str = "") -> str:
    """Return a collision-resistant random identifier."""
    token = uuid.uuid4().hex[:16]
    return f"{prefix}{token}" if prefix else token


def short_id(prefix: str = "") -> str:
    token = uuid.uuid4().hex[:12]
    return f"{prefix}{token}" if prefix else token


class IdCounter:
    """Per-document sequential identifier generator for human-readable element IDs."""

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix
        self._per_page: dict[int, int] = {}

    def next(self, page: int) -> str:
        value = self._per_page.get(page, 0) + 1
        self._per_page[page] = value
        return f"{self.prefix}_p{page}_{value:04d}"
