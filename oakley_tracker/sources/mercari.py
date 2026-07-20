"""Mercari source (best-effort).

Mercari's search backend now requires a signed (DPoP) request that a simple
client can't easily reproduce, so this adapter attempts the public search
endpoint and, when it is blocked (the common case), logs a clear note and
returns []. It is kept as a stub so the interface is complete and can be
upgraded later (e.g. via an official partner API or a headless browser).
"""

from __future__ import annotations

import logging

import requests

from ..models import Listing
from .base import Source

log = logging.getLogger("oakley_tracker")

SEARCH_URL = "https://api.mercari.com/v2/entities:search"


class MercariSource(Source):
    name = "mercari"

    def search(self, query: str) -> list[Listing]:
        session = self._session()
        payload = {
            "userId": "",
            "pageSize": min(self.cfg.max_results_per_source, 60),
            "searchCondition": {"keyword": query, "sort": "SORT_CREATED_TIME"},
        }
        try:
            resp = session.post(
                SEARCH_URL, json=payload, timeout=self.cfg.request_timeout
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            log.warning(
                "mercari: search unavailable (%s). Mercari requires signed "
                "requests; skipping. See README for options.",
                exc,
            )
            return []

        items = data.get("items", []) or []
        listings: list[Listing] = []
        for it in items:
            iid = it.get("id")
            listings.append(
                Listing(
                    source=self.name,
                    title=it.get("name", ""),
                    url=f"https://www.mercari.com/us/item/{iid}/" if iid else "",
                    price=_to_float(it.get("price")),
                    condition=it.get("itemConditionName"),
                    seller=(it.get("seller") or {}).get("name"),
                    image_url=(it.get("thumbnails") or [None])[0],
                    raw={"description": it.get("description", "")},
                )
            )
        log.info("mercari: %d listings for %r", len(listings), query)
        return listings


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
