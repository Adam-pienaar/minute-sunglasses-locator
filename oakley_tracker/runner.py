"""Orchestration: run all sources, score, dedup, filter, sort."""

from __future__ import annotations

import logging

from .authenticity import score_listing
from .config import Config
from .models import Listing
from .sources import build_sources

log = logging.getLogger("oakley_tracker")


def run_search(cfg: Config) -> list[Listing]:
    sources = build_sources(cfg)
    all_listings: list[Listing] = []

    for src in sources:
        try:
            results = src.search(cfg.query)
        except Exception as exc:  # never let one source kill the run
            log.error("%s: unexpected error: %s", src.name, exc)
            continue
        all_listings.extend(results)

    # Score everything.
    for listing in all_listings:
        score_listing(listing, cfg)

    # Dedup by stable id (same URL from two passes, etc.).
    unique: dict[str, Listing] = {}
    for listing in all_listings:
        unique.setdefault(listing.id, listing)
    listings = list(unique.values())

    # Filter.
    def keep(l: Listing) -> bool:
        if l.authenticity_score is not None and l.authenticity_score < cfg.min_score:
            return False
        if cfg.max_price is not None and l.price is not None and l.price > cfg.max_price:
            return False
        if cfg.min_price is not None and l.price is not None and l.price < cfg.min_price:
            return False
        return True

    listings = [l for l in listings if keep(l)]

    # Sort: best authenticity first, then cheapest.
    listings.sort(
        key=lambda l: (
            -(l.authenticity_score or 0),
            l.price if l.price is not None else float("inf"),
        )
    )
    return listings
