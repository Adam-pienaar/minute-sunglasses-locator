"""Depop source (best-effort).

Depop exposes a public search JSON endpoint used by its own web app. It is not
an officially supported API and can change without notice, so this adapter is
deliberately defensive: any structural surprise is logged and yields [].
"""

from __future__ import annotations

import logging

import requests

from ..models import Listing
from .base import Source

log = logging.getLogger("oakley_tracker")

SEARCH_URL = "https://webapi.depop.com/api/v3/search/products/"


class DepopSource(Source):
    name = "depop"

    def search(self, query: str) -> list[Listing]:
        session = self._session()
        params = {
            "what": query,
            "itemsPerPage": str(min(self.cfg.max_results_per_source, 60)),
            "country": "us",
            "currency": "USD",
        }
        try:
            resp = session.get(
                SEARCH_URL, params=params, timeout=self.cfg.request_timeout
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            log.warning("depop: search unavailable (%s). Skipping.", exc)
            return []

        products = data.get("products") or data.get("objects") or []
        listings: list[Listing] = []
        for p in products:
            slug = p.get("slug") or p.get("id")
            price_obj = p.get("price") or {}
            price = price_obj.get("priceAmount") or price_obj.get("totalPrice")
            listings.append(
                Listing(
                    source=self.name,
                    title=p.get("description", "") or p.get("title", ""),
                    url=f"https://www.depop.com/products/{slug}/" if slug else "",
                    price=_to_float(price),
                    currency=price_obj.get("currencyName", "USD"),
                    condition=p.get("condition"),
                    seller=(p.get("seller") or {}).get("username"),
                    image_url=_first_image(p),
                    raw={"description": p.get("description", "")},
                )
            )
        log.info("depop: %d listings for %r", len(listings), query)
        return listings


def _first_image(product: dict) -> str | None:
    pics = product.get("pictures") or product.get("preview") or []
    if isinstance(pics, dict):
        # {"320": "...", "640": "..."} style
        return next(iter(pics.values()), None)
    if isinstance(pics, list) and pics:
        first = pics[0]
        if isinstance(first, dict):
            return first.get("url") or next(iter(first.values()), None)
        return str(first)
    return None


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
