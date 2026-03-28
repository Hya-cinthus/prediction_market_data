"""
Kalshi historical data backfill.

Phase 1 — Full market scan:
    Paginates ALL Kalshi markets (open + closed) and upserts to tracked_markets.
    Gives complete contract coverage for cross-sectional analysis.
    Works without an API key.

Phase 2 — Daily candlestick history:
    For every tracked Kalshi market, fetches all available daily OHLC candles via
      GET /series/{event_ticker}/markets/{ticker}/candlesticks?period_interval=1440
    No API key required. Returns close price, volume, open interest per day.
    Candles stored in price_history (provider='kalshi', market_id=ticker).

CLI:
    python -m src.kalshi_backfill [--no-scan] [--no-candles] [--max-tickers N] [--dry-run]
"""

import argparse
import logging
import time

import httpx

from src.providers.kalshi import KALSHI_BASE, _get_headers, _normalize
from src.repository import (
    bulk_insert_price_history,
    bulk_upsert_kalshi_markets,
    get_kalshi_markets_for_backfill,
)

logger = logging.getLogger(__name__)

# Delay between requests — unauthenticated Kalshi has moderate rate limits
_DELAY = 0.35
_RETRY_DELAYS = [1, 3, 8]

# Fetch candles from 2020-01-01 so we always capture full history
_CANDLE_START_TS = 1577836800  # 2020-01-01 UTC


def _get(client: httpx.Client, url: str, params: dict) -> dict | None:
    """GET with exponential back-off on 429. Returns parsed JSON or None on failure."""
    for attempt, backoff in enumerate([0] + _RETRY_DELAYS):
        if backoff:
            time.sleep(backoff)
        try:
            resp = client.get(url, params=params)
            if resp.status_code == 429:
                logger.debug(f"429 on {url}, attempt {attempt + 1}")
                continue
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                continue
            logger.debug(f"HTTP {e.response.status_code} on {url}")
            return None
        except Exception as e:
            logger.debug(f"Request error on {url}: {e}")
            if attempt == len(_RETRY_DELAYS):
                return None
    return None


# ---------------------------------------------------------------------------
# Phase 1 — Market scan
# ---------------------------------------------------------------------------

def scan_all_kalshi_markets(
    client: httpx.Client,
    statuses: tuple[str, ...] = ("open", "closed"),
    dry_run: bool = False,
) -> int:
    """
    Paginate all Kalshi markets and upsert to tracked_markets.
    Returns total number of markets processed.
    """
    total = 0
    for status in statuses:
        cursor = None
        page = 0
        logger.info(f"Kalshi scan: fetching {status} markets...")
        while True:
            params: dict = {"limit": 1000, "status": status}
            if cursor:
                params["cursor"] = cursor

            data = _get(client, f"{KALSHI_BASE}/markets", params)
            if data is None:
                logger.warning(f"Kalshi scan: aborting {status} scan at page {page}")
                break

            batch = data.get("markets", [])
            if not batch:
                break

            if not dry_run:
                normalized = [_normalize(m) for m in batch]
                bulk_upsert_kalshi_markets(normalized)

            total += len(batch)
            page += 1
            cursor = data.get("cursor")

            if page % 10 == 0:
                logger.info(f"  {status}: page {page}, {total} markets so far")

            if not cursor:
                break

            time.sleep(_DELAY)

        logger.info(f"Kalshi scan: {status} complete — {total} total markets")

    return total


# ---------------------------------------------------------------------------
# Phase 2 — Daily candlestick history
# ---------------------------------------------------------------------------

