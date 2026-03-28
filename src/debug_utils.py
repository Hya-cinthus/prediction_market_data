import json


def truncate_raw_json(market: dict, max_len: int = 500) -> dict:
    """Return a copy of the market dict with raw_json replaced by a truncated preview."""
    result = {k: v for k, v in market.items() if k != "raw_json"}
    raw = market.get("raw_json")
    if raw is not None:
        try:
            serialized = json.dumps(raw) if isinstance(raw, dict) else str(raw)
        except Exception:
            serialized = str(raw)
        if len(serialized) > max_len:
            result["raw_json_preview"] = serialized[:max_len] + "..."
        else:
            result["raw_json_preview"] = serialized
    return result


def safe_serialize(obj) -> object:
    """Recursively convert an object to JSON-safe types."""
    if isinstance(obj, dict):
        return {k: safe_serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [safe_serialize(v) for v in obj]
    if isinstance(obj, (int, float, str, bool, type(None))):
        return obj
    return str(obj)


def format_provider_error(provider: str, error: Exception) -> dict:
    return {
        "provider": provider,
        "error_type": type(error).__name__,
        "error_message": str(error),
    }
