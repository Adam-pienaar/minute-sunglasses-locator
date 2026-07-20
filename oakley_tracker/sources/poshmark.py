"""Poshmark source (best-effort).

Poshmark renders search results server-side and embeds listing data as JSON in
the page. We fetch the search HTML and pull out the embedded objects. This is
scraping, not an API — fragile by nature — so failures degrade to [].
"""

from __future__ import annotations

import json
import logging
import re

import requests

from ..models import Listing
from .base import Source

log = logging.getLogger("oakley_tracker")

SEARCH_URL = "https://poshmark.com/search"
# Poshmark inlines listing JSON in <script> blocks; grab objects that look like
# a post (have a "title" and "price"/"price_amount").
_JSON_OBJ = re.compile(r'\{"id":"[a-f0-9]{16,}".*?\}', re.DOTALL)


class PoshmarkSource(Source):
    name = "poshmark"

    def search(self, query: str) -> list[Listing]:
        session = self._session()
        params = {"query": query, "type": "listings", "src": "dir"}
        try:
            resp = session.get(
                SEARCH_URL, params=params, timeout=self.cfg.request_timeout
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            log.warning("poshmark: search unavailable (%s). Skipping.", exc)
            return []

        listings = self._parse(resp.text)
        log.info("poshmark: %d listings for %r", len(listings), query)
        return listings

    def _parse(self, html: str) -> list[Listing]:
        found: dict[str, Listing] = {}
        for match in _JSON_OBJ.finditer(html):
            snippet = match.group(0)
            try:
                obj = json.loads(snippet)
            except json.JSONDecodeError:
                continue
            title = obj.get("title")
            if not title:
                continue
            price = obj.get("price_amount", {})
            if isinstance(price, dict):
                price_val = price.get("val")
            else:
                price = obj.get("price")
                price_val = price
            pid = obj.get("id")
            url = f"https://poshmark.com/listing/{pid}" if pid else ""
            found[pid or title] = Listing(
                source=self.name,
                title=title,
                url=url,
                price=_to_float(price_val),
                condition=obj.get("condition"),
                seller=(obj.get("creator") or {}).get("username"),
                image_url=(obj.get("cover_shot") or {}).get("url"),
                raw={"description": obj.get("description", "")},
            )
        return list(found.values())


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
