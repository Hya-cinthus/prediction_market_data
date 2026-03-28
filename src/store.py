from src.models.market import Market

markets: list[Market] = [
    Market(
        id="merger-001",
        provider="sample",
        question="Will the proposed merger close by end of Q2 2026?",
        probability=0.62,
        updated_at="2026-03-20",
    ),
    Market(
        id="fed-001",
        provider="sample",
        question="Will the Fed cut rates at the May 2026 FOMC meeting?",
        probability=0.35,
        updated_at="2026-03-20",
    ),
]
