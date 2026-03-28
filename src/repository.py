import json
import sqlite3
from datetime import datetime, timezone

from src.db import get_conn


def bulk_insert_kalshi_trades(rows: list[dict]) -> int:
    """
    Bulk-insert Kalshi trades. Each row: {ticker, trade_id, ts, yes_price, no_price, size, taker_side}.
    Prices should already be 0-1 floats (converted from cents before calling).
    Uses INSERT OR IGNORE so re-runs are idempotent.
    Returns count of newly inserted rows.
    """
    if not rows:
        return 0
    tuples = [
        (r["ticker"], r["trade_id"], int(r["ts"]),
         r["yes_price"], r.get("no_price"), int(r.get("size") or 0), r.get("taker_side"))
        for r in rows
    ]
    with get_conn() as conn:
        cursor = conn.executemany(
            "INSERT OR IGNORE INTO kalshi_trades "
            "(ticker, trade_id, ts, yes_price, no_price, size, taker_side) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            tuples,
        )
        conn.commit()
        return cursor.rowcount


def get_kalshi_tickers() -> list[str]:
    """Return all Kalshi market_ids (= tickers) from tracked_markets."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT market_id FROM tracked_markets WHERE provider = 'kalshi' ORDER BY market_id"
        ).fetchall()
    return [r[0] for r in rows]


def get_kalshi_markets_for_backfill(min_volume: float = 0.0) -> list[tuple[str, str]]:
    """
    Return (ticker, event_ticker) pairs for tracked Kalshi markets.
    Ordered by volume descending so high-signal markets are processed first.
    min_volume: skip markets with volume below this threshold (default 0 = all).
    """
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT market_id, COALESCE(event_ticker, market_id) "
            "FROM tracked_markets WHERE provider = 'kalshi' AND (volume IS NULL OR volume >= ?) "
            "ORDER BY COALESCE(volume, 0) DESC",
            (min_volume,),
        ).fetchall()
    return [(r[0], r[1]) for r in rows]


def bulk_upsert_kalshi_markets(markets: list[dict]) -> int:
    """
    Bulk-upsert a batch of normalized Kalshi markets. Much faster than calling
    upsert_market() individually for large scans.
    Returns number of rows processed.
    """
    if not markets:
        return 0

    def _row(m: dict) -> tuple:
        topics = m.get("topics") or m.get("matched_topics") or []
        all_topics = ",".join(topics)
        primary_topic = topics[0] if topics else None
        return (
            m.get("provider"),
            m.get("market_id"),
            m.get("question"),
            None,  # canonical_question
            None,  # similarity_group
            primary_topic,
            all_topics,
            all_topics,
            m.get("status", "active"),
            m.get("probability"),
            m.get("yes_price"),
            m.get("no_price"),
            m.get("volume"),
            m.get("event_title"),
            m.get("market_url"),
            m.get("expiry_time"),
            m.get("data_source"),
            m.get("updated_at"),
            m.get("clob_token_id"),
            m.get("event_ticker"),
            json.dumps(m.get("raw_json") or {}),
        )

    sql = """
        INSERT INTO tracked_markets (
            provider, market_id, question, canonical_question, similarity_group,
            primary_topic, all_topics, topic,
            status, last_probability, yes_price, no_price, volume,
            event_title, market_url, expiry_time, data_source, updated_at,
            clob_token_id, event_ticker, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(provider, market_id) DO UPDATE SET
            question         = excluded.question,
            status           = excluded.status,
            last_probability = excluded.last_probability,
            yes_price        = excluded.yes_price,
            no_price         = excluded.no_price,
            volume           = excluded.volume,
            event_title      = excluded.event_title,
            market_url       = excluded.market_url,
            expiry_time      = excluded.expiry_time,
            data_source      = excluded.data_source,
            updated_at       = excluded.updated_at,
            event_ticker     = COALESCE(excluded.event_ticker, event_ticker),
            raw_json         = excluded.raw_json
    """
    with get_conn() as conn:
        conn.executemany(sql, [_row(m) for m in markets])
        conn.commit()
    return len(markets)


def bulk_insert_price_history(rows: list[dict]) -> int:
    """
    Bulk-insert price history rows. Each row: {provider, market_id, ts, yes_price, no_price, volume}.
    Uses INSERT OR IGNORE so re-runs are idempotent.
    Returns count of newly inserted rows.
    """
    if not rows:
        return 0
    tuples = [
        (r["provider"], r["market_id"], int(r["ts"]), r["yes_price"], r.get("no_price"), r.get("volume"))
        for r in rows
    ]
    with get_conn() as conn:
        cursor = conn.executemany(
            "INSERT OR IGNORE INTO price_history (provider, market_id, ts, yes_price, no_price, volume) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            tuples,
        )
        conn.commit()
        return cursor.rowcount


def upsert_market(market: dict) -> None:
    """Upsert a market using full extended schema. Handles missing fields gracefully."""
    topics = market.get("topics") or market.get("matched_topics") or []
    all_topics = ",".join(topics)
    primary_topic = topics[0] if topics else None

    with get_conn() as conn:
        conn.execute("""
            INSERT INTO tracked_markets (
                provider, market_id, question, canonical_question, similarity_group,
                primary_topic, all_topics, topic,
                status, last_probability, yes_price, no_price, volume,
                event_title, market_url, expiry_time, data_source, updated_at,
                clob_token_id, event_ticker, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider, market_id) DO UPDATE SET
                question           = excluded.question,
                canonical_question = COALESCE(excluded.canonical_question, canonical_question),
                similarity_group   = COALESCE(excluded.similarity_group, similarity_group),
                primary_topic      = excluded.primary_topic,
                all_topics         = excluded.all_topics,
                topic              = excluded.topic,
                status             = excluded.status,
                last_probability   = excluded.last_probability,
                yes_price          = excluded.yes_price,
                no_price           = excluded.no_price,
                volume             = excluded.volume,
                event_title        = excluded.event_title,
                market_url         = excluded.market_url,
                expiry_time        = excluded.expiry_time,
                data_source        = excluded.data_source,
                updated_at         = excluded.updated_at,
                clob_token_id      = COALESCE(excluded.clob_token_id, clob_token_id),
                event_ticker       = COALESCE(excluded.event_ticker, event_ticker),
                raw_json           = excluded.raw_json
        """, (
            market.get("provider"),
            market.get("market_id"),
            market.get("question"),
            market.get("canonical_question"),
            market.get("similarity_group"),
            primary_topic,
            all_topics,
            all_topics,  # keep legacy `topic` column in sync
            market.get("status", "active"),
            market.get("probability"),
            market.get("yes_price"),
            market.get("no_price"),
            market.get("volume"),
            market.get("event_title"),
            market.get("market_url"),
            market.get("expiry_time"),
            market.get("data_source"),
            market.get("updated_at"),
            market.get("clob_token_id"),
            market.get("event_ticker"),
            json.dumps(market.get("raw_json") or {}),
        ))
        conn.commit()


def upsert_discovered_market(market: dict) -> None:
    """Upsert a market that came from the discovery pipeline (has matched_topics, canonical_question)."""
    upsert_market(market)


def insert_snapshot(market: dict) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO market_snapshots
                (provider, market_id, probability, yes_price, no_price, volume, timestamp, data_source, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            market.get("provider"),
            market.get("market_id"),
            market.get("probability"),
            market.get("yes_price"),
            market.get("no_price"),
            market.get("volume"),
            ts,
            market.get("data_source"),
            json.dumps(market.get("raw_json") or {}),
        ))
        conn.commit()


def get_latest_markets(
    topic: str | None = None,
    provider: str | None = None,
    limit: int = 100,
) -> list[dict]:
    query = """
        SELECT provider, market_id, question, canonical_question, similarity_group,
               primary_topic, all_topics, status, last_probability,
               yes_price, no_price, volume, event_title, market_url,
               expiry_time, data_source, updated_at
        FROM tracked_markets
        WHERE 1=1
    """
    params: list = []
    if topic:
        query += " AND (all_topics LIKE ? OR primary_topic = ?)"
        params.extend([f"%{topic}%", topic])
    if provider:
        query += " AND provider = ?"
        params.append(provider)
    query += " ORDER BY COALESCE(volume, 0) DESC LIMIT ?"
    params.append(limit)

    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_market_single(provider: str, market_id: str) -> dict | None:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM tracked_markets WHERE provider = ? AND market_id = ?",
            (provider, market_id),
        ).fetchone()
    if not row:
        return None
    market = dict(row)
    try:
        market["raw_json"] = json.loads(market.get("raw_json") or "{}")
    except Exception:
        market["raw_json"] = {}
    return market


def get_market_history(provider: str, market_id: str, limit: int = 200) -> list[dict]:
    """
    Return merged time-series from price_history, market_snapshots, and (for Kalshi)
    kalshi_trades aggregated to minute-level VWAP.
    Results ordered descending by time, deduped by minute bucket.
    """
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row

        # Pull from price_history (integer epoch → ISO string)
        ph_rows = conn.execute("""
            SELECT provider, market_id,
                   yes_price AS probability, yes_price, no_price, volume,
                   datetime(ts, 'unixepoch') AS timestamp,
                   'price_history' AS data_source
            FROM price_history
            WHERE provider = ? AND market_id = ?
            ORDER BY ts DESC
            LIMIT ?
        """, (provider, market_id, limit)).fetchall()

        # Pull from market_snapshots (live/recent)
        ms_rows = conn.execute("""
            SELECT provider, market_id, probability, yes_price, no_price,
                   volume, timestamp, data_source
            FROM market_snapshots
            WHERE provider = ? AND market_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (provider, market_id, limit)).fetchall()

        # For Kalshi: also pull from kalshi_trades, aggregated to 1-min VWAP buckets
        kt_rows = []
        if provider == "kalshi":
            kt_rows = conn.execute("""
                SELECT
                    'kalshi'                            AS provider,
                    ticker                              AS market_id,
                    AVG(yes_price)                      AS probability,
                    AVG(yes_price)                      AS yes_price,
                    AVG(no_price)                       AS no_price,
                    SUM(size)                           AS volume,
                    datetime((ts / 60) * 60, 'unixepoch') AS timestamp,
                    'kalshi_trades'                     AS data_source
                FROM kalshi_trades
                WHERE ticker = ?
                GROUP BY ts / 60
                ORDER BY ts DESC
                LIMIT ?
            """, (market_id, limit)).fetchall()

    # Merge: snapshots take precedence, then price_history, then kalshi_trades
    seen_buckets: set[str] = set()
    merged: list[dict] = []

    for row in [dict(r) for r in ms_rows]:
        bucket = (row.get("timestamp") or "")[:16]
        seen_buckets.add(bucket)
        merged.append(row)

    for row in [dict(r) for r in ph_rows]:
        bucket = (row.get("timestamp") or "")[:16]
        if bucket not in seen_buckets:
            seen_buckets.add(bucket)
            merged.append(row)

    for row in [dict(r) for r in kt_rows]:
        bucket = (row.get("timestamp") or "")[:16]
        if bucket not in seen_buckets:
            seen_buckets.add(bucket)
            merged.append(row)

    merged.sort(key=lambda r: r.get("timestamp") or "", reverse=True)
    return merged[:limit]


