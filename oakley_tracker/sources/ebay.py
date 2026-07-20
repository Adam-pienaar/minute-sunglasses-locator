"""eBay source using the official Browse API.

This is the reliable core of the tracker. It uses the OAuth2 client-credentials
flow to mint an application access token, then queries the Browse API's
item_summary/search endpoint. Both are free with a developer account:
    https://developer.ebay.com/  -> create an app -> get Client ID / Secret

Set credentials in the environment:
    export EBAY_CLIENT_ID=...
    export EBAY_CLIENT_SECRET=...

If credentials are absent, this source logs a hint and returns [] so the rest
of the run continues.
"""

from __future__ import annotations

import base64
import logging
import time

import requests

from ..config import Config
from ..models import Listing
from .base import Source

log = logging.getLogger("oakley_tracker")

OAUTH_URL = "https://api.ebay.com/identity/v1/oauth2/token"
BROWSE_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"


class EbaySource(Source):
    name = "ebay"

    def __init__(self, cfg: Config):
        super().__init__(cfg)
        self._token: str | None = None
        self._token_expiry: float = 0.0

    # -- auth ----------------------------------------------------------------
    def _get_token(self) -> str | None:
        if not (self.cfg.ebay_client_id and self.cfg.ebay_client_secret):
            log.warning(
                "eBay: no credentials found. Set EBAY_CLIENT_ID and "
                "EBAY_CLIENT_SECRET (see https://developer.ebay.com/). "
                "Skipping eBay."
            )
            return None
        if self._token and time.time() < self._token_expiry - 60:
            return self._token

        creds = f"{self.cfg.ebay_client_id}:{self.cfg.ebay_client_secret}"
        basic = base64.b64encode(creds.encode()).decode()
        try:
            resp = requests.post(
                OAUTH_URL,
                headers={
                    "Authorization": f"Basic {basic}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                data={"grant_type": "client_credentials", "scope": SCOPE},
                timeout=self.cfg.request_timeout,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            log.error("eBay: token request failed: %s", exc)
            return None

        payload = resp.json()
        self._token = payload["access_token"]
        self._token_expiry = time.time() + int(payload.get("expires_in", 7200))
        return self._token

    # -- search --------------------------------------------------------------
    def search(self, query: str) -> list[Listing]:
        token = self._get_token()
        if not token:
            return []

        params = {
            "q": query,
            "limit": str(min(self.cfg.max_results_per_source, 200)),
            "sort": "newlyListed",
            # Bias toward the actual sunglasses category (Sunglasses & Fashion
            # Eyewear) to cut down on aftermarket-lens noise.
            "category_ids": "79720",
        }
        if self.cfg.max_price or self.cfg.min_price:
            lo = self.cfg.min_price or 0
            hi = self.cfg.max_price or 100000
            params["filter"] = f"price:[{lo}..{hi}],priceCurrency:USD"

        headers = {
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": self.cfg.ebay_marketplace,
        }
        try:
            resp = requests.get(
                BROWSE_URL,
                headers=headers,
                params=params,
                timeout=self.cfg.request_timeout,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            log.error("eBay: search failed: %s", exc)
            return []

        items = resp.json().get("itemSummaries", []) or []
        listings: list[Listing] = []
        for it in items:
            price_info = it.get("price") or {}
            seller = it.get("seller") or {}
            listings.append(
                Listing(
                    source=self.name,
                    title=it.get("title", ""),
                    url=it.get("itemWebUrl") or it.get("itemHref", ""),
                    price=_to_float(price_info.get("value")),
                    currency=price_info.get("currency", "USD"),
                    condition=it.get("condition"),
                    seller=seller.get("username"),
                    seller_feedback=_to_float(seller.get("feedbackPercentage")),
                    seller_country=(it.get("itemLocation") or {}).get("country"),
                    image_url=(it.get("image") or {}).get("imageUrl"),
                    raw={
                        "description": it.get("shortDescription", ""),
                        "quantity": it.get("estimatedAvailabilities", [{}])[0].get(
                            "estimatedAvailableQuantity"
                        )
                        if it.get("estimatedAvailabilities")
                        else None,
                        "buying_options": it.get("buyingOptions"),
                    },
                )
            )
        log.info("eBay: %d listings for %r", len(listings), query)
        return listings


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
