import logging
import threading
import time
from datetime import datetime, timezone

from src.config import DISCOVERY_INTERVAL_MINUTES, SNAPSHOT_INTERVAL_SECONDS

logger = logging.getLogger(__name__)

_KALSHI_SNAPSHOT_INTERVAL = 300  # 5 minutes

_state: dict = {
    "last_snapshot_run": None,
    "last_discovery_run": None,
    "last_kalshi_snapshot_run": None,
}
_snapshot_thread: threading.Thread | None = None
_discovery_thread: threading.Thread | None = None
_kalshi_thread: threading.Thread | None = None
_running = False


def start_scheduler(
    snapshot_interval: int = SNAPSHOT_INTERVAL_SECONDS,
    discovery_interval: int = DISCOVERY_INTERVAL_MINUTES * 60,
) -> None:
    global _snapshot_thread, _discovery_thread, _kalshi_thread, _running
    _running = True

    _snapshot_thread = threading.Thread(
        target=_snapshot_loop, args=(snapshot_interval,), daemon=True, name="snapshot-scheduler"
    )
    _discovery_thread = threading.Thread(
        target=_discovery_loop, args=(discovery_interval,), daemon=True, name="discovery-scheduler"
    )
    _kalshi_thread = threading.Thread(
        target=_kalshi_snapshot_loop, args=(_KALSHI_SNAPSHOT_INTERVAL,),
        daemon=True, name="kalshi-snapshot-scheduler"
    )
    _snapshot_thread.start()
    _discovery_thread.start()
    _kalshi_thread.start()
    logger.info(
        f"Scheduler started — snapshot every {snapshot_interval}s, "
        f"discovery every {discovery_interval}s, "
        f"kalshi-snapshot every {_KALSHI_SNAPSHOT_INTERVAL}s"
    )


def stop_scheduler() -> None:
    global _running
    _running = False
    logger.info("Scheduler stopped")


def is_running() -> bool:
    return (
        (_snapshot_thread is not None and _snapshot_thread.is_alive())
        or (_discovery_thread is not None and _discovery_thread.is_alive())
        or (_kalshi_thread is not None and _kalshi_thread.is_alive())
    )


def get_state() -> dict:
    return {
        "running": is_running(),
        "last_snapshot_run": _state["last_snapshot_run"],
        "last_discovery_run": _state["last_discovery_run"],
        "last_kalshi_snapshot_run": _state["last_kalshi_snapshot_run"],
    }


def _snapshot_loop(interval_seconds: int) -> None:
    from src.jobs import run_snapshot_job
    while _running:
        try:
            result = run_snapshot_job()
            _state["last_snapshot_run"] = datetime.now(timezone.utc).isoformat()
            logger.info(f"Snapshot: {result}")
        except Exception as e:
            logger.error(f"Snapshot job failed: {e}")
        time.sleep(interval_seconds)


def _discovery_loop(interval_seconds: int) -> None:
    from src.jobs import run_discovery_job
    # Delay first discovery run slightly so the app is fully up
    time.sleep(5)
    while _running:
        try:
            result = run_discovery_job()
            _state["last_discovery_run"] = datetime.now(timezone.utc).isoformat()
            logger.info(f"Discovery: {result}")
        except Exception as e:
            logger.error(f"Discovery job failed: {e}")
        time.sleep(interval_seconds)


def _kalshi_snapshot_loop(interval_seconds: int) -> None:
    from src.jobs import run_kalshi_ranked_snapshot
    # Stagger start by 15s so it doesn't compete with the initial snapshot
    time.sleep(15)
    while _running:
        try:
            result = run_kalshi_ranked_snapshot()
            _state["last_kalshi_snapshot_run"] = datetime.now(timezone.utc).isoformat()
        except Exception as e:
            logger.error(f"Kalshi snapshot job failed: {e}")
        time.sleep(interval_seconds)
