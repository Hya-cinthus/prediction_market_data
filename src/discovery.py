import logging

from src.providers.kalshi import KalshiProvider
from src.providers.polymarket import PolymarketProvider
from src.topics import classify_market, score_market_relevance

logger = logging.getLogger(__name__)


def _process_candidates(markets: list[dict], provider_name: str, limit_per_topic: int) -> list[dict]:
    """
    Score, deduplicate, and limit candidates to limit_per_topic per matched topic.
    Returns discovery records (not full market dicts — these go to tracked_markets).
    """
    seen_ids: set[str] = set()
    topic_counts: dict[str, int] = {}
    results: list[dict] = []

    # Sort by descending relevance score so best matches fill topic slots first
    def _total_score(m: dict) -> float:
        return sum(score_market_relevance(m.get("question", ""), m.get("event_title")).values())

    for m in sorted(markets, key=_total_score, reverse=True):
        mid = m.get("market_id", "")
        if not mid or mid in seen_ids:
            continue
        seen_ids.add(mid)

        q = m.get("question", "")
        event_title = m.get("event_title")
        matched_topics = classify_market(q, event_title)
        if not matched_topics:
            continue

        # Check if any matched topic still has room
        if not any(topic_counts.get(t, 0) < limit_per_topic for t in matched_topics):
            continue

        for t in matched_topics:
            topic_counts[t] = topic_counts.get(t, 0) + 1

        scores = score_market_relevance(q, event_title)
        results.append({
            "provider": provider_name,
            "market_id": mid,
            "question": q,
            "matched_topics": matched_topics,
            "relevance_score": sum(scores.values()),
            "data_source": m.get("data_source", "unknown"),
            "probability": m.get("probability"),
            "yes_price": m.get("yes_price"),
            "no_price": m.get("no_price"),
            "volume": m.get("volume"),
            "status": m.get("status"),
            "updated_at": m.get("updated_at"),
            "event_title": event_title,
            "market_url": m.get("market_url"),
            "expiry_time": m.get("expiry_time"),
            "raw_json": m.get("raw_json", {}),
        })

    return results


def discover_kalshi_markets(limit_per_topic: int = 10) -> list[dict]:
    try:
        markets = KalshiProvider().fetch_markets()
        results = _process_candidates(markets, "kalshi", limit_per_topic)
        logger.info(f"Kalshi discovery: {len(results)} candidates")
        return results
    except Exception as e:
        logger.warning(f"Kalshi discovery failed: {e}")
        return []


def discover_polymarket_markets(limit_per_topic: int = 10) -> list[dict]:
    try:
        markets = PolymarketProvider().fetch_markets()
        results = _process_candidates(markets, "polymarket", limit_per_topic)
        logger.info(f"Polymarket discovery: {len(results)} candidates")
        return results
    except Exception as e:
        logger.warning(f"Polymarket discovery failed: {e}")
        return []


def discover_all_markets(limit_per_topic: int = 10) -> list[dict]:
    return discover_kalshi_markets(limit_per_topic) + discover_polymarket_markets(limit_per_topic)
