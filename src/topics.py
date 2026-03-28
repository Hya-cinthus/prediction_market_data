from src.config import ENABLED_TOPICS

TOPICS: dict[str, dict] = {
    "merger_deals": {
        "label": "Merger & Acquisition",
        "keywords": [
            # core terms
            "merger", "acquisition", "acquired", "acquires", "acquiring",
            "takeover", "buyout", "lbo", "leveraged buyout",
            # deal mechanics
            "deal close", "deal closes", "m&a", "tender offer",
            "shareholder vote", "shareholder approval", "hostile bid",
            "going private", "strategic review", "bid for",
            # restructuring
            "spin-off", "spinoff", "divestiture", "divests", "carve-out",
            # regulatory
            "antitrust", " ftc ", "ftc block", "ftc approv", "doj clearance", "regulatory approval",
            "competition commission", "eu approval",
        ],
    },
    "iran_conflict": {
        "label": "Iran Conflict",
        "keywords": ["iran", "strike", "conflict", "war", "escalation"],
    },
    "fed_decision": {
        "label": "Fed Decision",
        "keywords": ["fed", "fomc", "rate cut", "rate hike", "powell", "interest rates"],
    },
}


def get_enabled_topics() -> dict[str, dict]:
    return {k: v for k, v in TOPICS.items() if k in ENABLED_TOPICS}


def classify_market(question: str, event_title: str | None = None) -> list[str]:
    """Return list of matching topic IDs. Checks question and optional event_title."""
    q = question.lower()
    t = (event_title or "").lower()
    return [
        topic_id
        for topic_id, cfg in get_enabled_topics().items()
        if any(kw in q or (t and kw in t) for kw in cfg["keywords"])
    ]


def market_matches_enabled_topics(question: str, event_title: str | None = None) -> bool:
    return len(classify_market(question, event_title)) > 0


def score_market_relevance(question: str, event_title: str | None = None) -> dict:
    """
    Return a per-topic relevance score dict.
    - Question keyword hit:    +2 per keyword
    - Event title keyword hit: +1 per keyword
    - Multiple hits accumulate
    """
    q = question.lower()
    t = (event_title or "").lower()
    scores = {}
    for topic_id, cfg in get_enabled_topics().items():
        score = 0
        for kw in cfg["keywords"]:
            if kw in q:
                score += 2
            if t and kw in t:
                score += 1
        scores[topic_id] = score
    return scores
