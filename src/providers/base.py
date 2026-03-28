class BaseProvider:
    name: str = "base"

    def fetch_markets(self) -> list[dict]:
        """
        Return a list of normalized market dicts filtered to enabled topics.

        Each dict should contain:
            provider, market_id, question, probability,
            yes_price, no_price, volume, status, updated_at, raw_json,
            data_source, event_title, market_url, expiry_time
        """
        raise NotImplementedError

    def check_health(self) -> dict:
        """Return a dict with reachable (bool), mode (str), and optional reason (str)."""
        raise NotImplementedError
