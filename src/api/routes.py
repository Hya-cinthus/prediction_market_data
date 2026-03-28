import os
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query

from src import scheduler
from src.config import DATABASE_PATH
from src.debug_utils import truncate_raw_json
from src.providers.kalshi import KalshiProvider
from src.providers.polymarket import PolymarketProvider
from src.repository import (
    get_cross_provider_groups,
    get_latest_markets,
    get_latest_snapshot,
    get_market_history,
    get_market_single,
    get_markets_by_topic,
)
from src.topics import get_enabled_topics

router = APIRouter()


# ---------------------------------------------------------------------------
# Root / health
# ---------------------------------------------------------------------------

@router.get("/")
def root():
    return {"status": "ok", "service": "prediction-market-data"}


@router.get("/health")
def health():
    return {
        "healthy": True,
        "db_initialized": os.path.exists(DATABASE_PATH),
        "scheduler_running": scheduler.is_running(),
    }


@router.get("/topics")
def list_topics():
    return get_enabled_topics()


_stats_cache: dict = {}
_stats_cache_ts: float = 0.0
_STATS_TTL = 30.0  # seconds


@router.get("/stats")
def get_stats():
    """Aggregate stats for dashboard: market counts, coverage, price_history rows, etc."""
    import time
    import sqlite3
    from src.db import get_conn

    global _stats_cache, _stats_cache_ts
    now = time.monotonic()
    if _stats_cache and (now - _stats_cache_ts) < _STATS_TTL:
        return _stats_cache
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        # Total tracked markets per provider
        provider_counts = {
            r["provider"]: r["cnt"]
            for r in conn.execute(
                "SELECT provider, COUNT(*) AS cnt FROM tracked_markets GROUP BY provider"
            ).fetchall()
        }
        # Kalshi breakdown by status
        kalshi_status = {
            r["status"]: r["cnt"]
            for r in conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM tracked_markets "
                "WHERE provider='kalshi' GROUP BY status"
            ).fetchall()
        }
        # Kalshi markets with any price history
        kalshi_with_history = conn.execute(
            "SELECT COUNT(DISTINCT market_id) FROM price_history WHERE provider='kalshi'"
        ).fetchone()[0]
        # Total price_history rows per provider
        ph_counts = {
            r["provider"]: r["cnt"]
            for r in conn.execute(
                "SELECT provider, COUNT(*) AS cnt FROM price_history GROUP BY provider"
            ).fetchall()
        }
        # Kalshi markets with volume > 0
        kalshi_with_volume = conn.execute(
            "SELECT COUNT(*) FROM tracked_markets WHERE provider='kalshi' AND volume > 0"
        ).fetchone()[0]
        # Top Kalshi series by market count and volume
        # Kalshi categories using primary_topic (with series prefix fallback for unclassified)
        kalshi_categories = [
            dict(r) for r in conn.execute(
                """
                SELECT
                    COALESCE(primary_topic, 'Other') AS series,
                    COUNT(*) AS market_count,
                    SUM(COALESCE(volume, 0)) AS total_volume,
                    SUM(CASE WHEN status='active' AND volume > 0 THEN 1 ELSE 0 END) AS active_markets
                FROM tracked_markets
                WHERE provider = 'kalshi'
                GROUP BY series
                ORDER BY total_volume DESC
                LIMIT 30
                """
            ).fetchall()
        ]
        # Earliest and latest price_history for Kalshi
        kalshi_ph_range = conn.execute(
            "SELECT MIN(datetime(ts,'unixepoch')), MAX(datetime(ts,'unixepoch')) "
            "FROM price_history WHERE provider='kalshi'"
        ).fetchone()

        # Total volume across both providers
        total_volume_by_provider = {
            r["provider"]: r["vol"]
            for r in conn.execute(
                "SELECT provider, SUM(COALESCE(volume, 0)) AS vol "
                "FROM tracked_markets GROUP BY provider"
            ).fetchall()
        }

        # Polymarket stats
        poly_with_history = conn.execute(
            "SELECT COUNT(DISTINCT market_id) FROM price_history WHERE provider='polymarket'"
        ).fetchone()[0]
        poly_with_volume = conn.execute(
            "SELECT COUNT(*) FROM tracked_markets WHERE provider='polymarket' AND volume > 0"
        ).fetchone()[0]
        poly_ph_range = conn.execute(
            "SELECT MIN(datetime(ts,'unixepoch')), MAX(datetime(ts,'unixepoch')) "
            "FROM price_history WHERE provider='polymarket'"
        ).fetchone()
        poly_top_categories = [
            dict(r) for r in conn.execute("""
                SELECT
                    COALESCE(primary_topic, 'Other') AS category,
                    COUNT(*) AS market_count,
                    SUM(COALESCE(volume, 0)) AS total_volume
                FROM tracked_markets
                WHERE provider = 'polymarket'
                GROUP BY category
                ORDER BY total_volume DESC
                LIMIT 20
            """).fetchall()
        ]
        poly_active = conn.execute(
            "SELECT COUNT(*) FROM tracked_markets WHERE provider='polymarket' AND status='active'"
        ).fetchone()[0]
        poly_classified = conn.execute(
            "SELECT COUNT(*) FROM tracked_markets WHERE provider='polymarket' AND primary_topic IS NOT NULL"
        ).fetchone()[0]
        kalshi_classified = conn.execute(
            "SELECT COUNT(*) FROM tracked_markets WHERE provider='kalshi' AND primary_topic IS NOT NULL"
        ).fetchone()[0]

    result = {
        "tracked_markets": provider_counts,
        "price_history_rows": ph_counts,
        "total_volume": total_volume_by_provider,
        "kalshi": {
            "by_status": kalshi_status,
            "with_volume": kalshi_with_volume,
            "with_price_history": kalshi_with_history,
            "history_range": {
                "earliest": kalshi_ph_range[0],
                "latest": kalshi_ph_range[1],
            },
            "top_categories": kalshi_categories,
        },
        "polymarket": {
            "with_volume": poly_with_volume,
            "active_markets": poly_active,
            "with_price_history": poly_with_history,
            "classified": poly_classified,
            "classification_pct": round(100.0 * poly_classified / max(provider_counts.get("polymarket", 1), 1), 1),
            "history_range": {
                "earliest": poly_ph_range[0],
                "latest": poly_ph_range[1],
            },
            "top_categories": poly_top_categories,
        },
        "kalshi_classification_pct": round(100.0 * kalshi_classified / max(provider_counts.get("kalshi", 1), 1), 1),
    }
    _stats_cache = result
    _stats_cache_ts = now
    return result


