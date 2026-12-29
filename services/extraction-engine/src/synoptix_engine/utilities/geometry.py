"""Axis-aligned bounding box geometry.

Internal geometry uses pixels in the page's *reference image* coordinate space
(origin top-left, x right, y down). Public API boxes are normalized to [0, 1]
fractions of the reference page width/height.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float

    # -- derived properties -------------------------------------------------
    @property
    def x1(self) -> float:
        return self.x

    @property
    def y1(self) -> float:
        return self.y

    @property
    def x2(self) -> float:
        return self.x + self.width

    @property
    def y2(self) -> float:
        return self.y + self.height

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2.0

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2.0

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    # -- transforms ---------------------------------------------------------
    def scale(self, sx: float, sy: float | None = None) -> "Box":
        sy = sx if sy is None else sy
        return Box(self.x * sx, self.y * sy, self.width * sx, self.height * sy)

    def translate(self, dx: float, dy: float) -> "Box":
        return Box(self.x + dx, self.y + dy, self.width, self.height)

    def expand(self, pad: float) -> "Box":
        return Box(self.x - pad, self.y - pad, self.width + 2 * pad, self.height + 2 * pad)

    def clamp(self, width: float, height: float) -> "Box":
        x1 = min(max(self.x1, 0.0), width)
        y1 = min(max(self.y1, 0.0), height)
        x2 = min(max(self.x2, 0.0), width)
        y2 = min(max(self.y2, 0.0), height)
        return Box(x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1))

    # -- predicates ---------------------------------------------------------
    def contains_point(self, px: float, py: float) -> bool:
        return self.x1 <= px <= self.x2 and self.y1 <= py <= self.y2

    def contains_box(self, other: "Box", *, fraction: float = 1.0) -> bool:
        """True when at least ``fraction`` of ``other``'s area lies inside self."""
        other_area = other.area
        if other_area <= 0:
            return False
        inter = self.intersection(other)
        return inter.area / other_area >= fraction

    def intersection(self, other: "Box") -> "Box":
        x1 = max(self.x1, other.x1)
        y1 = max(self.y1, other.y1)
        x2 = min(self.x2, other.x2)
        y2 = min(self.y2, other.y2)
        return Box(x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1))

    def union(self, other: "Box") -> "Box":
        x1 = min(self.x1, other.x1)
        y1 = min(self.y1, other.y1)
        x2 = max(self.x2, other.x2)
        y2 = max(self.y2, other.y2)
        return Box(x1, y1, x2 - x1, y2 - y1)

    def overlap_fraction(self, other: "Box") -> float:
        """Intersection area divided by the smaller box's area."""
        smaller = min(self.area, other.area)
        if smaller <= 0:
            return 0.0
        return self.intersection(other).area / smaller

    def iou(self, other: "Box") -> float:
        inter = self.intersection(other).area
        if inter <= 0:
            return 0.0
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    # -- serialization ------------------------------------------------------
    def to_dict(self, digits: int = 2) -> dict[str, float]:
        return {
            "x": round(self.x, digits),
            "y": round(self.y, digits),
            "width": round(self.width, digits),
            "height": round(self.height, digits),
        }

    def normalize(self, page_width: float, page_height: float, *, digits: int = 6) -> dict[str, float]:
        """Convert to normalized [0, 1] page fractions."""
        if page_width <= 0 or page_height <= 0:
            return {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0}
        clamped = self.clamp(page_width, page_height)
        return {
            "x": round(clamped.x / page_width, digits),
            "y": round(clamped.y / page_height, digits),
            "width": round(clamped.width / page_width, digits),
            "height": round(clamped.height / page_height, digits),
        }

    # -- constructors -------------------------------------------------------
    @classmethod
    def from_xyxy(cls, x1: float, y1: float, x2: float, y2: float) -> "Box":
        return cls(float(x1), float(y1), max(0.0, float(x2) - float(x1)), max(0.0, float(y2) - float(y1)))

    @classmethod
    def from_points(cls, points: Iterable[Sequence[float]]) -> "Box":
        xs: list[float] = []
        ys: list[float] = []
        for point in points:
            xs.append(float(point[0]))
            ys.append(float(point[1]))
        if not xs:
            return cls(0.0, 0.0, 0.0, 0.0)
        return cls.from_xyxy(min(xs), min(ys), max(xs), max(ys))

    @classmethod
    def union_all(cls, boxes: Iterable["Box"]) -> "Box":
        items = list(boxes)
        if not items:
            return cls(0.0, 0.0, 0.0, 0.0)
        x1 = min(b.x1 for b in items)
        y1 = min(b.y1 for b in items)
        x2 = max(b.x2 for b in items)
        y2 = max(b.y2 for b in items)
        return cls.from_xyxy(x1, y1, x2, y2)


def box_from_xyxy(x1: float, y1: float, x2: float, y2: float) -> Box:
    return Box.from_xyxy(x1, y1, x2, y2)


def box_from_points(points: Iterable[Sequence[float]]) -> Box:
    return Box.from_points(points)


def iou(a: Box, b: Box) -> float:
    return a.iou(b)


def horizontal_overlap(a: Box, b: Box) -> float:
    """Horizontal overlap divided by the narrower box width."""
    overlap = min(a.x2, b.x2) - max(a.x1, b.x1)
    narrower = min(a.width, b.width)
    if narrower <= 0:
        return 0.0
    return max(0.0, overlap) / narrower


def vertical_overlap(a: Box, b: Box) -> float:
    """Vertical overlap divided by the shorter box height."""
    overlap = min(a.y2, b.y2) - max(a.y1, b.y1)
    shorter = min(a.height, b.height)
    if shorter <= 0:
        return 0.0
    return max(0.0, overlap) / shorter
