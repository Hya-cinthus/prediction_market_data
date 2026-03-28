import logging
from datetime import datetime, timezone

import httpx

from src.config import KALSHI_API_KEY, KALSHI_BASE_URL
from src.providers.base import BaseProvider
from src.topics import market_matches_enabled_topics

logger = logging.getLogger(__name__)

# Correct Kalshi API base URL
KALSHI_BASE = "https://api.elections.kalshi.com/trade-api/v2"

# Curated high-signal series with category labels — the only series we fetch for ranking.
# Keeping this list focused avoids 429 rate limits and keeps response time < 3s.
RANKED_SERIES: list[tuple[str, str]] = [
    # (series_ticker, display_category)
    # ── Macro / Economics ─────────────────────────────────────────────────
    ("KXRECSSNBER",  "Economics-Fed"),  # Recession (NBER definition)
    ("KXCPI",        "Economics-Fed"),  # US CPI monthly
    ("KXGDP",        "Economics"),      # US GDP quarterly
    ("KXPCE",        "Economics-Fed"),  # PCE inflation
    ("KXUNEMPLOY",   "Economics"),      # Unemployment rate
    ("KXFEDDISSENT", "Economics-Fed"),  # Fed dissent votes
    ("KXFED",        "Economics-Fed"),  # Fed funds rate
    ("KXFOMC",       "Economics-Fed"),  # FOMC decision
    # ── Financials ────────────────────────────────────────────────────────
    ("KXNASDAQ100Y", "Economics"),  # Nasdaq-100 yearly range
    ("KXINXW",       "Economics"),  # S&P 500 weekly range
    ("10Y2Y",        "Economics"),  # Treasury spread 10Y-2Y
    # ── Crypto ────────────────────────────────────────────────────────────
    ("KXBTCMAXD",    "Crypto"),     # BTC daily max
    ("KXBTCD",       "Crypto"),     # BTC daily above/below
    ("KXBTC",        "Crypto"),     # BTC general
    ("KXETH",        "Crypto"),     # Ethereum range
    # ── Politics / Policy ─────────────────────────────────────────────────
    ("KXTARIFFSC",   "Politics-US"),    # Tariffs
    ("KXGABBARDOUT", "Politics-US"),    # Cabinet/personnel
    ("KXDOGE",       "Politics-US"),    # DOGE / govt efficiency
    ("KXPRESNOMR",   "Politics-US"),    # Presidential nominations (Republican)
    ("KXPRESNOMD",   "Politics-US"),    # Presidential nominations (Democrat)
    ("KXPRESPERSON", "Politics-US"),    # Presidential person markets
    # ── Companies / M&A ───────────────────────────────────────────────────
    ("KXTECHLAYOFF", "Technology"),     # Tech layoffs
    # ── Sports (high-volume) ──────────────────────────────────────────────
    ("KXMARMAD",     "Sports-NBA"),     # March Madness NCAA basketball
    ("KXNBA",        "Sports-NBA"),     # NBA regular season / playoffs
    ("KXNBAMVP",     "Sports-NBA"),     # NBA MVP award
    ("KXNHL",        "Sports-Hockey"),  # NHL
    ("KXPGATOUR",    "Sports-Golf"),    # PGA Tour golf
    ("KXSB",         "Sports-NFL"),     # Super Bowl
    ("KXMLB",        "Sports-Baseball"), # MLB baseball
    ("KXALIENSB4",   "Geopolitics"),    # Alien disclosure before 2026
    ("KXALIENS",     "Geopolitics"),    # Alien disclosure
]

_FALLBACK: list[dict] = [
    {
        "provider": "kalshi",
        "market_id": "kalshi-merger-001",
        "question": "Will the proposed merger close by end of Q2 2026?",
        "probability": 0.62,
        "yes_price": 0.62,
        "no_price": 0.38,
        "volume": 5000.0,
        "status": "active",
        "updated_at": "2026-03-20",
        "event_title": "Merger Deals",
        "market_url": None,
        "expiry_time": "2026-06-30",
        "data_source": "fallback_mock",
        "raw_json": {},
    },
    {
        "provider": "kalshi",
        "market_id": "kalshi-iran-001",
        "question": "Will the US impose new sanctions on Iran before July 2026?",
        "probability": 0.47,
        "yes_price": 0.47,
        "no_price": 0.53,
        "volume": 3200.0,
        "status": "active",
        "updated_at": "2026-03-20",
        "event_title": "Iran Geopolitics",
        "market_url": None,
        "expiry_time": "2026-07-01",
        "data_source": "fallback_mock",
        "raw_json": {},
    },
]


