import json
import logging
from datetime import datetime, timezone

from src.config import POLYMARKET_BASE_URL
from src.providers.base import BaseProvider
from src.topics import market_matches_enabled_topics

logger = logging.getLogger(__name__)

_FALLBACK: list[dict] = [
    {
        "provider": "polymarket",
        "market_id": "poly-fed-001",
        "question": "Will the Fed cut rates at the May 2026 FOMC meeting?",
        "probability": 0.35,
        "yes_price": 0.35,
        "no_price": 0.65,
        "volume": 85000.0,
        "status": "active",
        "updated_at": "2026-03-20",
        "event_title": "Fed Rate Decision May 2026",
        "market_url": None,
        "expiry_time": "2026-05-10",
        "data_source": "fallback_mock",
        "raw_json": {},
    },
    {
        "provider": "polymarket",
        "market_id": "poly-recession-001",
        "question": "Will the US enter a recession in 2026?",
        "probability": 0.29,
        "yes_price": 0.29,
        "no_price": 0.71,
        "volume": 42000.0,
        "status": "active",
        "updated_at": "2026-03-20",
        "event_title": "US Macro 2026",
        "market_url": None,
        "expiry_time": "2026-12-31",
        "data_source": "fallback_mock",
        "raw_json": {},
    },
]


def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _parse_outcome_prices(raw_prices) -> tuple[float, float]:
    try:
        prices = json.loads(raw_prices) if isinstance(raw_prices, str) else (raw_prices or [])
        yes = _safe_float(prices[0] if len(prices) > 0 else None, default=0.5)
        no = _safe_float(prices[1] if len(prices) > 1 else None, default=round(1.0 - yes, 4))
        return yes, no
    except Exception:
        return 0.5, 0.5


def _extract_clob_token_id(raw: dict) -> str | None:
    """Extract the YES-outcome CLOB token ID from a gamma API market record."""
    token_ids = raw.get("clobTokenIds")
    if isinstance(token_ids, str):
        try:
            token_ids = json.loads(token_ids)
        except Exception:
            return None
    if isinstance(token_ids, list) and token_ids:
        return str(token_ids[0])
    return None


def _normalize(raw: dict) -> dict:
    yes_price, no_price = _parse_outcome_prices(raw.get("outcomePrices"))
    status = "active" if raw.get("active") and not raw.get("closed") else "closed"
    # TODO: confirm market_url field name in Polymarket gamma API response
    slug = raw.get("slug") or raw.get("conditionId") or raw.get("id", "")
    market_url = f"https://polymarket.com/event/{slug}" if slug else None
    return {
        "provider": "polymarket",
        "market_id": str(raw.get("id", "")),
        "question": raw.get("question", ""),
        "probability": yes_price,
        "yes_price": yes_price,
        "no_price": no_price,
        "volume": _safe_float(raw.get("volume") or raw.get("volumeNum")),
        "status": status,
        "updated_at": raw.get("endDateIso") or datetime.now(timezone.utc).isoformat(),
        "event_title": raw.get("groupItemTitle") or raw.get("title"),
        "market_url": market_url,
        "expiry_time": raw.get("endDateIso"),
        "data_source": "live_api",
        "clob_token_id": _extract_clob_token_id(raw),
        "raw_json": raw,
    }


class PolymarketProvider(BaseProvider):
    name = "polymarket"

    def fetch_markets(self) -> list[dict]:
        try:
            import httpx
            # TODO: add keyword-based query filter once confirmed against gamma API docs
            resp = httpx.get(
                f"{POLYMARKET_BASE_URL}/markets",
                params={"limit": 100, "active": "true", "closed": "false"},
                timeout=10,
            )
            resp.raise_for_status()
            markets = resp.json()
            if not isinstance(markets, list):
                raise ValueError(f"Unexpected response shape: {type(markets)}")
            normalized = [_normalize(m) for m in markets if m.get("id")]
            matched = [m for m in normalized if market_matches_enabled_topics(
                m["question"], m.get("event_title")
            )]
            logger.info(f"Polymarket: fetched {len(markets)} markets, {len(matched)} matched topics")
            return matched
        except Exception as e:
            logger.warning(f"Polymarket fetch failed ({type(e).__name__}: {e}), using fallback data")
            return _FALLBACK

    def search_markets_by_keywords(
        self,
        keywords: list[str],
        max_markets: int = 5000,
        include_closed: bool = True,
    ) -> list[dict]:
        """
        Search Polymarket gamma API for markets matching any of the given keywords.
        Paginates through all results. Returns normalized market dicts with clob_token_id set.
        """
        import httpx

        seen_ids: set[str] = set()
        results: list[dict] = []
        page_size = 500

        for keyword in keywords:
            offset = 0
            while len(results) < max_markets:
                params: dict = {"_q": keyword, "_limit": page_size, "offset": offset}
                if not include_closed:
                    params["active"] = "true"
                try:
                    resp = httpx.get(
                        f"{POLYMARKET_BASE_URL}/markets",
                        params=params,
                        timeout=15,
                    )
                    resp.raise_for_status()
                    batch = resp.json()
                    if not isinstance(batch, list) or not batch:
                        break
                    for raw in batch:
                        mid = str(raw.get("id", ""))
                        if mid and mid not in seen_ids:
                            seen_ids.add(mid)
                            results.append(_normalize(raw))
                    if len(batch) < page_size:
                        break  # last page
                    offset += page_size
                except Exception as e:
                    logger.warning(f"Polymarket search '{keyword}' offset={offset} failed: {e}")
                    break

        logger.info(f"Polymarket keyword search: {len(results)} unique markets found")
        return results

    def check_health(self) -> dict:
        try:
            import httpx
            resp = httpx.get(
                f"{POLYMARKET_BASE_URL}/markets",
                params={"limit": 1},
                timeout=5,
            )
            resp.raise_for_status()
            return {"provider": "polymarket", "reachable": True, "mode": "live_api"}
        except Exception as e:
            return {"provider": "polymarket", "reachable": False, "mode": "fallback_mock", "reason": str(e)}
