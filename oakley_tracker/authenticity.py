"""Heuristic authenticity scoring for Oakley Minute listings.

There is no way to *prove* a pair is genuine from a listing alone. What we can
do is score listings on the signals that reliably separate legit resale from
counterfeits and mis-matched results, then surface the strongest candidates and
explain *why* each was scored the way it was.

Score is 0-100. Higher = more likely to be a genuine Oakley Minute.
A verdict below ~40 should be treated as "probably fake / not the item".
"""

from __future__ import annotations

import re
from typing import Iterable

from .config import Config
from .models import Listing


def _text(listing: Listing) -> str:
    parts = [listing.title or ""]
    desc = listing.raw.get("description") or listing.raw.get("subtitle") or ""
    parts.append(str(desc))
    return " ".join(parts).lower()


def _contains_any(text: str, needles: Iterable[str]) -> list[str]:
    return [n for n in needles if n.lower() in text]


def score_listing(listing: Listing, cfg: Config) -> Listing:
    """Populate ``authenticity_score`` and ``authenticity_flags`` on the listing."""
    text = _text(listing)
    score = 50  # neutral prior
    flags: list[str] = []

    # --- Hard disqualifiers: is this even the right product? ----------------
    has_oakley = "oakley" in text
    has_minute = bool(re.search(r"\bminute\b", text))

    if not has_oakley:
        score -= 25
        flags.append("title/desc does not mention Oakley")
    if not has_minute:
        score -= 25
        flags.append("title/desc does not mention the Minute model")

    excludes = _contains_any(text, cfg.exclude_keywords)
    if excludes:
        score -= 40
        flags.append(f"looks like the wrong item ({', '.join(excludes)})")

    # --- Counterfeit / not-the-glasses keywords -----------------------------
    fakes = _contains_any(text, cfg.fake_keywords)
    if fakes:
        score -= 15 * len(fakes)
        flags.append(f"suspicious wording: {', '.join(fakes)}")

    # --- Positive keywords --------------------------------------------------
    goods = _contains_any(text, cfg.authentic_keywords)
    if goods:
        score += min(15, 5 * len(goods))
        flags.append(f"reassuring wording: {', '.join(goods)}")

    skus = _contains_any(text, cfg.known_skus)
    if skus:
        score += 15
        flags.append(f"references a known Minute SKU/variant: {', '.join(skus)}")

    # --- Price sanity -------------------------------------------------------
    price = listing.price
    cond = (listing.condition or "").lower()
    looks_new = any(w in cond for w in ("new", "like new", "mint")) or any(
        w in text for w in ("brand new", "bnib", "nwt", "deadstock")
    )
    if price is not None:
        if price < cfg.suspicious_low and looks_new:
            score -= 25
            flags.append(
                f"'new' but priced ${price:.0f} — well below the counterfeit floor"
            )
        elif price < cfg.suspicious_low:
            score -= 8
            flags.append(f"very cheap (${price:.0f}) — verify carefully")
        elif cfg.typical_low <= price <= cfg.typical_high:
            score += 8
            flags.append(f"price ${price:.0f} sits in the normal resale band")
        elif price > cfg.typical_high * 2:
            score += 3
            flags.append(f"priced high (${price:.0f}) — often genuine but overpriced")

    # --- Seller signals -----------------------------------------------------
    if listing.seller_feedback is not None:
        if listing.seller_feedback >= 98:
            score += 8
            flags.append(f"strong seller feedback ({listing.seller_feedback:.0f}%)")
        elif listing.seller_feedback < 90:
            score -= 8
            flags.append(f"weak seller feedback ({listing.seller_feedback:.0f}%)")

    # Bulk/"multiple available" is a soft counterfeit tell for a discontinued
    # model that should mostly appear as one-off used pairs.
    qty = listing.raw.get("quantity") or listing.raw.get("available_quantity")
    try:
        if qty is not None and int(qty) > 5:
            score -= 10
            flags.append(f"{qty} available — bulk stock is unusual for this model")
    except (TypeError, ValueError):
        pass

    listing.authenticity_score = max(0, min(100, score))
    listing.authenticity_flags = flags
    return listing


def verdict(score: int | None) -> str:
    if score is None:
        return "unknown"
    if score >= 70:
        return "likely genuine"
    if score >= 50:
        return "plausible — verify"
    if score >= 40:
        return "questionable"
    return "likely fake / wrong item"
