"""
Backfill historical M&A prediction market data from Polymarket's CLOB API.

Discovery strategy: paginate ALL Polymarket markets from gamma API, filter
client-side by M&A keywords. Then fetch full price history from CLOB API.

Usage:
    python -m src.backfill                     # full backfill
    python -m src.backfill --dry-run           # discover markets only, no DB writes
    python -m src.backfill --max-scan 50000    # limit how many markets to scan
    python -m src.backfill --fidelity 60       # minutes per candle (default: 60)
    python -m src.backfill --fidelity 1440     # daily candles

Data sources:
  Gamma API  (https://gamma-api.polymarket.com)  — market metadata + discovery
  CLOB  API  (https://clob.polymarket.com)        — full price history per token
"""

import argparse
import json
import logging
import time
from datetime import datetime

import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("backfill")

GAMMA_BASE = "https://gamma-api.polymarket.com"
CLOB_BASE  = "https://clob.polymarket.com"
PAGE_SIZE  = 500

# All M&A keywords — superset of topics.py for maximum recall
MA_KEYWORDS = [
    "acqui", "merger", "mergers", "takeover", "buyout", " lbo ",
    "tender offer", "m&a", "going private", "spin-off", "spinoff",
    "divestiture", "divests", "carve-out", "antitrust", " ftc ",
    "doj clear", "shareholder vote", "shareholder approval",
    "hostile bid", "strategic review",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _matches_ma(question: str, event_title: str = "") -> bool:
    q = question.lower()
    t = (event_title or "").lower()
    return any(kw in q or kw in t for kw in MA_KEYWORDS)


def _extract_yes_token(raw: dict) -> str | None:
    token_ids = raw.get("clobTokenIds")
    if isinstance(token_ids, str):
        try:
            token_ids = json.loads(token_ids)
        except Exception:
            return None
    if isinstance(token_ids, list) and token_ids:
        return str(token_ids[0])
    return None


# ---------------------------------------------------------------------------
# Gamma API: full scan
# ---------------------------------------------------------------------------

def scan_gamma_for_ma(
    max_scan: int = 200_000,
    client: httpx.Client | None = None,
) -> list[dict]:
    """
    Paginate through Polymarket gamma API (all markets) and collect any market
    whose question or event title contains an M&A keyword.
    Returns raw gamma dicts with 'yes_token' added.
    """
    found: list[dict] = []
    seen_ids: set[str] = set()
    offset = 0
    pages_scanned = 0

    logger.info(f"Scanning gamma API (up to {max_scan:,} markets, {PAGE_SIZE}/page)…")

    while offset < max_scan:
        try:
            if client:
                resp = client.get(
                    f"{GAMMA_BASE}/markets",
                    params={"limit": PAGE_SIZE, "offset": offset},
                    timeout=20,
                )
            else:
                resp = httpx.get(
                    f"{GAMMA_BASE}/markets",
                    params={"limit": PAGE_SIZE, "offset": offset},
                    timeout=20,
                )
            resp.raise_for_status()
            batch = resp.json()
        except Exception as e:
            logger.warning(f"Gamma API error at offset={offset}: {e}")
            break

        if not isinstance(batch, list) or not batch:
            break

        for raw in batch:
            mid = str(raw.get("id", ""))
            if not mid or mid in seen_ids:
                continue
            seen_ids.add(mid)

            q = raw.get("question", "")
            event_title = ""
            events = raw.get("events") or []
            if events and isinstance(events, list):
                event_title = events[0].get("title", "") if events else ""

            if _matches_ma(q, event_title):
                raw["yes_token"] = _extract_yes_token(raw)
                found.append(raw)

        pages_scanned += 1
        offset += PAGE_SIZE

        if pages_scanned % 20 == 0:
            logger.info(
                f"  scanned {offset:,} markets, found {len(found)} M&A so far…"
            )

        if len(batch) < PAGE_SIZE:
            break  # last page

    logger.info(f"Scan complete: {offset:,} markets scanned, {len(found)} M&A markets found")
    return found


# ---------------------------------------------------------------------------
# CLOB API: price history
# ---------------------------------------------------------------------------

def fetch_clob_history_full(
    yes_token: str,
    client: httpx.Client | None = None,
) -> list[dict]:
    """
    Fetch maximum available price history from CLOB API using two passes:
      1. interval=max  fidelity=1440 → full daily history (from market creation)
      2. interval=1m   fidelity=60   → last 30 days hourly (fills recent detail)
    Results are merged and deduped by timestamp.
    """
    def _fetch(params: dict) -> list[dict]:
        try:
            if client:
                resp = client.get(f"{CLOB_BASE}/prices-history", params=params, timeout=20)
            else:
                resp = httpx.get(f"{CLOB_BASE}/prices-history", params=params, timeout=20)
            resp.raise_for_status()
            return resp.json().get("history") or []
        except Exception as e:
            logger.debug(f"CLOB fetch failed {params}: {e}")
            return []

    daily  = _fetch({"market": yes_token, "interval": "max", "fidelity": 1440})
    hourly = _fetch({"market": yes_token, "interval": "1m",  "fidelity": 60})

    # Merge: hourly takes precedence (finer granularity), daily fills gaps
    hourly_ts = {pt["t"] for pt in hourly}
    combined = hourly + [pt for pt in daily if pt["t"] not in hourly_ts]
    combined.sort(key=lambda pt: pt["t"])
    return combined


# ---------------------------------------------------------------------------
# Main backfill
# ---------------------------------------------------------------------------

def run_backfill(
    max_scan: int = 200_000,
    dry_run: bool = False,
) -> dict:
    from src.db import init_db
    from src.providers.polymarket import _normalize
    from src.repository import bulk_insert_price_history, upsert_market
    from src.topics import classify_market

    if not dry_run:
        init_db()

    logger.info(
        f"Backfill starting | max_scan={max_scan:,} | dry_run={dry_run}"
    )

    with httpx.Client(timeout=20) as client:
        # ── Step 1: Discover M&A markets ─────────────────────────────────
        raw_markets = scan_gamma_for_ma(max_scan=max_scan, client=client)

        logger.info(f"Found {len(raw_markets)} M&A candidates")

        if dry_run:
            print(f"\nTop M&A markets discovered ({len(raw_markets)} total):\n")
            by_vol = sorted(raw_markets, key=lambda m: float(m.get("volumeNum") or 0), reverse=True)
            for m in by_vol[:30]:
                vol = float(m.get("volumeNum") or 0)
                token = "✓" if m.get("yes_token") else "✗"
                print(f"  [{token}] vol={vol:>12,.0f}  {m.get('question','')[:75]}")
            return {"dry_run": True, "discovered": len(raw_markets)}

        # ── Step 2: Upsert market metadata ────────────────────────────────
        upserted = 0
        for raw in raw_markets:
            try:
                normalized = _normalize(raw)
                # Add topic classification
                matched = classify_market(normalized.get("question", ""), normalized.get("event_title"))
                normalized["matched_topics"] = matched
                upsert_market(normalized)
                upserted += 1
            except Exception as e:
                logger.warning(f"upsert failed for market {raw.get('id')}: {e}")

        logger.info(f"Upserted {upserted} markets into tracked_markets")

        # ── Step 3: Fetch CLOB history ────────────────────────────────────
        total_rows = 0
        skipped_no_token = 0
        skipped_no_history = 0

        # Sort by volume descending — fetch high-value markets first
        raw_markets.sort(key=lambda m: float(m.get("volumeNum") or 0), reverse=True)

        for i, raw in enumerate(raw_markets):
            yes_token = raw.get("yes_token")
            market_id = str(raw.get("id", ""))
            question = raw.get("question", "")[:70]

            if not yes_token:
                skipped_no_token += 1
                continue

            history = fetch_clob_history_full(yes_token, client=client)

            if not history:
                skipped_no_history += 1
                logger.debug(f"No CLOB history for {market_id} — {question}")
                continue

            rows = [
                {
                    "provider": "polymarket",
                    "market_id": market_id,
                    "ts": int(pt["t"]),
                    "yes_price": float(pt["p"]),
                    "no_price": round(1.0 - float(pt["p"]), 6),
                    "volume": None,
                }
                for pt in history
                if pt.get("t") is not None and pt.get("p") is not None
            ]

            inserted = bulk_insert_price_history(rows)
            total_rows += inserted

            logger.info(
                f"[{i+1}/{len(raw_markets)}] {question!r}: "
                f"{len(history)} pts → {inserted} new rows | "
                f"vol={float(raw.get('volumeNum') or 0):,.0f}"
            )

            time.sleep(0.1)  # polite rate limiting

    result = {
        "markets_discovered": len(raw_markets),
        "markets_upserted": upserted,
        "skipped_no_token": skipped_no_token,
        "skipped_no_history": skipped_no_history,
        "price_rows_inserted": total_rows,
    }
    logger.info(f"Backfill complete: {result}")
    return result


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill M&A market history from Polymarket")
    parser.add_argument("--dry-run", action="store_true", help="Discover only, no DB writes")
    parser.add_argument("--max-scan", type=int, default=200_000, help="Max markets to scan (default: 200000)")
    args = parser.parse_args()

    result = run_backfill(
        max_scan=args.max_scan,
        dry_run=args.dry_run,
    )
    print(result)


if __name__ == "__main__":
    main()