def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _normalize(raw: dict) -> dict:
    """Normalize a raw Kalshi market dict to our standard format."""
    last_price = _safe_float(raw.get("last_price_dollars"), default=0.5)
    prev_price = _safe_float(raw.get("previous_price_dollars"), default=last_price)
    yes_ask = _safe_float(raw.get("yes_ask_dollars"), default=last_price)
    no_ask = _safe_float(raw.get("no_ask_dollars"), default=round(1.0 - yes_ask, 4))
    yes_bid = _safe_float(raw.get("yes_bid_dollars"), default=0.0)
    no_bid = _safe_float(raw.get("no_bid_dollars"), default=0.0)
    volume = _safe_float(raw.get("volume_fp"), default=0.0)
    volume_24h = _safe_float(raw.get("volume_24h_fp"), default=0.0)
    open_interest = _safe_float(raw.get("open_interest_fp"), default=0.0)

    ticker = raw.get("ticker", "")
    event_ticker = raw.get("event_ticker", "") or ticker
    market_url = f"https://kalshi.com/markets/{ticker}" if ticker else None

    close_time = raw.get("close_time") or raw.get("expiration_time")
    return {
        "provider": "kalshi",
        "market_id": ticker,
        "question": raw.get("title", ""),
        "probability": last_price,
        "yes_price": yes_ask,
        "no_price": no_ask,
        "volume": volume,
        "volume_24h": volume_24h,
        "open_interest": open_interest,
        "price_change_24h": round(last_price - prev_price, 4),
        "yes_bid": yes_bid,
        "no_bid": no_bid,
        "status": raw.get("status", "unknown"),
        "updated_at": close_time or datetime.now(timezone.utc).isoformat(),
        "event_title": raw.get("event_title") or raw.get("category", ""),
        "market_url": market_url,
        "expiry_time": close_time,
        "close_time": close_time,          # explicit for ranking table
        "series_ticker": raw.get("series_ticker", ""),
        "event_ticker": event_ticker,      # for candlestick API path
        "category": raw.get("category", ""),   # filled in by fetch_top_markets
        "data_source": "live_api",
        "raw_json": raw,
    }


def _normalize_legacy(raw: dict) -> dict:
    """Legacy normalizer for fetch_markets() using old field names."""
    yes_price = _safe_float(raw.get("yes_ask") or raw.get("last_price"), default=0.5)
    no_price = round(1.0 - yes_price, 4)
    return {
        "provider": "kalshi",
        "market_id": raw.get("ticker", ""),
        "question": raw.get("title", ""),
        "probability": yes_price,
        "yes_price": yes_price,
        "no_price": no_price,
        "volume": _safe_float(raw.get("volume")),
        "status": raw.get("status", "unknown"),
        "updated_at": raw.get("close_time") or datetime.now(timezone.utc).isoformat(),
        "event_title": raw.get("event_title") or raw.get("category"),
        "market_url": raw.get("market_url"),
        "expiry_time": raw.get("expiration_time") or raw.get("close_time"),
        "data_source": "live_api",
        "raw_json": raw,
    }


def _get_headers() -> dict:
    if KALSHI_API_KEY:
        return {"Authorization": f"Bearer {KALSHI_API_KEY}"}
    return {}


