"""Look up sampled frames by time. The manifest is written by the prepare step as frames.json."""

from __future__ import annotations

import bisect

from .workspace import Workspace


class FrameStore:
    def __init__(self, ws: Workspace, manifest: dict):
        self.ws = ws
        self.manifest = manifest
        self.frames: list[dict] = manifest["frames"]
        self._times = [f["t"] for f in self.frames]

    @property
    def duration(self) -> float:
        return self.manifest["duration"]

    def nearest(self, t: float) -> dict:
        if not self.frames:
            raise ValueError("No frames sampled")
        i = bisect.bisect_left(self._times, t)
        candidates = [c for c in (i - 1, i) if 0 <= c < len(self.frames)]
        return min((self.frames[c] for c in candidates), key=lambda f: abs(f["t"] - t))

    def between(self, start: float, end: float, max_n: int) -> list[dict]:
        """Up to `max_n` frames spread evenly across [start, end]."""
        start, end = max(0.0, min(start, end)), min(self.duration, max(start, end))
        inside = [f for f in self.frames if start <= f["t"] <= end] or [self.nearest((start + end) / 2)]
        if len(inside) <= max_n:
            return inside
        step = (len(inside) - 1) / (max_n - 1) if max_n > 1 else 0
        return [inside[round(k * step)] for k in range(max_n)]

    def image_bytes(self, frame: dict) -> bytes:
        return self.ws.get_bytes(f"frames/{frame['file']}")
