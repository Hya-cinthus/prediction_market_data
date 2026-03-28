"""
Full Polymarket backfill — scan ALL markets, then fetch CLOB price history.

Phase 1: Paginate gamma API (all ~680k markets, 500/page, ordered by volume desc).
         Store all markets in tracked_markets via bulk upsert.

Phase 2: For markets with volume > min_volume, fetch CLOB price history.
         Uses dual-fetch: daily history (max interval) + recent hourly.

Usage:
    # Full backfill (scan + candles)
    python -m src.polymarket_backfill

    # Scan only (no price history)
    python -m src.polymarket_backfill --no-candles

    # Candles only for already-scanned markets
    python -m src.polymarket_backfill --no-scan --min-volume 1000

    # Limit scan pages for testing
    python -m src.polymarket_backfill --max-scan 5000

    # Skip raw_json to save DB space (still stores all key fields)
    python -m src.polymarket_backfill --no-raw-json
"""

import argparse
import json
import logging
import time
from datetime import datetime, timezone

import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

GAMMA_BASE = "https://gamma-api.polymarket.com"
CLOB_BASE  = "https://clob.polymarket.com"
PAGE_SIZE  = 500
_DELAY     = 0.25   # seconds between gamma API pages
_CLOB_DELAY = 0.15  # seconds between CLOB history requests
_BATCH_SIZE = 500   # bulk upsert batch size


# ---------------------------------------------------------------------------
# Normalize
# ---------------------------------------------------------------------------

def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _parse_prices(raw: dict) -> tuple[float, float]:
    """Extract yes/no prices from outcomePrices or lastTradePrice."""
    prices_str = raw.get("outcomePrices")
    if prices_str:
        try:
            prices = json.loads(prices_str) if isinstance(prices_str, str) else prices_str
            yes = _safe_float(prices[0] if prices else None, 0.5)
            no = _safe_float(prices[1] if len(prices) > 1 else None, round(1.0 - yes, 6))
            return yes, no
        except Exception:
            pass
    # Fallback to lastTradePrice
    ltp = _safe_float(raw.get("lastTradePrice"), 0.5)
    return ltp, round(1.0 - ltp, 6)


def _extract_clob_token(raw: dict) -> str | None:
    token_ids = raw.get("clobTokenIds")
    if isinstance(token_ids, str):
        try:
            token_ids = json.loads(token_ids)
        except Exception:
            return None
    if isinstance(token_ids, list) and token_ids:
        return str(token_ids[0])
    return None


def _get_category(raw: dict) -> str | None:
    """Extract category from events list."""
    events = raw.get("events")
    if isinstance(events, list) and events:
        return events[0].get("category")
    return None


def _normalize(raw: dict, store_raw: bool = True) -> dict:
    yes_price, no_price = _parse_prices(raw)
    is_active = raw.get("active", False)
    is_closed = raw.get("closed", False)
    status = "active" if is_active and not is_closed else "closed"

    slug = raw.get("slug") or raw.get("conditionId") or str(raw.get("id", ""))
    market_url = f"https://polymarket.com/event/{slug}" if slug else None

    category = _get_category(raw)
    topics = [category] if category else []

    return {
        "provider": "polymarket",
        "market_id": str(raw.get("id", "")),
        "question": raw.get("question", ""),
        "probability": yes_price,
        "yes_price": yes_price,
        "no_price": no_price,
        "volume": _safe_float(raw.get("volumeNum") or raw.get("volume")),
        "status": status,
        "updated_at": raw.get("endDateIso") or datetime.now(timezone.utc).isoformat(),
        "event_title": raw.get("groupItemTitle") or raw.get("title"),
        "market_url": market_url,
        "expiry_time": raw.get("endDateIso"),
        "data_source": "live_api",
        "clob_token_id": _extract_clob_token(raw),
        "event_ticker": raw.get("conditionId"),  # use conditionId as event_ticker for Poly
        "topics": topics,
        "raw_json": raw if store_raw else {},
    }


# ---------------------------------------------------------------------------
# Gamma API scan
# ---------------------------------------------------------------------------

def scan_all_polymarket_markets(
    max_scan: int = 700_000,
    store_raw: bool = True,
) -> int:
    """
    Paginate ALL Polymarket gamma markets ordered by volume desc.
    Bulk-upserts into tracked_markets in batches.
    Returns total markets processed.
    """
    from src.repository import bulk_upsert_kalshi_markets  # handles clob_token_id too

    total = 0
    offset = 0
    batch: list[dict] = []

    logger.info(f"Phase 1: scanning Polymarket gamma API (up to {max_scan:,} markets)…")

    with httpx.Client(timeout=30) as client:
        while offset < max_scan:
            try:
                resp = client.get(
                    f"{GAMMA_BASE}/markets",
                    params={
                        "limit": PAGE_SIZE,
                        "offset": offset,
                        "order": "volumeNum",
                        "ascending": "false",
                    },
                )
                resp.raise_for_status()
                page = resp.json()
            except Exception as e:
                logger.warning(f"Gamma API error at offset={offset}: {e}")
                time.sleep(2)
                # retry once
                try:
                    resp = client.get(
                        f"{GAMMA_BASE}/markets",
                        params={"limit": PAGE_SIZE, "offset": offset, "order": "volumeNum", "ascending": "false"},
                    )
                    page = resp.json()
                except Exception as e2:
                    logger.error(f"Retry failed at offset={offset}: {e2}")
                    break

            if not isinstance(page, list) or not page:
                logger.info(f"Empty page at offset={offset}, scan complete")
                break

            for raw in page:
                if raw.get("id"):
                    batch.append(_normalize(raw, store_raw=store_raw))

            if len(batch) >= _BATCH_SIZE:
                bulk_upsert_kalshi_markets(batch)
                total += len(batch)
                batch = []

            offset += PAGE_SIZE

            if offset % 50000 == 0:
                logger.info(f"  Progress: {offset:,} scanned, {total:,} stored so far…")

            if len(page) < PAGE_SIZE:
                break  # last page

            time.sleep(_DELAY)

    # Flush remaining batch
    if batch:
        from src.repository import bulk_upsert_kalshi_markets
        bulk_upsert_kalshi_markets(batch)
        total += len(batch)

    logger.info(f"Phase 1 complete: {total:,} Polymarket markets upserted")
    return total