def _fetch_markets_for_series(client: httpx.Client, series_ticker: str) -> list[dict]:
    """Fetch all open markets for a given series ticker using cursor pagination."""
    markets = []
    cursor = None
    while True:
        params: dict = {"limit": 1000, "status": "open", "series_ticker": series_ticker}
        if cursor:
            params["cursor"] = cursor
        try:
            resp = client.get(f"{KALSHI_BASE}/markets", params=params)
            resp.raise_for_status()
            data = resp.json()
            batch = data.get("markets", [])
            # Attach series_ticker to each market for downstream use
            for m in batch:
                if not m.get("series_ticker"):
                    m["series_ticker"] = series_ticker
            markets.extend(batch)
            cursor = data.get("cursor")
            if not cursor or not batch:
                break
        except Exception as e:
            logger.warning(f"Kalshi: failed to fetch series {series_ticker}: {e}")
            break
    return markets


def _fetch_series_for_category(client: httpx.Client, category: str) -> list[str]:
    """Return a list of series tickers for a category."""
    tickers = []
    cursor = None
    # Cap at 3 pages (3000 series) per category to keep it fast
    pages = 0
    while pages < 3:
        params: dict = {"limit": 1000, "category": category}
        if cursor:
            params["cursor"] = cursor
        try:
            resp = client.get(f"{KALSHI_BASE}/series", params=params)
            resp.raise_for_status()
            data = resp.json()
            batch = data.get("series", [])
            tickers.extend(s.get("ticker", "") for s in batch if s.get("ticker"))
            cursor = data.get("cursor")
            pages += 1
            if not cursor or not batch:
                break
        except Exception as e:
            logger.warning(f"Kalshi: failed to fetch series for category {category}: {e}")
            break
    return tickers


class KalshiProvider(BaseProvider):
    name = "kalshi"

    def fetch_markets(self) -> list[dict]:
        if not KALSHI_API_KEY:
            logger.info("Kalshi: no API key configured, using fallback data")
            return _FALLBACK
        try:
            resp = httpx.get(
                f"{KALSHI_BASE}/markets",
                headers=_get_headers(),
                params={"limit": 100, "status": "open"},
                timeout=10,
            )
            resp.raise_for_status()
            markets = resp.json().get("markets", [])
            normalized = [_normalize_legacy(m) for m in markets if m.get("ticker")]
            matched = [m for m in normalized if market_matches_enabled_topics(
                m["question"], m.get("event_title")
            )]
            logger.info(f"Kalshi: fetched {len(markets)} markets, {len(matched)} matched topics")
            return matched
        except Exception as e:
            logger.warning(f"Kalshi fetch failed ({type(e).__name__}: {e}), using fallback data")
            return _FALLBACK

    def fetch_top_markets(self, limit: int = 200) -> list[dict]:
        """
        Fetch and rank top Kalshi markets by volume using only the curated RANKED_SERIES list.
        ~20 targeted requests, typically completes in 2-4 seconds.
        """
        all_markets: dict[str, dict] = {}

        try:
            with httpx.Client(headers=_get_headers(), timeout=30) as client:
                for series_ticker, category in RANKED_SERIES:
                    for m in _fetch_markets_for_series(client, series_ticker):
                        ticker = m.get("ticker", "")
                        if ticker and ticker not in all_markets:
                            m["category"] = category          # attach category label
                            m["series_ticker"] = series_ticker
                            all_markets[ticker] = m
        except Exception as e:
            logger.warning(f"Kalshi fetch_top_markets failed: {type(e).__name__}: {e}")
            if not all_markets:
                return []

        normalized = [_normalize(m) for m in all_markets.values() if m.get("ticker")]
        normalized.sort(key=lambda m: m.get("volume", 0.0), reverse=True)

        logger.info(
            f"Kalshi fetch_top_markets: {len(all_markets)} markets from {len(RANKED_SERIES)} series, "
            f"returning top {min(limit, len(normalized))}"
        )
        return normalized[:limit]

    def check_health(self) -> dict:
        try:
            resp = httpx.get(
                f"{KALSHI_BASE}/markets",
                headers=_get_headers(),
                params={"limit": 1},
                timeout=5,
            )
            resp.raise_for_status()
            return {"provider": "kalshi", "reachable": True, "mode": "live_api"}
        except Exception as e:
            return {"provider": "kalshi", "reachable": False, "mode": "fallback_mock", "reason": str(e)}
