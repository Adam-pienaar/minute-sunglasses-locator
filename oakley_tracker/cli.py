"""Command-line interface.

Examples:
    # search eBay (needs EBAY_CLIENT_ID / EBAY_CLIENT_SECRET) + scrapers
    oakley-tracker --sources ebay,depop,poshmark

    # only strong candidates, under $150, and remember what we've seen
    oakley-tracker --min-score 60 --max-price 150 --only-new

    # machine-readable output for piping into other tools
    oakley-tracker --json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from .authenticity import verdict
from .config import Config
from .models import Listing
from .runner import run_search
from .sources import ALL_SOURCES
from .store import SeenStore


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="oakley-tracker",
        description="Find genuine (not fake) Oakley Minute sunglasses across "
        "first- and second-hand retailers.",
    )
    p.add_argument("-q", "--query", help="Search query (default from config).")
    p.add_argument(
        "-s",
        "--sources",
        help=f"Comma-separated sources. Available: {', '.join(ALL_SOURCES)}. "
        "Default: all.",
    )
    p.add_argument("--config", help="Path to config.toml (default: ./config.toml).")
    p.add_argument("--min-score", type=int, help="Only show listings scoring >= this (0-100).")
    p.add_argument("--max-price", type=float, help="Hide listings above this price.")
    p.add_argument("--min-price", type=float, help="Hide listings below this price.")
    p.add_argument("--limit", type=int, default=25, help="Max rows to print (default 25).")
    p.add_argument(
        "--only-new",
        action="store_true",
        help="Only show listings not seen in a previous run (uses .seen.json).",
    )
    p.add_argument("--seen-file", default=".seen.json", help="Path to the seen-store file.")
    p.add_argument("--json", action="store_true", help="Emit JSON instead of a table.")
    p.add_argument("-v", "--verbose", action="store_true", help="Verbose logging.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
        stream=sys.stderr,
    )

    overrides: dict = {}
    if args.query:
        overrides["query"] = args.query
    if args.sources:
        overrides["sources"] = [s.strip() for s in args.sources.split(",") if s.strip()]
    elif args.sources is None:
        overrides["sources"] = list(ALL_SOURCES)
    if args.min_score is not None:
        overrides["min_score"] = args.min_score
    if args.max_price is not None:
        overrides["max_price"] = args.max_price
    if args.min_price is not None:
        overrides["min_price"] = args.min_price

    try:
        cfg = Config.load(args.config, **overrides)
    except Exception as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    listings = run_search(cfg)

    if args.only_new:
        store = SeenStore(args.seen_file)
        fresh = [l for l in listings if store.is_new(l.id)]
        for l in listings:
            store.mark(l.id)
        store.save()
        listings = fresh

    listings = listings[: args.limit]

    if args.json:
        print(json.dumps([l.to_dict() for l in listings], indent=2))
    else:
        _print_table(listings)
    return 0


def _print_table(listings: list[Listing]) -> None:
    if not listings:
        print("No matching listings found.")
        print(
            "\nTip: the Oakley Minute is discontinued, so genuine pairs are "
            "resale-only. If you got nothing from eBay, make sure "
            "EBAY_CLIENT_ID / EBAY_CLIENT_SECRET are set."
        )
        return

    print(f"\nFound {len(listings)} candidate(s), best first:\n")
    for i, l in enumerate(listings, 1):
        score = l.authenticity_score if l.authenticity_score is not None else "?"
        price = f"${l.price:.0f}" if l.price is not None else "—"
        print(f"{i:>2}. [{score}/100 · {verdict(l.authenticity_score)}] {l.title[:80]}")
        meta = f"    {l.source} · {price}"
        if l.condition:
            meta += f" · {l.condition}"
        if l.seller:
            meta += f" · seller {l.seller}"
        print(meta)
        if l.authenticity_flags:
            for flag in l.authenticity_flags:
                print(f"      - {flag}")
        if l.url:
            print(f"    {l.url}")
        print()


if __name__ == "__main__":
    raise SystemExit(main())