def fetch_candles_for_market(
    client: httpx.Client,
    ticker: str,
    event_ticker: str,
    end_ts: int,
) -> list[dict]:
    """
    Fetch all available daily (period_interval=1440) candlesticks for one market.
    Returns list of price_history row dicts.
    """
    data = _get(
        client,
        f"{KALSHI_BASE}/series/{event_ticker}/markets/{ticker}/candlesticks",
        {"period_interval": 1440, "start_ts": _CANDLE_START_TS, "end_ts": end_ts},
    )
    if not data:
        return []

    rows = []
    for c in data.get("candlesticks", []):
        ts = c.get("end_period_ts")
        if not ts:
            continue

        price = c.get("price") or {}
        # Prefer close > mean > previous
        yes_price_str = (
            price.get("close_dollars")
            or price.get("mean_dollars")
            or price.get("previous_dollars")
        )
        if yes_price_str is None:
            continue

        try:
            yes_price = float(yes_price_str)
        except (TypeError, ValueError):
            continue

        volume_str = c.get("volume_fp", "0")
        try:
            volume = float(volume_str)
        except (TypeError, ValueError):
            volume = 0.0

        rows.append({
            "provider": "kalshi",
            "market_id": ticker,
            "ts": int(ts),
            "yes_price": yes_price,
            "no_price": round(1.0 - yes_price, 6),
            "volume": volume,
        })

    return rows


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run_kalshi_backfill(
    scan_markets: bool = True,
    fetch_candles: bool = True,
    max_tickers: int | None = None,
    min_volume: float = 1.0,
    dry_run: bool = False,
) -> dict:
    """
    Full Kalshi backfill pipeline.

    Phase 1: Paginate all markets (open + closed) → tracked_markets.
    Phase 2: Fetch daily OHLC candles for each market → price_history.
    """
    import time as _time

    results: dict = {
        "markets_scanned": 0,
        "tickers_processed": 0,
        "candle_rows_inserted": 0,
        "tickers_with_data": 0,
        "errors": 0,
    }

    end_ts = int(_time.time())

    with httpx.Client(headers=_get_headers(), timeout=60) as client:

        # --- Phase 1 ---
        if scan_markets:
            logger.info("=== Kalshi Backfill Phase 1: full market scan ===")
            results["markets_scanned"] = scan_all_kalshi_markets(
                client, statuses=("open", "closed"), dry_run=dry_run
            )
            logger.info(f"Phase 1 complete: {results['markets_scanned']} markets")

        # --- Phase 2 ---
        if fetch_candles:
            logger.info("=== Kalshi Backfill Phase 2: daily candlestick history ===")
            market_pairs = get_kalshi_markets_for_backfill(min_volume=min_volume)
            if max_tickers:
                market_pairs = market_pairs[:max_tickers]

            logger.info(f"Fetching candles for {len(market_pairs)} tickers (min_volume={min_volume})...")

            for i, (ticker, event_ticker) in enumerate(market_pairs):
                try:
                    rows = fetch_candles_for_market(client, ticker, event_ticker, end_ts)
                    if rows:
                        if not dry_run:
                            inserted = bulk_insert_price_history(rows)
                            results["candle_rows_inserted"] += inserted
                        results["tickers_with_data"] += 1
                    results["tickers_processed"] += 1

                    if (i + 1) % 200 == 0:
                        logger.info(
                            f"  Progress: {i + 1}/{len(market_pairs)} tickers, "
                            f"{results['candle_rows_inserted']} rows stored, "
                            f"{results['tickers_with_data']} with data"
                        )
                except Exception as e:
                    logger.warning(f"Failed to process {ticker}: {e}")
                    results["errors"] += 1
                    results["tickers_processed"] += 1

                time.sleep(_DELAY)

            logger.info(
                f"Phase 2 complete: {results['tickers_processed']} tickers, "
                f"{results['tickers_with_data']} with data, "
                f"{results['candle_rows_inserted']} candle rows stored"
            )

    return results


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Kalshi backfill: markets + candlestick history")
    parser.add_argument("--no-scan",     action="store_true", help="Skip Phase 1 market scan")
    parser.add_argument("--no-candles",  action="store_true", help="Skip Phase 2 candlestick fetch")
    parser.add_argument("--max-tickers", type=int, default=None,  help="Limit tickers in Phase 2")
    parser.add_argument("--min-volume",  type=float, default=1.0, help="Min volume for Phase 2 (default 1.0)")
    parser.add_argument("--dry-run",     action="store_true", help="Parse but don't write to DB")
    args = parser.parse_args()

    from src.db import init_db
    init_db()

    result = run_kalshi_backfill(
        scan_markets=not args.no_scan,
        fetch_candles=not args.no_candles,
        max_tickers=args.max_tickers,
        min_volume=args.min_volume,
        dry_run=args.dry_run,
    )
    print("\n=== Kalshi Backfill Result ===")
    for k, v in result.items():
        print(f"  {k}: {v}")
