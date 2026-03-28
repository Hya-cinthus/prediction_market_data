import re


def normalize_question(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def make_market_key(provider: str, market_id: str) -> str:
    return f"{provider}::{market_id}"


def _questions_similar(a: str, b: str) -> bool:
    """True if one normalized question is a leading substring of the other (≥20 chars)."""
    min_len = min(len(a), len(b))
    if min_len < 20:
        return False
    prefix_len = min(30, min_len)
    return a[:prefix_len] in b or b[:prefix_len] in a


def group_similar_markets(markets: list[dict]) -> list[dict]:
    """
    Add canonical_question and similarity_group fields to each market.

    Grouping heuristic:
    - Normalize question text (lowercase, strip punctuation, collapse whitespace)
    - If the first 30 chars of one normalized question appear in another, they share a group
    - Group ID is the first 50 chars of the earliest normalized question in that group
    """
    groups: dict[str, str] = {}  # normalized_question -> group_id
    result = []

    for m in markets:
        q = m.get("question", "")
        norm = normalize_question(q)

        group_id = None
        for existing_norm, gid in groups.items():
            if _questions_similar(norm, existing_norm):
                group_id = gid
                break

        if group_id is None:
            group_id = (norm[:50].strip().replace(" ", "_")) or "ungrouped"
            groups[norm] = group_id

        result.append({
            **m,
            "canonical_question": norm,
            "similarity_group": group_id,
        })

    return result
