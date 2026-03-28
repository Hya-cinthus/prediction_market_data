import json
from pathlib import Path

SNAPSHOT_PATH = Path("data/markets_snapshot.json")


def save_markets(markets: list[dict]) -> None:
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(markets, indent=2))


def load_markets() -> list[dict]:
    if not SNAPSHOT_PATH.exists():
        return []
    return json.loads(SNAPSHOT_PATH.read_text())