def get_latest_snapshot(provider: str, market_id: str) -> dict | None:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("""
            SELECT id, provider, market_id, probability, yes_price, no_price, volume, timestamp, data_source
            FROM market_snapshots
            WHERE provider = ? AND market_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
        """, (provider, market_id)).fetchone()
    return dict(row) if row else None


def get_markets_by_topic(topic: str, limit: int = 100) -> list[dict]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT provider, market_id, question, primary_topic, all_topics,
                   status, last_probability, yes_price, no_price, volume,
                   event_title, market_url, data_source, updated_at
            FROM tracked_markets
            WHERE all_topics LIKE ? OR primary_topic = ?
            ORDER BY updated_at DESC
            LIMIT ?
        """, (f"%{topic}%", topic, limit)).fetchall()
    return [dict(r) for r in rows]


def get_cross_provider_groups(limit: int = 50) -> list[dict]:
    """Return similarity groups that have markets from more than one provider."""
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT
                similarity_group,
                COUNT(*)                          AS market_count,
                COUNT(DISTINCT provider)          AS provider_count,
                GROUP_CONCAT(DISTINCT provider)   AS providers,
                MIN(question)                     AS sample_question
            FROM tracked_markets
            WHERE similarity_group IS NOT NULL
            GROUP BY similarity_group
            ORDER BY provider_count DESC, market_count DESC
            LIMIT ?
        """, (limit,)).fetchall()
    return [dict(r) for r in rows]
