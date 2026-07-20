# Oakley Minute Tracker

A command-line tracker that searches first- and second-hand retailers for a
pair of **genuine (not counterfeit) Oakley Minute** sunglasses, scores each
listing for authenticity, and shows you the strongest candidates first.

> **Reality check:** the Oakley Minute / Minute 2.0 is a **discontinued** model.
> You cannot buy a genuine one "brand new from the manufacturer" anymore — it's
> a **resale-only** hunt. Any listing sold as factory-new should be treated with
> extra suspicion. The tracker is built around this fact.

## What it does

1. **Searches multiple sources** for the model:
   - **eBay** — via the official [Browse API](https://developer.ebay.com/) (reliable, ToS-friendly). This is the core source.
   - **Depop, Poshmark** — best-effort scraping of their public search data.
   - **Mercari** — stubbed (their API now requires signed requests); see [Limitations](#limitations).
   - **Oakley.com, Sunglass Hut** — checks the official catalog and reports that the model is discontinued (a useful authenticity signal in itself).
2. **Scores every listing 0–100** for how likely it is to be a real Minute, using transparent heuristics (see [How authenticity scoring works](#how-authenticity-scoring-works)).
3. **Ranks and filters** — best candidates first, with the *reasons* for each score, and optional price / score filters.
4. **`--only-new`** remembers what it has already shown you, so scheduled runs surface only fresh listings.

## Install

```bash
pip install -e .          # or: pip install -r requirements.txt
```

Requires Python 3.11+.

## eBay credentials (recommended)

eBay is the most reliable source. Create a free app at
<https://developer.ebay.com/>, then set:

```bash
export EBAY_CLIENT_ID=your_client_id
export EBAY_CLIENT_SECRET=your_client_secret
```

Without these, the tracker still runs but skips eBay.

## Usage

```bash
# Search everything (default sources)
oakley-tracker

# eBay + Depop + Poshmark only, strong candidates under $150
oakley-tracker --sources ebay,depop,poshmark --min-score 60 --max-price 150

# Only show listings you haven't seen before (great for cron)
oakley-tracker --only-new

# Machine-readable output
oakley-tracker --json > results.json
```

Run `oakley-tracker --help` for all flags.

### Example output

```
Found 3 candidate(s), best first:

 1. [82/100 · likely genuine] Authentic Oakley Minute 2.0 O-Matter sunglasses w/ box 03-963
    ebay · $95 · used · seller sunglass_vault
      - reassuring wording: authentic, with box
      - references a known Minute SKU/variant: 03-963
      - price $95 sits in the normal resale band
      - strong seller feedback (99%)
    https://www.ebay.com/itm/...

 2. [34/100 · likely fake / wrong item] Oakley Minute sunglasses BRAND NEW
    depop · $12 · new
      - 'new' but priced $12 — well below the counterfeit floor
    https://www.depop.com/products/...
```

## How authenticity scoring works

Every listing starts at a neutral 50 and moves up or down on signals that
reliably separate genuine resale from fakes and mismatched results:

| Signal | Effect |
| --- | --- |
| Doesn't mention "Oakley" / "Minute" | strong penalty (probably the wrong item) |
| "Minute Machine", "case only", … | strong penalty (it's a *watch* / an accessory) |
| "replica", "fake", "inspired by", "aftermarket", "fits Oakley", "replacement lens" | penalty (counterfeit or aftermarket parts, not the glasses) |
| "authentic", "genuine", "with box", "receipt" | small boost |
| A known Minute SKU (`03-963`, `Minute 2.0`, …) | boost |
| "New" but priced below the counterfeit floor | strong penalty |
| Price inside the normal used band | small boost |
| High seller feedback (≥98%) | small boost; weak feedback penalized |
| Many units available for a discontinued model | penalty |

Verdicts: **≥70** likely genuine · **50–69** plausible, verify · **40–49**
questionable · **<40** likely fake / wrong item.

All keywords, the price band, and thresholds are tunable in `config.toml`
(copy `config.example.toml`). No score is a guarantee — always verify the
actual pair (see below).

### Manually confirming a real Minute

The scorer surfaces candidates; you still do the final check. On a genuine
Oakley Minute look for: the etched Oakley logo/SKU on the lens, crisp "O" icons
on the temples, an `O Matter` frame stamp and model number inside the temple,
even/quality hinges, and an included Oakley microbag/box. Prices that seem too
good to be true almost always are.

## Scheduling

Poll on a schedule and only get pinged about new finds — e.g. hourly via cron:

```cron
0 * * * * cd /path/to/minute-sunglasses-locator && \
  EBAY_CLIENT_ID=... EBAY_CLIENT_SECRET=... \
  oakley-tracker --only-new --min-score 60 >> finds.log 2>&1
```

## Limitations

- **Scraped sources are fragile.** Depop/Poshmark can change their markup or
  block automated requests at any time; the adapters log a warning and return
  nothing rather than crash. eBay's official API is the durable path.
- **Mercari** requires signed (DPoP) requests its web app generates; the plain
  HTTP adapter will usually be blocked. It's kept as a stub to upgrade later
  (e.g. an official partner API or a headless browser).
- **Respect each site's Terms of Service and `robots.txt`.** Keep request
  volumes low. This project is for personal, low-frequency use.
- Authenticity scoring is a heuristic aid, **not** proof. Always verify before
  buying.

## Project layout

```
oakley_tracker/
  cli.py            # argparse entry point
  runner.py         # orchestrates sources -> score -> dedup -> filter -> sort
  authenticity.py   # the 0-100 scoring heuristics
  config.py         # config + env loading
  models.py         # the normalized Listing dataclass
  store.py          # "seen listings" file for --only-new
  sources/
    base.py         # Source interface
    ebay.py         # official Browse API (core)
    depop.py        # best-effort
    poshmark.py     # best-effort
    mercari.py      # stub (needs signed requests)
    official_retail.py  # Oakley.com + Sunglass Hut catalog check
tests/
  test_authenticity.py
```

Adding a source is just a new `Source` subclass registered in
`sources/__init__.py`.