# ---------------------------------------------------------------------------
# Markets
# ---------------------------------------------------------------------------

@router.get("/markets/groups")
def get_market_groups():
    """Return similarity groups, highlighting cross-provider matches."""
    return get_cross_provider_groups(limit=100)


@router.get("/markets/series")
def list_kalshi_series(
    min_volume: float = Query(default=100, description="Min total volume to include"),
    limit: int = Query(default=100, le=500),
):
    """Return Kalshi series with aggregate stats, ordered by total volume."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT
                SUBSTR(COALESCE(event_ticker, market_id), 1,
                    CASE WHEN INSTR(COALESCE(event_ticker, market_id), '-') > 0
                         THEN INSTR(COALESCE(event_ticker, market_id), '-') - 1
                         ELSE LENGTH(COALESCE(event_ticker, market_id)) END
                ) AS series,
                COUNT(*) AS contract_count,
                SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_count,
                SUM(CASE WHEN volume > 0 THEN 1 ELSE 0 END) AS traded_count,
                SUM(COALESCE(volume, 0)) AS total_volume,
                MAX(COALESCE(volume, 0)) AS max_contract_volume,
                AVG(CASE WHEN volume > 0 THEN last_probability END) AS avg_probability,
                MAX(expiry_time) AS latest_expiry
            FROM tracked_markets
            WHERE provider = 'kalshi'
            GROUP BY series
            HAVING total_volume >= ?
            ORDER BY total_volume DESC
            LIMIT ?
        """, (min_volume, limit)).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/polymarket-categories")
