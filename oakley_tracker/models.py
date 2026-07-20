"""Normalized data model shared across all sources."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class Listing:
    """A single normalized product listing from any source.

    Every source adapter is responsible for mapping its raw payload into this
    shape so the rest of the pipeline (authenticity scoring, dedup, output)
    can stay source-agnostic.
    """

    source: str  # e.g. "ebay", "depop"
    title: str
    url: str
    price: Optional[float] = None
    currency: str = "USD"
    condition: Optional[str] = None  # "new", "used", "for parts", ...
    seller: Optional[str] = None
    seller_feedback: Optional[float] = None  # 0-100 rating percentage if known
    seller_country: Optional[str] = None
    image_url: Optional[str] = None
    listed_at: Optional[str] = None  # ISO8601 when known
    raw: dict[str, Any] = field(default_factory=dict)

    # Populated by the authenticity scorer.
    authenticity_score: Optional[int] = None  # 0-100, higher = more likely real
    authenticity_flags: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        """Stable id used for dedup and "seen" tracking.

        Prefer the canonical URL; fall back to a hash of source + title.
        """
        basis = self.url or f"{self.source}:{self.title}"
        return hashlib.sha1(basis.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["id"] = self.id
        return d


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
