import os

DATABASE_PATH = os.environ.get("DATABASE_PATH", "data/markets.db")
SNAPSHOT_INTERVAL_SECONDS = int(os.environ.get("SNAPSHOT_INTERVAL_SECONDS", "60"))
DISCOVERY_INTERVAL_MINUTES = int(os.environ.get("DISCOVERY_INTERVAL_MINUTES", "15"))
ENABLED_TOPICS = [
    t.strip()
    for t in os.environ.get("ENABLED_TOPICS", "merger_deals,iran_conflict,fed_decision").split(",")
]
KALSHI_BASE_URL = os.environ.get("KALSHI_BASE_URL", "https://trading-api.kalshi.com/trade-api/v2")
POLYMARKET_BASE_URL = os.environ.get("POLYMARKET_BASE_URL", "https://gamma-api.polymarket.com")
KALSHI_API_KEY = os.environ.get("KALSHI_API_KEY", "")
