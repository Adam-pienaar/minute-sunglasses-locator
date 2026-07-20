"""Source adapter interface."""

from __future__ import annotations

import abc
import logging

import requests

from ..config import Config
from ..models import Listing

log = logging.getLogger("oakley_tracker")


class Source(abc.ABC):
    """A place to look for listings.

    Adapters must be resilient: a failure in one source (network error, layout
    change, missing credentials) should never abort the whole run. The runner
    catches exceptions, but adapters should prefer to log and return [] for
    expected/soft failures.
    """

    name: str = "base"

    def __init__(self, cfg: Config):
        self.cfg = cfg

    @abc.abstractmethod
    def search(self, query: str) -> list[Listing]:
        ...

    # Shared HTTP helper for scraped sources.
    def _session(self) -> requests.Session:
        s = requests.Session()
        s.headers.update(
            {
                "User-Agent": self.cfg.user_agent,
                "Accept-Language": "en-US,en;q=0.9",
            }
        )
        return s