# ---------------------------------------------------------------------------
# CLOB price history
# ---------------------------------------------------------------------------

def fetch_clob_history(clob_token: str, client: httpx.Client) -> list[dict]:
    """
    Fetch full price history for a CLOB token.
    Two passes: daily (max interval) + hourly (last 30 days).
    """
    def _get(params: dict) -> list:
        try:
            resp = client.get(f"{CLOB_BASE}/prices-history", params=params, timeout=20)
            resp.raise_for_status()
            return resp.json().get("history") or []
        except Exception as e:
            logger.debug(f"CLOB fetch failed {params}: {e}")
            return []

    daily  = _get({"market": clob_token, "interval": "max", "fidelity": 1440})
    hourly = _get({"market": clob_token, "interval": "1m",  "fidelity": 60})

    # Merge: hourly fills recent detail, daily fills older history
    hourly_ts = {pt["t"] for pt in hourly}
    combined = hourly + [pt for pt in daily if pt["t"] not in hourly_ts]
    combined.sort(key=lambda pt: pt["t"])
    return combined


def fetch_candles_for_polymarket(
    min_volume: float = 1000.0,
    max_markets: int = 500_000,
    active_only: bool = False,
) -> int:
    """
    Phase 2: fetch CLOB history for all Polymarket markets with volume >= min_volume.
    Returns total new price_history rows inserted.
    """
    from src.db import get_conn
    from src.repository import bulk_insert_price_history
    import sqlite3

    logger.info(f"Phase 2: fetching CLOB history (min_volume=${min_volume:,.0f})…")

    status_cond = "AND status = 'active'" if active_only else ""
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(f"""
            SELECT market_id, clob_token_id, volume
            FROM tracked_markets
            WHERE provider = 'polymarket'
              AND clob_token_id IS NOT NULL
              AND clob_token_id != ''
              AND COALESCE(volume, 0) >= ?
              {status_cond}
            ORDER BY COALESCE(volume, 0) DESC
            LIMIT ?
        """, (min_volume, max_markets)).fetchall()

    markets = [(r["market_id"], r["clob_token_id"], r["volume"]) for r in rows]
    logger.info(f"  {len(markets):,} markets qualify for CLOB history fetch")

    total_rows = 0
    with httpx.Client(timeout=30) as client:
        for i, (market_id, clob_token, volume) in enumerate(markets):
            history = fetch_clob_history(clob_token, client)

            if not history:
                logger.debug(f"No CLOB history for {market_id}")
                time.sleep(_CLOB_DELAY)
                continue

            ph_rows = [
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

            inserted = bulk_insert_price_history(ph_rows)
            total_rows += inserted

            if (i + 1) % 500 == 0:
                logger.info(
                    f"  Progress: {i+1:,}/{len(markets):,} markets, "
                    f"{total_rows:,} rows total"
                )

            time.sleep(_CLOB_DELAY)

    logger.info(f"Phase 2 complete: {total_rows:,} price_history rows inserted for Polymarket")
    return total_rows


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run_polymarket_backfill(
    scan_markets: bool = True,
    fetch_candles: bool = True,
    max_scan: int = 700_000,
    min_volume: float = 1000.0,
    store_raw: bool = True,
    active_only: bool = False,
) -> dict:
    from src.db import init_db
    init_db()

    result: dict = {}

    if scan_markets:
        n = scan_all_polymarket_markets(max_scan=max_scan, store_raw=store_raw)
        result["markets_scanned"] = n
        # Auto-classify newly discovered markets
        try:
            from src.classify_markets import run_full_classification
            classify_result = run_full_classification(dry_run=False)
            result["classification"] = classify_result
        except Exception as e:
            logger.warning(f"Auto-classification failed: {e}")

    if fetch_candles:
        rows = fetch_candles_for_polymarket(min_volume=min_volume, active_only=active_only)
        result["price_rows_inserted"] = rows

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Full Polymarket backfill")
    parser.add_argument("--no-scan",       action="store_true", help="Skip Phase 1 market scan")
    parser.add_argument("--no-candles",    action="store_true", help="Skip Phase 2 CLOB history")
    parser.add_argument("--max-scan",      type=int,   default=700_000, help="Max markets to scan")
    parser.add_argument("--min-volume",    type=float, default=1000.0,  help="Min volume for CLOB history")
    parser.add_argument("--no-raw-json",   action="store_true", help="Don't store raw_json (saves DB space)")
    parser.add_argument("--active-only",   action="store_true", help="Only fetch CLOB history for active markets")
    args = parser.parse_args()

    result = run_polymarket_backfill(
        scan_markets=not args.no_scan,
        fetch_candles=not args.no_candles,
        max_scan=args.max_scan,
        min_volume=args.min_volume,
        store_raw=not args.no_raw_json,
        active_only=args.active_only,
    )
    print(result)


if __name__ == "__main__":
    main()