def list_polymarket_categories(
    min_volume: float = Query(default=10000, description="Min total volume"),
    limit: int = Query(default=50, le=200),
):
    """Return Polymarket categories with aggregate stats."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT
                COALESCE(primary_topic, 'Other') AS category,
                COUNT(*) AS market_count,
                SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_count,
                SUM(COALESCE(volume, 0)) AS total_volume,
                MAX(COALESCE(volume, 0)) AS max_market_volume,
                AVG(CASE WHEN status='active' AND last_probability > 0
                         THEN last_probability END) AS avg_probability
            FROM tracked_markets
            WHERE provider = 'polymarket'
            GROUP BY category
            HAVING total_volume >= ?
            ORDER BY total_volume DESC
            LIMIT ?
        """, (min_volume, limit)).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/polymarket-categories/{category}")
def get_polymarket_category_markets(
    category: str,
    min_volume: float = Query(default=0),
    limit: int = Query(default=200, le=500),
):
    """Return Polymarket markets in a given category."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT provider, market_id, question, status, last_probability,
                   yes_price, no_price, volume, event_title, expiry_time, market_url
            FROM tracked_markets
            WHERE provider = 'polymarket'
              AND COALESCE(primary_topic, 'Other') = ?
              AND COALESCE(volume, 0) >= ?
            ORDER BY COALESCE(volume, 0) DESC
            LIMIT ?
        """, (category, min_volume, limit)).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/series/{series_ticker}")
def get_series_markets(
    series_ticker: str,
    limit: int = Query(default=200, le=1000),
):
    """Return all markets in a given Kalshi series."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT provider, market_id, question, status, last_probability,
                   yes_price, no_price, volume, event_ticker, expiry_time, market_url, updated_at
            FROM tracked_markets
            WHERE provider = 'kalshi'
              AND (event_ticker LIKE ? OR market_id LIKE ?)
            ORDER BY COALESCE(volume, 0) DESC
            LIMIT ?
        """, (f"{series_ticker}%", f"{series_ticker}%", limit)).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/ranking")
def get_ranking(
    provider: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
    min_volume: float = Query(default=0),
):
    """
    Live ranking of markets by volume across providers.
    For Kalshi: does a live API scan (not just tracked_markets).
    For Polymarket: returns from tracked_markets sorted by volume.
    """
    results: list[dict] = []

    include_kalshi = provider is None or provider.lower() == "kalshi"
    include_polymarket = provider is None or provider.lower() == "polymarket"

    # --- Kalshi: live scan ---
    if include_kalshi:
        try:
            kalshi_markets = KalshiProvider().fetch_top_markets(limit=500)
            results.extend(kalshi_markets)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Ranking: Kalshi fetch failed: {e}")

    # --- Polymarket: from tracked markets, sorted by volume ---
    if include_polymarket:
        try:
            import sqlite3
            from src.db import get_conn
            poly_filters = "WHERE provider='polymarket'"
            poly_params: list = []
            if category:
                poly_filters += " AND (primary_topic LIKE ? OR event_title LIKE ?)"
                poly_params.extend([f"%{category}%", f"%{category}%"])
            if min_volume > 0:
                poly_filters += " AND COALESCE(volume, 0) >= ?"
                poly_params.append(min_volume)
            poly_params.append(500)
            with get_conn() as conn:
                conn.row_factory = sqlite3.Row
                poly_rows = conn.execute(f"""
                    SELECT market_id, question, status, last_probability, yes_price,
                           no_price, volume, event_title, market_url, expiry_time,
                           primary_topic, updated_at
                    FROM tracked_markets {poly_filters}
                    ORDER BY COALESCE(volume, 0) DESC
                    LIMIT ?
                """, poly_params).fetchall()
            for m in poly_rows:
                m = dict(m)
                results.append({
                    "provider": "polymarket",
                    "market_id": m.get("market_id", ""),
                    "question": m.get("question", ""),
                    "category": m.get("primary_topic") or m.get("event_title") or "",
                    "probability": m.get("last_probability") or 0.0,
                    "yes_price": m.get("yes_price") or 0.0,
                    "no_price": m.get("no_price") or 0.0,
                    "volume": m.get("volume") or 0.0,
                    "volume_24h": 0.0,
                    "open_interest": 0.0,
                    "price_change_24h": 0.0,
                    "market_url": m.get("market_url"),
                    "close_time": m.get("expiry_time") or m.get("updated_at"),
                    "status": m.get("status", "unknown"),
                    "series_ticker": "",
                })
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Ranking: Polymarket fetch failed: {e}")

    # Apply category filter
    if category:
        cat_lower = category.lower()
        results = [
            m for m in results
            if cat_lower in (m.get("category") or "").lower()
        ]

    # Apply min_volume filter
    if min_volume > 0:
        results = [m for m in results if (m.get("volume") or 0.0) >= min_volume]

    # Sort by volume descending
    results.sort(key=lambda m: m.get("volume") or 0.0, reverse=True)

    # Trim to limit and add rank
    results = results[:limit]
    for i, m in enumerate(results, start=1):
        m["rank"] = i

    return results


