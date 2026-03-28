# Prediction Market Data Service

A lightweight local service that fetches, stores, and exposes prediction market data from Kalshi and Polymarket.

## Purpose

- Discover and track prediction markets relevant to merger deals, Iran conflict, and Fed decisions
- Persist market data and price history to a local SQLite database
- Run two background jobs: discovery (find markets) and snapshot (refresh prices)
- Expose data via a REST API for exploration and debugging

## Architecture

```
src/
  config.py          — environment-based settings
  topics.py          — topic definitions, keyword matching, relevance scoring
  market_identity.py — question normalization and similarity grouping
  debug_utils.py     — safe serialization and response cleanup helpers
  db.py              — SQLite schema init and migration
  repository.py      — all read/write functions for SQLite
  discovery.py       — candidate market discovery from providers
  jobs.py            — run_discovery_job() and run_snapshot_job()
  scheduler.py       — two background threads (snapshot + discovery)
  app.py             — FastAPI app with lifespan startup wiring
  api/
    routes.py        — all API endpoints
  providers/
    base.py          — BaseProvider interface
    kalshi.py        — Kalshi provider (real API + fallback)
    polymarket.py    — Polymarket provider (public API + fallback)

data/
  markets.db         — SQLite database (auto-created on startup)
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # adjust if needed
```

## Running

```bash
source .venv/bin/activate
uvicorn src.app:app --reload
```

Open the dashboard at **http://localhost:8000/ui/**

The REST API remains available at its existing paths (`/health`, `/markets`, etc.).

On startup:
1. SQLite database is created/migrated at `data/markets.db`
2. Snapshot job starts running every 60 seconds
3. Discovery job starts running every 15 minutes (5s delayed start)

## Two Jobs

### Discovery job (`run_discovery_job`)
- Calls each provider's `fetch_markets()` to get a broad candidate set
- Scores and filters candidates using topic keywords
- Limits to 10 markets per topic per provider
- Groups similar questions across providers (similarity_group)
- Upserts results into `tracked_markets`

Trigger manually: `POST /jobs/discovery`

### Snapshot job (`run_snapshot_job`)
- Loads all tracked markets from SQLite
- Fetches fresh prices from each provider
- Upserts updated data into `tracked_markets`
- Inserts a new row into `market_snapshots` for each market

Trigger manually: `POST /jobs/snapshot`

## How Markets Are Selected

Markets are selected if their `question` or `event_title` contains at least one keyword from an enabled topic. Relevance scoring weights question hits (+2) higher than title hits (+1). Discovery limits results to the top 10 per topic per provider.

## Similarity Grouping

After discovery, `group_similar_markets()` normalizes questions (lowercase, strip punctuation, collapse whitespace) and groups them if the first 30 characters of one normalized question appear in another. This surfaces cross-provider coverage of the same event.

## Fallback Mock Behavior

Both providers attempt real API calls. If a call fails (or Kalshi has no API key), the provider returns a small set of hardcoded fallback records marked with `data_source = "fallback_mock"`. Live data is marked `data_source = "live_api"`.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Service status |
| GET | `/health` | Health (DB + scheduler state) |
| GET | `/topics` | Enabled topics and keywords |
| GET | `/markets` | Latest tracked markets (`?topic=`, `?provider=`, `?limit=`, `?grouped=true`) |
| GET | `/markets/groups` | Cross-provider similarity groups |
| GET | `/markets/{provider}/{market_id}` | Single market + latest snapshot |
| GET | `/markets/{provider}/{market_id}/history` | Snapshot history (`?limit=`, `?order=asc\|desc`) |
| GET | `/jobs/status` | Scheduler state and last run times |
| POST | `/jobs/discovery` | Manually trigger discovery |
| POST | `/jobs/snapshot` | Manually trigger snapshot |
| GET | `/providers/status` | Provider reachability and mode |

### Quick examples

```bash
curl http://localhost:8000/markets
curl "http://localhost:8000/markets?topic=fed_decision&grouped=true"
curl http://localhost:8000/markets/groups
curl http://localhost:8000/markets/kalshi/kalshi-merger-001
curl http://localhost:8000/markets/kalshi/kalshi-merger-001/history
curl http://localhost:8000/jobs/status
curl -X POST http://localhost:8000/jobs/discovery
curl -X POST http://localhost:8000/jobs/snapshot
curl http://localhost:8000/providers/status
```

## API Keys

- **Kalshi**: set `KALSHI_BASE_URL` and `KALSHI_API_KEY` in `.env`. Without a key, fallback mocked data is used.
- **Polymarket**: no key required — the public gamma API is used.

## Data Storage

SQLite at `data/markets.db` with two tables:

- **tracked_markets** — one row per (provider, market_id), upserted on each job run. Includes canonical_question, similarity_group, topic classification, prices, and metadata.
- **market_snapshots** — append-only time series; one row per market per snapshot job run.

## Enabled Topics (default)

| Topic | Keywords |
|-------|----------|
| merger_deals | merger, acquisition, takeover, deal close, m&a |
| iran_conflict | iran, strike, conflict, war, escalation |
| fed_decision | fed, fomc, rate cut, rate hike, powell, interest rates |

Configure via `ENABLED_TOPICS` env var (comma-separated).

## Known Limitations

- Kalshi API field names (`yes_ask`, `ticker`, `title`, etc.) need verification against their live v2 schema — TODOs are marked in `providers/kalshi.py`
- Polymarket is fetched without server-side keyword filtering — all 100 active markets are pulled and filtered locally
- Similarity grouping is prefix-based and will miss paraphrased questions
- Topic matching is keyword-only — no semantic understanding
- Snapshot rows are not pruned — history grows unbounded
- No pagination on `/markets` history

## Frontend Dashboard

Served at `/ui/` directly from FastAPI — no separate build step or npm required.

**Pages:**
| Page | Description |
|------|-------------|
| Dashboard | Health, scheduler state, provider mode, market counts by topic |
| Markets | Filterable table with topic/provider/limit/grouped controls; click any row to open detail |
| Groups | Cross-provider similarity groups from `GET /markets/groups` |
| Topics | Each enabled topic with keyword list and tracked market count |
| Jobs | Scheduler state, provider status, manual trigger buttons with JSON result display |
| Market Detail | Full metadata, latest snapshot, probability-over-time line chart |

**Stack:** Alpine.js (reactivity) + Chart.js (history chart) + Tailwind CDN — all via CDN, no build step.

**Frontend / backend connection:** Both served from the same FastAPI process. The frontend calls `/health`, `/markets`, `/topics`, etc. directly from the browser. No CORS configuration needed.

## Next Steps

- Add real-time updates (WebSocket or SSE polling)
- Frontend: pagination on markets table
- Real historical backfill from Polymarket's CLOB API
- Better market mapping (Kalshi ticker → human-readable event)
- Alerting when probability crosses a threshold
- Semantic similarity for better cross-provider grouping
