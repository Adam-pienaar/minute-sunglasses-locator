"""Tiny JSON-file store of previously seen listing ids.

Lets ``--only-new`` show only listings that weren't in the previous run, which
is what you want when polling on a schedule.
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import now_iso


class SeenStore:
    def __init__(self, path: str | Path = ".seen.json"):
        self.path = Path(path)
        self._data: dict[str, str] = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text())
            except (ValueError, OSError):
                self._data = {}

    def is_new(self, listing_id: str) -> bool:
        return listing_id not in self._data

    def mark(self, listing_id: str) -> None:
        self._data[listing_id] = now_iso()

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self._data, indent=2))
        except OSError:
            pass
