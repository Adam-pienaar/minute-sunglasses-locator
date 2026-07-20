"""First-hand retailer checks: Oakley.com and Sunglass Hut.

Important domain fact: the Oakley Minute (and Minute 2.0) is a **discontinued**
model. It has not been in Oakley's or Sunglass Hut's new-product catalog for
years, so a genuine "first-hand / brand new from the manufacturer" Minute is
essentially unavailable. Anything sold as new-in-box today is far more likely
to be counterfeit or new-old-stock from a third party.

These adapters attempt an official on-site search and report any hit, but their
main job is to tell the user, honestly, when the model is not in the official
catalog — which is itself a useful authenticity signal.
"""

from __future__ import annotations

import logging

import requests

from ..models import Listing
from .base import Source

log = logging.getLogger("oakley_tracker")


class _OfficialSearch(Source):
    store_name = "official"
    search_url = ""
    product_prefix = ""

    def search(self, query: str) -> list[Listing]:
        session = self._session()
        try:
            resp = session.get(
                self.search_url,
                params={"q": query, "query": query},
                timeout=self.cfg.request_timeout,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            log.warning("%s: search unavailable (%s).", self.name, exc)
            return []

        body = resp.text.lower()
        # The Minute is discontinued; treat absence of a matching product tile
        # as the expected outcome and report it, not as an error.
        if "minute" not in body:
            log.info(
                "%s: no 'Minute' product in the official catalog (expected — the "
                "model is discontinued). This means a genuine brand-new Minute "
                "is not available first-hand here.",
                self.name,
            )
            return []

        # If it *does* appear (e.g. a rare restock or region), surface a pointer
        # rather than guessing at structured fields from scraped HTML.
        log.info(
            "%s: the search page mentions 'Minute' — check it directly: %s",
            self.name,
            resp.url,
        )
        return [
            Listing(
                source=self.name,
                title=f"Possible {self.store_name} catalog hit for '{query}' — verify on site",
                url=resp.url,
                condition="new",
                raw={"description": "Official retailer search returned a match; "
                     "open the URL to confirm the exact product and price."},
            )
        ]


class OakleySource(_OfficialSearch):
    name = "oakley"
    store_name = "Oakley.com"
    search_url = "https://www.oakley.com/en-us/search"


class SunglassHutSource(_OfficialSearch):
    name = "sunglasshut"
    store_name = "Sunglass Hut"
    search_url = "https://www.sunglasshut.com/us/search"
