import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.api.routes import router
from src.config import DISCOVERY_INTERVAL_MINUTES, SNAPSHOT_INTERVAL_SECONDS
from src.db import init_db
from src import scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.start_scheduler(
        snapshot_interval=SNAPSHOT_INTERVAL_SECONDS,
        discovery_interval=DISCOVERY_INTERVAL_MINUTES * 60,
    )
    yield
    scheduler.stop_scheduler()


app = FastAPI(title="Prediction Market Data Service", lifespan=lifespan)
app.include_router(router)
app.mount("/ui", StaticFiles(directory="src/static", html=True), name="ui")
