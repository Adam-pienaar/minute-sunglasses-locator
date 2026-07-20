"""Configuration loading.

Config comes from (in order of precedence):
  1. CLI flags
  2. Environment variables
  3. A TOML config file (default: ./config.toml)
  4. Built-in defaults

Only eBay needs credentials, and they are read from the environment so no
secrets live in the config file:
  EBAY_CLIENT_ID / EBAY_CLIENT_SECRET   (from developer.ebay.com)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore


DEFAULT_QUERY = "Oakley Minute sunglasses"

# Words in a title/description that strongly suggest a counterfeit or that the
# listing is NOT actually the sunglasses (e.g. aftermarket replacement lenses).
DEFAULT_FAKE_KEYWORDS = [
    "replica",
    "fake",
    "knockoff",
    "knock-off",
    "clone",
    "inspired by",
    "style of",
    "aaa",
    "1:1",
    "unauthorized",
    "unbranded",
    # Aftermarket lens/part sellers frequently rank for the model name:
    "replacement lens",
    "replacement lenses",
    "aftermarket",
    "compatible with",
    "fits oakley",
    "for oakley",
    "lenses only",
    "lens only",
]

# Words that are (weakly) reassuring.
DEFAULT_AUTHENTIC_KEYWORDS = [
    "authentic",
    "genuine",
    "oem",
    "original",
    "made in usa",
    "with box",
    "original box",
    "receipt",
    "microbag",
    "micro bag",
]

# Titles containing these are almost never the sunglasses we want.
DEFAULT_EXCLUDE_KEYWORDS = [
    "minute machine",  # an Oakley watch, not the sunglasses
    "case only",
    "pouch only",
    "box only",
]

# Known Oakley Minute SKU / model fragments. Presence of one of these in the
# listing is a positive authenticity signal.
DEFAULT_KNOWN_SKUS = [
    "03-963",
    "03-964",
    "03-881",
    "03-882",
    "04-118",
    "oo minute",
    "minute 2.0",
    "minute 1.0",
]


@dataclass
class Config:
    query: str = DEFAULT_QUERY
    sources: list[str] = field(
        default_factory=lambda: ["ebay"]
    )
    max_results_per_source: int = 50
    min_score: int = 0  # only show listings scoring >= this
    max_price: float | None = None
    min_price: float | None = None

    # Authenticity heuristics (all overridable via config file).
    fake_keywords: list[str] = field(default_factory=lambda: list(DEFAULT_FAKE_KEYWORDS))
    authentic_keywords: list[str] = field(
        default_factory=lambda: list(DEFAULT_AUTHENTIC_KEYWORDS)
    )
    exclude_keywords: list[str] = field(
        default_factory=lambda: list(DEFAULT_EXCLUDE_KEYWORDS)
    )
    known_skus: list[str] = field(default_factory=lambda: list(DEFAULT_KNOWN_SKUS))

    # A used, authentic Minute typically trades in this band. A "new"/"like new"
    # listing far below the floor is a classic counterfeit tell.
    typical_low: float = 40.0
    typical_high: float = 160.0
    suspicious_low: float = 20.0  # below this + claims "new" == very suspect

    # eBay credentials (env only).
    ebay_client_id: str | None = None
    ebay_client_secret: str | None = None
    ebay_marketplace: str = "EBAY_US"

    # HTTP behavior for scraped sources.
    request_timeout: int = 20
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    )

    @classmethod
    def load(cls, path: str | os.PathLike[str] | None = None, **overrides: Any) -> "Config":
        data: dict[str, Any] = {}
        cfg_path = Path(path) if path else Path("config.toml")
        if cfg_path.exists() and tomllib is not None:
            with cfg_path.open("rb") as fh:
                data = tomllib.load(fh)

        cfg = cls(**{k: v for k, v in data.items() if k in cls._field_names()})

        # Environment overrides for secrets.
        cfg.ebay_client_id = os.environ.get("EBAY_CLIENT_ID", cfg.ebay_client_id)
        cfg.ebay_client_secret = os.environ.get(
            "EBAY_CLIENT_SECRET", cfg.ebay_client_secret
        )

        # Explicit CLI overrides win.
        for key, value in overrides.items():
            if value is not None and hasattr(cfg, key):
                setattr(cfg, key, value)
        return cfg

    @staticmethod
    def _field_names() -> set[str]:
        from dataclasses import fields

        return {f.name for f in fields(Config)}
