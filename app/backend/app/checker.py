"""Background checker: checks every monitor, saves the results, repeats."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from sqlalchemy import delete, select

from .checks import run_check
from .config import CHECK_INTERVAL_SECONDS, RESULT_RETENTION_DAYS
from .database import SessionLocal
from .models import CheckResult, Monitor, utc_now

logger = logging.getLogger("uvicorn.error")


def check_monitors(monitor_id: int | None = None) -> None:
    """Check one monitor, or all of them when no id is given."""
    query = select(Monitor.id, Monitor.type, Monitor.target)
    if monitor_id is not None:
        query = query.where(Monitor.id == monitor_id)
    with SessionLocal() as db:
        monitors = db.execute(query).all()

    # The slow network work runs in parallel, with no database session open.
    with ThreadPoolExecutor(max_workers=10) as pool:
        outcomes = list(pool.map(lambda m: run_check(m.type, m.target), monitors))

    with SessionLocal() as db:
        # A monitor may have been deleted while its check was running.
        existing_ids = set(db.scalars(select(Monitor.id)))
        for monitor, outcome in zip(monitors, outcomes):
            if monitor.id in existing_ids:
                db.add(CheckResult(monitor_id=monitor.id, **vars(outcome)))
        oldest = utc_now() - timedelta(days=RESULT_RETENTION_DAYS)
        db.execute(delete(CheckResult).where(CheckResult.checked_at < oldest))
        db.commit()


async def checker_loop() -> None:
    """Run check_monitors every CHECK_INTERVAL_SECONDS, for ever."""
    while True:
        try:
            await asyncio.to_thread(check_monitors)
        except Exception:
            logger.exception("Check cycle failed, will try again")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
