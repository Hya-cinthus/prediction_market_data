import logging
import sqlite3
from pathlib import Path

from src.config import DATABASE_PATH

logger = logging.getLogger(__name__)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
        logger.info(f"Schema migration: added {table}.{column}")


def init_db() -> None:
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        # --- tracked_markets ---
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tracked_markets (
                provider         TEXT NOT NULL,
                market_id        TEXT NOT NULL,
                question         TEXT,
                topic            TEXT,
                status           TEXT,
                last_probability REAL,
                updated_at       TEXT,
                raw_json         TEXT,
                PRIMARY KEY (provider, market_id)
            )
        """)
        # Migrate: add new columns if they don't exist
        new_tracked_cols = [
            ("canonical_question", "TEXT"),
            ("similarity_group",   "TEXT"),
            ("primary_topic",      "TEXT"),
            ("all_topics",         "TEXT"),
            ("yes_price",          "REAL"),
            ("no_price",           "REAL"),
            ("volume",             "REAL"),
            ("event_title",        "TEXT"),
            ("market_url",         "TEXT"),
            ("expiry_time",        "TEXT"),
            ("data_source",        "TEXT"),
            ("clob_token_id",      "TEXT"),  # Polymarket YES-outcome token for CLOB API
            ("event_ticker",       "TEXT"),  # Kalshi event-level ticker (for candlestick API)
        ]
        for col, col_def in new_tracked_cols:
            _add_column_if_missing(conn, "tracked_markets", col, col_def)

        # --- market_snapshots ---
        conn.execute("""
            CREATE TABLE IF NOT EXISTS market_snapshots (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                provider    TEXT NOT NULL,
                market_id   TEXT NOT NULL,
                probability REAL,
                yes_price   REAL,
                no_price    REAL,
                volume      REAL,
                timestamp   TEXT NOT NULL,
                raw_json    TEXT
            )
        """)
        _add_column_if_missing(conn, "market_snapshots", "data_source", "TEXT")

        # Index for fast history lookups (market_snapshots uses TEXT timestamps)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_snapshots_market
            ON market_snapshots(provider, market_id, timestamp DESC)
        """)

        # Indexes for tracked_markets stats/coverage queries
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_tracked_provider_volume
            ON tracked_markets(provider, volume)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_tracked_provider_status
            ON tracked_markets(provider, status)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_tracked_poly_category
            ON tracked_markets(provider, primary_topic, volume DESC)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_price_history_provider_ts
            ON price_history(provider, ts DESC)
        """)

        # --- price_history: lean bulk historical table ---
        # WITHOUT ROWID = clustered BTree on PK → fast range scans by (provider, market_id)
        # ts = Unix epoch seconds (INTEGER), no raw_json blob
        conn.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                provider    TEXT    NOT NULL,
                market_id   TEXT    NOT NULL,
                ts          INTEGER NOT NULL,
                yes_price   REAL    NOT NULL,
                no_price    REAL,
                volume      REAL,
                PRIMARY KEY (provider, market_id, ts)
            ) WITHOUT ROWID
        """)

        # --- kalshi_trades: tick-level trade history from Kalshi trades API ---
        # Prices stored as float 0-1 (cents / 100). trade_id is unique per execution.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS kalshi_trades (
                ticker      TEXT    NOT NULL,
                trade_id    TEXT    NOT NULL,
                ts          INTEGER NOT NULL,
                yes_price   REAL    NOT NULL,
                no_price    REAL,
                size        INTEGER NOT NULL,
                taker_side  TEXT,
                PRIMARY KEY (ticker, trade_id)
            ) WITHOUT ROWID
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_kalshi_trades_ts
            ON kalshi_trades(ticker, ts)
        """)

        conn.commit()
