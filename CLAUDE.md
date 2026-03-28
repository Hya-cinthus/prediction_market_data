# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A prediction market data service built with FastAPI and async SQLAlchemy. The project fetches data from external prediction market providers, stores it, and exposes it via a REST API.

## Setup

```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Running the Server

```bash
source .venv/bin/activate
uvicorn src.api.main:app --reload
```

## Architecture

```
src/
  api/        # FastAPI route handlers and app entrypoint
  jobs/       # Background jobs / scheduled data fetching tasks
  providers/  # Clients for external prediction market APIs (e.g. Polymarket, Manifold)
  topics/     # Domain logic for market topics/categories
config/       # YAML or .env configuration files
data/         # Local data storage (SQLite databases, CSV, etc.)
```

**Key design patterns:**
- `providers/` fetches raw data from external APIs using `httpx` (async)
- `jobs/` orchestrates periodic fetching and persists results via SQLAlchemy async sessions
- `api/` exposes the stored data via FastAPI endpoints
- Configuration loaded via `pydantic-settings` (supports `.env` files)

## Dependencies

- **FastAPI** + **uvicorn** — HTTP server and routing
- **SQLAlchemy (asyncio)** + **aiosqlite** — async ORM with SQLite backend
- **httpx** — async HTTP client for provider API calls
- **pydantic-settings** — environment/config management
- **cryptography** — for any signing or token verification needs
