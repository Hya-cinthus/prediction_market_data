import logging
import time
from datetime import datetime, timezone

import httpx

from src.discovery import discover_all_markets
from src.market_identity import group_similar_markets
from src.providers.kalshi import KALSHI_BASE, KalshiProvider, RANKED_SERIES, _get_headers, _normalize
from src.providers.polymarket import PolymarketProvider
from src.repository import (
    bulk_insert_price_history,
    bulk_upsert_kalshi_markets,
    get_latest_markets,
    insert_snapshot,
    upsert_discovered_market,
    upsert_market,
)
from src.topics import classify_market, market_matches_enabled_topics

logger = logging.getLogger(__name__)


def run_discovery_job() -> dict:
    """
    Discover candidate markets from all providers, classify topics,
    group similar questions, and save/update tracked_markets.
    """
    timestamp = datetime.now(timezone.utc).isoformat()

    markets = discover_all_markets(limit_per_topic=10)
    grouped = group_similar_markets(markets)

    by_topic: dict[str, int] = {}
    saved = 0
    for m in grouped:
        for t in m.get("matched_topics", []):
            by_topic[t] = by_topic.get(t, 0) + 1
        try:
            upsert_discovered_market(m)
            saved += 1
        except Exception as e:
            logger.error(f"Discovery: failed to save {m.get('provider')}:{m.get('market_id')}: {e}")

    summary = {
        "total_discovered": len(markets),
        "total_saved": saved,
        "by_topic": by_topic,
        "timestamp": timestamp,
    }
    logger.info(f"Discovery job complete: {summary}")
    return summary


def run_snapshot_job() -> dict:
    """
    Refresh price data for tracked markets and insert new snapshots.
    Fetches fresh data from providers; falls back to mocked data on error.
    """
    timestamp = datetime.now(timezone.utc).isoformat()

    # Load all currently tracked markets
    tracked = get_latest_markets(limit=500)
    tracked_keys = {(m["provider"], m["market_id"]) for m in tracked}

    # Fetch fresh from all providers
    fresh_all: list[dict] = []
    provider_errors: dict[str, str] = {}
    for provider_cls in [KalshiProvider, PolymarketProvider]:
        try:
            markets = provider_cls().fetch_markets()
            fresh_all.extend(markets)
        except Exception as e:
            provider_errors[provider_cls.name] = str(e)
            logger.error(f"{provider_cls.__name__} fetch failed: {e}")

    fresh_by_key = {(m["provider"], m["market_id"]): m for m in fresh_all}

    refreshed = 0
    snapshotted = 0

    # Update and snapshot existing tracked markets where fresh data is available
    for tm in tracked:
        key = (tm["provider"], tm["market_id"])
        fresh = fresh_by_key.get(key)
        if fresh:
            fresh["topics"] = classify_market(fresh.get("question", ""), fresh.get("event_title"))
            try:
                upsert_market(fresh)
                insert_snapshot(fresh)
                refreshed += 1
                snapshotted += 1
            except Exception as e:
                logger.error(f"Snapshot: failed to save {key}: {e}")

    # Also track and snapshot any new topic-relevant markets not yet in DB
    for m in fresh_all:
        key = (m["provider"], m["market_id"])
        if key not in tracked_keys and market_matches_enabled_topics(m.get("question", ""), m.get("event_title")):
            m["topics"] = classify_market(m.get("question", ""), m.get("event_title"))
            try:
                upsert_market(m)
                insert_snapshot(m)
                snapshotted += 1
            except Exception as e:
                logger.error(f"Snapshot: failed to save new market {key}: {e}")

    summary = {
        "total_tracked": len(tracked),
        "total_refreshed": refreshed,
        "total_snapshotted": snapshotted,
        "provider_errors": provider_errors,
        "timestamp": timestamp,
    }
    logger.info(f"Snapshot job complete: {summary}")
    return summary


def run_kalshi_ranked_snapshot() -> dict:
    """
    Fast snapshot of RANKED_SERIES Kalshi markets (~20 requests, < 10s).
    Upserts current market data and inserts price_history rows.
    Suitable for frequent polling (every 5-10 minutes).
    """
    timestamp = datetime.now(timezone.utc)
    ts_int = int(timestamp.timestamp())
    ph_rows: list[dict] = []
    market_count = 0

    try:
        with httpx.Client(headers=_get_headers(), timeout=30) as client:
            for series_ticker, category in RANKED_SERIES:
                params: dict = {"limit": 1000, "status": "open", "series_ticker": series_ticker}
                try:
                    resp = client.get(f"{KALSHI_BASE}/markets", params=params)
                    resp.raise_for_status()
                    batch = resp.json().get("markets", [])
                    for m in batch:
                        if not m.get("series_ticker"):
                            m["series_ticker"] = series_ticker
                        m["category"] = category
                    normalized = [_normalize(m) for m in batch]
                    if normalized:
                        bulk_upsert_kalshi_markets(normalized)
                        for n in normalized:
                            yes_price = n.get("yes_price") or n.get("probability")
                            if yes_price is not None:
                                ph_rows.append({
                                    "provider": "kalshi",
                                    "market_id": n["market_id"],
                                    "ts": ts_int,
                                    "yes_price": yes_price,
                                    "no_price": n.get("no_price"),
                                    "volume": n.get("volume"),
                                })
                        market_count += len(normalized)
                except Exception as e:
                    logger.warning(f"Kalshi ranked snapshot: failed {series_ticker}: {e}")
                    if "429" in str(e):
                        time.sleep(5)  # back off on rate limit
                time.sleep(0.4)
    except Exception as e:
        logger.error(f"Kalshi ranked snapshot failed: {e}")

    inserted = bulk_insert_price_history(ph_rows) if ph_rows else 0

    summary = {
        "markets": market_count,
        "price_history_rows": inserted,
        "timestamp": timestamp.isoformat(),
    }
    logger.info(f"Kalshi ranked snapshot: {summary}")
    return summary
