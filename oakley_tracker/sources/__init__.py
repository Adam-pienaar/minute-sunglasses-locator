"""Source registry."""

from __future__ import annotations

from ..config import Config
from .base import Source
from .depop import DepopSource
from .ebay import EbaySource
from .mercari import MercariSource
from .official_retail import OakleySource, SunglassHutSource
from .poshmark import PoshmarkSource

# name -> class
REGISTRY: dict[str, type[Source]] = {
    EbaySource.name: EbaySource,
    DepopSource.name: DepopSource,
    PoshmarkSource.name: PoshmarkSource,
    MercariSource.name: MercariSource,
    OakleySource.name: OakleySource,
    SunglassHutSource.name: SunglassHutSource,
}

ALL_SOURCES = list(REGISTRY.keys())


def build_sources(cfg: Config) -> list[Source]:
    sources: list[Source] = []
    for name in cfg.sources:
        cls = REGISTRY.get(name)
        if cls is None:
            raise ValueError(
                f"Unknown source {name!r}. Available: {', '.join(ALL_SOURCES)}"
            )
        sources.append(cls(cfg))
    return sources
