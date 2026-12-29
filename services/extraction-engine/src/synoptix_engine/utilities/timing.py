"""Timing and memory measurement helpers."""

from __future__ import annotations

import time
import tracemalloc
from contextlib import contextmanager
from typing import Iterator, Optional

try:  # psutil is optional at runtime; the engine works without it.
    import psutil  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    psutil = None


def current_rss_bytes() -> Optional[int]:
    """Return current process RSS in bytes when psutil is available."""
    if psutil is None:
        return None
    try:
        return int(psutil.Process().memory_info().rss)
    except Exception:
        return None


class StageTimer:
    """Accumulate per-stage wall-clock durations."""

    def __init__(self) -> None:
        self.timings_ms: dict[str, float] = {}
        self._started = time.perf_counter()

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = (time.perf_counter() - start) * 1000.0
            self.timings_ms[name] = round(self.timings_ms.get(name, 0.0) + elapsed, 2)

    def add(self, name: str, elapsed_ms: float) -> None:
        self.timings_ms[name] = round(self.timings_ms.get(name, 0.0) + elapsed_ms, 2)

    def total_ms(self) -> float:
        return round((time.perf_counter() - self._started) * 1000.0, 2)


class MemoryTracker:
    """Track Python allocation peak and process RSS snapshot for one job."""

    def __init__(self) -> None:
        self._started = False
        self.peak_python_bytes: Optional[int] = None
        self.start_rss_bytes: Optional[int] = None
        self.end_rss_bytes: Optional[int] = None
        self.peak_rss_bytes: Optional[int] = None

    def start(self) -> None:
        try:
            if tracemalloc.is_tracing():
                tracemalloc.stop()
            tracemalloc.start()
            self._started = True
        except Exception:
            self._started = False
        self.start_rss_bytes = current_rss_bytes()
        self.peak_rss_bytes = self.start_rss_bytes

    def sample(self) -> None:
        rss = current_rss_bytes()
        if rss is not None and (self.peak_rss_bytes is None or rss > self.peak_rss_bytes):
            self.peak_rss_bytes = rss

    def stop(self) -> None:
        if self._started:
            try:
                _current, peak = tracemalloc.get_traced_memory()
                self.peak_python_bytes = int(peak)
            except Exception:
                self.peak_python_bytes = None
            finally:
                try:
                    tracemalloc.stop()
                except Exception:
                    pass
            self._started = False
        self.end_rss_bytes = current_rss_bytes()

    def as_dict(self) -> dict[str, Optional[int]]:
        return {
            "peak_python_bytes": self.peak_python_bytes,
            "start_rss_bytes": self.start_rss_bytes,
            "end_rss_bytes": self.end_rss_bytes,
            "peak_rss_bytes": self.peak_rss_bytes,
        }