@router.get("/markets")
def get_markets(
    topic: str | None = Query(default=None),
    category: str | None = Query(default=None, description="Filter by primary_topic category"),
    provider: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
    grouped: bool = Query(default=False),
):
    if topic:
        markets = get_markets_by_topic(topic, limit=limit)
    elif category:
        import sqlite3
        from src.db import get_conn
        with get_conn() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT provider, market_id, question, status, last_probability,
                       yes_price, no_price, volume, event_title, event_ticker,
                       expiry_time, market_url, primary_topic, updated_at, clob_token_id,
                       similarity_group, data_source
                FROM tracked_markets
                WHERE primary_topic = ?
                  AND COALESCE(volume, 0) > 0
                ORDER BY COALESCE(volume, 0) DESC
                LIMIT ?
            """, (category, limit)).fetchall()
        markets = [dict(r) for r in rows]
    else:
        markets = get_latest_markets(topic=None, provider=provider, limit=limit)

    if not grouped:
        return markets

    # Group by similarity_group for cross-provider comparison
    groups: dict = defaultdict(list)
    for m in markets:
        sg = m.get("similarity_group") or "__ungrouped__"
        groups[sg].append(m)
    return [{"similarity_group": k, "markets": v} for k, v in groups.items()]


@router.get("/markets/categories")
def get_categories_overview(
    min_volume: float = Query(default=0.0, description="Minimum total volume"),
):
    """Combined category breakdown across both providers."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT
                COALESCE(primary_topic, 'Other') AS category,
                provider,
                COUNT(*) AS market_count,
                SUM(COALESCE(volume, 0)) AS total_volume,
                SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_count,
                AVG(CASE WHEN status = 'active' THEN COALESCE(last_probability, 0.5) END) AS avg_prob
            FROM tracked_markets
            GROUP BY category, provider
            HAVING total_volume >= ?
            ORDER BY total_volume DESC
        """, (min_volume,)).fetchall()
    # Merge across providers
    merged: dict = {}
    for r in rows:
        cat = r["category"]
        if cat not in merged:
            merged[cat] = {"category": cat, "market_count": 0, "total_volume": 0.0,
                           "active_count": 0, "by_provider": {}}
        merged[cat]["market_count"] += r["market_count"]
        merged[cat]["total_volume"] += r["total_volume"]
        merged[cat]["active_count"] += r["active_count"] or 0
        merged[cat]["by_provider"][r["provider"]] = {
            "market_count": r["market_count"],
            "total_volume": r["total_volume"],
        }
    result = sorted(merged.values(), key=lambda x: -x["total_volume"])
    return result


@router.get("/markets/category-stats")
def get_category_stats(
    hours: int = Query(default=24, ge=1, le=168, description="Recent activity window"),
):
    """Per-category stats including recent trading activity from price_history."""
    import sqlite3
    from src.db import get_conn
    hours_sec = hours * 3600
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        # Category totals with active market stats
        cats = conn.execute("""
            SELECT
                COALESCE(primary_topic, 'Other') AS category,
                COUNT(*) AS total_markets,
                SUM(CASE WHEN status='active' THEN 1 ELSE 0 END) AS active_markets,
                SUM(COALESCE(volume, 0)) AS total_volume,
                AVG(CASE WHEN status='active' THEN COALESCE(last_probability, 0.5) END) AS avg_active_prob
            FROM tracked_markets
            GROUP BY category
            ORDER BY total_volume DESC
        """).fetchall()

        # Recent price history activity per category (last N hours)
        recent = conn.execute("""
            SELECT
                COALESCE(m.primary_topic, 'Other') AS category,
                COUNT(DISTINCT ph.market_id) AS markets_with_data,
                AVG(ph.yes_price) AS avg_recent_prob,
                COUNT(*) AS data_points
            FROM price_history ph
            JOIN tracked_markets m ON ph.provider=m.provider AND ph.market_id=m.market_id
            WHERE (strftime('%s','now') - ph.ts) <= ?
            GROUP BY category
        """, (hours_sec,)).fetchall()

    recent_map = {r["category"]: dict(r) for r in recent}
    result = []
    for c in cats:
        row = dict(c)
        r = recent_map.get(row["category"], {})
        row["recent_markets"] = r.get("markets_with_data", 0)
        row["recent_avg_prob"] = round(r.get("avg_recent_prob", 0) or 0, 4)
        row["recent_data_points"] = r.get("data_points", 0)
        result.append(row)
    return result


@router.get("/markets/prob-distribution")
def get_prob_distribution(
    provider: str | None = Query(default=None),
    min_volume: float = Query(default=1000.0),
):
    """Histogram of current probability values for active markets."""
    import sqlite3
    from src.db import get_conn
    prov_cond = "AND provider = ?" if provider else ""
    params: list = [min_volume]
    if provider:
        params.append(provider)
    with get_conn() as conn:
        rows = conn.execute(f"""
            SELECT CAST(ROUND(COALESCE(last_probability, 0) * 10) AS INTEGER) AS bucket,
                   COUNT(*) AS cnt
            FROM tracked_markets
            WHERE status = 'active'
              AND COALESCE(volume, 0) >= ?
              {prov_cond}
            GROUP BY bucket
            ORDER BY bucket
        """, params).fetchall()
    # Return 0-10 buckets (0%...100% in 10% increments)
    result = {str(i): 0 for i in range(11)}
    for bucket, cnt in rows:
        if 0 <= bucket <= 10:
            result[str(bucket)] = cnt
    return result


@router.get("/markets/expiring")
def get_expiring_markets(
    days: int = Query(default=7, ge=1, le=30, description="Markets expiring within N days"),
    provider: str | None = Query(default=None),
    min_volume: float = Query(default=0),
    limit: int = Query(default=50, le=200),
):
    """Markets expiring soon, sorted by expiry time."""
    import sqlite3
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        prov_cond = "AND provider = ?" if provider else ""
        vol_cond = "AND COALESCE(volume, 0) >= ?" if min_volume > 0 else ""
        params: list = []
        if provider:
            params.append(provider)
        if min_volume > 0:
            params.append(min_volume)
        params.append(limit)
        rows = conn.execute(f"""
            SELECT provider, market_id, question, status, last_probability,
                   yes_price, no_price, volume, expiry_time, market_url, primary_topic
            FROM tracked_markets
            WHERE status = 'active'
              AND expiry_time IS NOT NULL
              AND expiry_time != ''
              AND expiry_time > strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
              AND expiry_time < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '+{days} days')
              {prov_cond}
              {vol_cond}
            ORDER BY expiry_time ASC
            LIMIT ?
        """, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/trending")
def get_trending(
    provider: str | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168, description="Lookback hours"),
    limit: int = Query(default=50, le=200),
    min_volume: float = Query(default=0.0),
):
    """Markets with largest probability change in the last N hours."""
    import sqlite3
    from src.db import get_conn
    hours_sec = hours * 3600
    prov_cond = "AND ph.provider = ?" if provider else ""
    params: list = [hours_sec]
    if provider:
        params.append(provider)  # for recent_markets prov_cond
    vol_cond = "AND COALESCE(m.volume, 0) >= ?" if min_volume > 0 else ""
    params.extend([hours_sec * 2])
    if min_volume > 0:
        params.append(min_volume)
    params.append(limit)
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        # Efficient: find markets with recent data, then get their last 2 points
        rows = conn.execute(f"""
            WITH recent_markets AS (
                -- markets that have data in the last N hours
                SELECT DISTINCT provider, market_id
                FROM price_history ph
                WHERE (strftime('%s','now') - ts) <= ?
                {prov_cond}
            ),
            last_two AS (
                -- last 2 data points per qualifying market
                SELECT ph.provider, ph.market_id, ph.yes_price, ph.ts,
                       ROW_NUMBER() OVER (PARTITION BY ph.provider, ph.market_id ORDER BY ph.ts DESC) AS rn
                FROM price_history ph
                JOIN recent_markets rm ON ph.provider=rm.provider AND ph.market_id=rm.market_id
                WHERE (strftime('%s','now') - ph.ts) <= ?
            )
            SELECT l1.provider, l1.market_id,
                   l1.yes_price AS current_prob,
                   l2.yes_price AS prior_prob,
                   (l1.yes_price - l2.yes_price) AS delta,
                   ABS(l1.yes_price - l2.yes_price) AS abs_delta,
                   m.question, m.volume, m.status, m.market_url,
                   NULLIF(COALESCE(m.primary_topic, NULLIF(m.event_title, '')), '') AS category
            FROM last_two l1
            JOIN last_two l2 ON l1.provider=l2.provider AND l1.market_id=l2.market_id AND l2.rn=2
            JOIN tracked_markets m ON l1.provider=m.provider AND l1.market_id=m.market_id
            WHERE l1.rn = 1
              AND ABS(l1.yes_price - l2.yes_price) > 0.01
              AND m.status = 'active'
              {vol_cond}
            ORDER BY abs_delta DESC
            LIMIT ?
        """, params).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d['delta_pct'] = round(d['delta'] * 100, 2)
        result.append(d)

    # Fetch 7-day sparkline for each trending market (prices only, no timestamps)
    if result:
        sparkline_sec = 7 * 86400
        with get_conn() as conn2:
            conn2.row_factory = sqlite3.Row
            for m in result:
                pts = conn2.execute(
                    "SELECT yes_price FROM price_history "
                    "WHERE provider=? AND market_id=? "
                    "AND (strftime('%s','now') - ts) <= ? "
                    "ORDER BY ts ASC",
                    (m["provider"], m["market_id"], sparkline_sec),
                ).fetchall()
                m["sparkline_7d"] = [round(float(r[0]), 4) for r in pts]

    return result


@router.get("/markets/search")
def search_markets(
    q: str = Query(description="Search query (question text, market_id, event_title)"),
    provider: str | None = Query(default=None),
    status: str | None = Query(default=None),
    min_volume: float = Query(default=0),
    limit: int = Query(default=50, le=200),
):
    """Full-text search across tracked_markets question, market_id, event_title."""
    import sqlite3
    from src.db import get_conn
    q_like = f"%{q}%"
    params: list = [q_like, q_like, q_like]
    filters = "WHERE (question LIKE ? OR market_id LIKE ? OR event_title LIKE ?)"
    if provider:
        filters += " AND provider = ?"
        params.append(provider)
    if status:
        filters += " AND status = ?"
        params.append(status)
    if min_volume > 0:
        filters += " AND COALESCE(volume, 0) >= ?"
        params.append(min_volume)
    params.append(limit)
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(f"""
            SELECT provider, market_id, question, status, last_probability,
                   yes_price, no_price, volume, event_title, event_ticker,
                   expiry_time, market_url, primary_topic, updated_at
            FROM tracked_markets
            {filters}
            ORDER BY COALESCE(volume, 0) DESC
            LIMIT ?
        """, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/markets/{provider}/{market_id}/related")
def get_related_markets(
    provider: str,
    market_id: str,
    limit: int = Query(default=10, le=50),
):
    """Find related markets across providers based on keyword overlap and category."""
    import sqlite3, re
    from src.db import get_conn
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        # Get the source market
        src = conn.execute(
            "SELECT question, event_title, primary_topic FROM tracked_markets WHERE provider=? AND market_id=?",
            (provider, market_id)
        ).fetchone()
        if not src:
            return []
        question = src["question"] or ""
        category = src["primary_topic"]

        # Extract key words (3+ chars, skip stop words)
        stop = {'the', 'will', 'does', 'can', 'has', 'have', 'been', 'that', 'this',
                'with', 'from', 'are', 'was', 'for', 'not', 'win', 'who', 'when',
                'what', 'end', 'year', 'before', 'after', 'any', 'first', 'than',
                'more', 'most', 'least', 'reach', 'above', 'below', 'over', 'under',
                'market', 'price', 'rate', 'rates', 'close', 'open', 'trade', 'deal',
                'there', 'their', 'these', 'those', 'which', 'where', 'while', 'under',
                'january', 'february', 'march', 'april', 'june', 'july', 'august',
                'september', 'october', 'november', 'december'}
        words = [re.sub(r'[^a-z]', '', w.lower()) for w in question.split()]
        keywords = [w for w in words
                    if len(w) >= 6 and w not in stop and not re.match(r'^20\d{2}$', w)][:4]

        results_by_id: dict = {}

        # 1. Keyword-based related markets
        if keywords:
            like_clauses = " OR ".join(["question LIKE ?" for _ in keywords])
            params: list = [f"%{w}%" for w in keywords]
            params.extend([provider, market_id, limit * 2])
            rows = conn.execute(f"""
                SELECT provider, market_id, question, status, last_probability,
                       yes_price, volume, expiry_time, primary_topic
                FROM tracked_markets
                WHERE ({like_clauses})
                  AND NOT (provider=? AND market_id=?)
                  AND COALESCE(volume, 0) > 0
                ORDER BY COALESCE(volume, 0) DESC
                LIMIT ?
            """, params).fetchall()
            for r in rows:
                results_by_id[r["provider"] + "|" + r["market_id"]] = dict(r)

        # 2. Same-category markets (fill up if not enough keyword matches)
        if category and len(results_by_id) < limit:
            remaining = limit * 2 - len(results_by_id)
            cat_rows = conn.execute("""
                SELECT provider, market_id, question, status, last_probability,
                       yes_price, volume, expiry_time, primary_topic
                FROM tracked_markets
                WHERE primary_topic = ?
                  AND NOT (provider=? AND market_id=?)
                  AND COALESCE(volume, 0) > 0
                ORDER BY COALESCE(volume, 0) DESC
                LIMIT ?
            """, (category, provider, market_id, remaining)).fetchall()
            for r in cat_rows:
                key = r["provider"] + "|" + r["market_id"]
                if key not in results_by_id:
                    results_by_id[key] = dict(r)

    # Sort by volume, deduplicate, trim
    result = sorted(results_by_id.values(), key=lambda x: x.get("volume") or 0, reverse=True)
    return result[:limit]


@router.get("/markets/{provider}/{market_id}/history")
def get_history(
    provider: str,
    market_id: str,
    limit: int = Query(default=500, le=50000),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
):
    rows = get_market_history(provider=provider, market_id=market_id, limit=limit)
    if order == "asc":
        rows = list(reversed(rows))
    return rows


@router.get("/markets/{provider}/{market_id}/history.csv")
def get_history_csv(
    provider: str,
    market_id: str,
    limit: int = Query(default=50000, le=200000),
):
    """Download market price history as CSV."""
    import csv
    import io
    from fastapi.responses import StreamingResponse

    rows = get_market_history(provider=provider, market_id=market_id, limit=limit)
    rows = list(reversed(rows))  # oldest first

    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=["timestamp", "yes_price", "no_price", "probability", "volume", "data_source"],
        extrasaction="ignore",
    )
    writer.writeheader()
    writer.writerows(rows)
    buf.seek(0)

    safe_id = market_id[:40].replace("/", "-").replace("\\", "-")
    filename = f"{provider}_{safe_id}_history.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/markets/{provider}/{market_id}")
def get_market(provider: str, market_id: str):
    market = get_market_single(provider, market_id)
    if not market:
        raise HTTPException(status_code=404, detail="Market not found")
    market = truncate_raw_json(market)
    market["latest_snapshot"] = get_latest_snapshot(provider, market_id)
    return market


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

@router.get("/jobs/status")
def jobs_status():
    return scheduler.get_state()


@router.post("/jobs/discovery")
def trigger_discovery():
    from src.jobs import run_discovery_job
    return run_discovery_job()


@router.post("/jobs/snapshot")
def trigger_snapshot():
    from src.jobs import run_snapshot_job
    return run_snapshot_job()


@router.post("/jobs/kalshi-snapshot")
def trigger_kalshi_snapshot():
    """Quick snapshot of RANKED_SERIES markets + price_history update."""
    from src.jobs import run_kalshi_ranked_snapshot
    return run_kalshi_ranked_snapshot()


@router.post("/jobs/backfill")
def trigger_backfill(
    max_scan: int = Query(default=200_000, ge=500, le=500_000, description="Max markets to scan"),
):
    from src.backfill import run_backfill
    return run_backfill(max_scan=max_scan, dry_run=False)


@router.post("/jobs/classify-markets")
def trigger_classify_markets(
    dry_run: bool = Query(default=False, description="Preview changes without writing"),
):
    """Run keyword-based category classifier on Polymarket markets with NULL primary_topic."""
    from src.classify_markets import run_full_classification
    return run_full_classification(dry_run=dry_run)


@router.post("/jobs/polymarket-backfill")
def trigger_polymarket_backfill(
    scan: bool = Query(default=True, description="Phase 1: scan all markets"),
    candles: bool = Query(default=True, description="Phase 2: fetch CLOB price history"),
    max_scan: int = Query(default=700_000, ge=500, description="Max markets to scan"),
    min_volume: float = Query(default=1000.0, description="Min volume for CLOB history"),
    store_raw: bool = Query(default=False, description="Store raw_json (uses more disk)"),
    active_only: bool = Query(default=False, description="Only fetch CLOB history for active markets"),
):
    from src.polymarket_backfill import run_polymarket_backfill
    return run_polymarket_backfill(
        scan_markets=scan,
        fetch_candles=candles,
        max_scan=max_scan,
        min_volume=min_volume,
        store_raw=store_raw,
        active_only=active_only,
    )


@router.post("/jobs/kalshi-backfill")
def trigger_kalshi_backfill(
    scan: bool = Query(default=True, description="Phase 1: scan all markets"),
    candles: bool = Query(default=True, description="Phase 2: fetch daily candlestick history"),
    max_tickers: int = Query(default=0, ge=0, description="Max tickers for Phase 2 (0 = all)"),
    min_volume: float = Query(default=1.0, description="Min volume filter for Phase 2"),
):
    from src.kalshi_backfill import run_kalshi_backfill
    return run_kalshi_backfill(
        scan_markets=scan,
        fetch_candles=candles,
        max_tickers=max_tickers or None,
        min_volume=min_volume,
        dry_run=False,
    )


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

@router.get("/providers/status")
def providers_status():
    results = []
    for provider_cls in [KalshiProvider, PolymarketProvider]:
        try:
            results.append(provider_cls().check_health())
        except Exception as e:
            results.append({"provider": provider_cls.name, "reachable": False, "reason": str(e)})
    return results
