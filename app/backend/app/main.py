"""NetPulse API."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, timedelta
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST
from sqlalchemy import Integer, cast, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .checker import check_monitors, checker_loop
from .database import Base, engine, get_db
from .history import get_alerts, get_history
from .metrics import build_metrics
from .models import CheckResult, Monitor, utc_now
from .schemas import Alert, HistoryPoint, MonitorCreate, MonitorOut


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Before yield: runs at start-up. After yield: runs at shutdown."""
    Base.metadata.create_all(engine)
    checker = asyncio.create_task(checker_loop())
    yield
    checker.cancel()


app = FastAPI(title="NetPulse API", version="0.1.0", lifespan=lifespan)
Db = Annotated[Session, Depends(get_db)]  # "give me a database session"


def describe(db: Session, monitor: Monitor) -> MonitorOut:
    """Join a monitor with its latest result and its 24-hour uptime."""
    latest = db.scalar(
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor.id)
        .order_by(CheckResult.checked_at.desc())
        .limit(1)
    )
    uptime = db.scalar(
        select(func.avg(cast(CheckResult.is_up, Integer)) * 100).where(
            CheckResult.monitor_id == monitor.id,
            CheckResult.checked_at >= utc_now() - timedelta(hours=24),
        )
    )
    if latest is None:
        status, checked_at = "pending", None
    else:
        status = "up" if latest.is_up else "down"
        checked_at = latest.checked_at
        if checked_at.tzinfo is None:  # SQLite drops the time zone; it is UTC
            checked_at = checked_at.replace(tzinfo=UTC)

    return MonitorOut(
        id=monitor.id,
        name=monitor.name,
        type=monitor.type,
        target=monitor.target,
        status=status,
        response_ms=latest.response_ms if latest else None,
        uptime_24h=round(float(uptime), 1) if uptime is not None else None,
        ssl_days_left=latest.ssl_days_left if latest else None,
        last_checked_at=checked_at,
        error=latest.error if latest else None,
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/monitors")
def list_monitors(db: Db) -> list[MonitorOut]:
    monitors = db.scalars(select(Monitor).order_by(Monitor.id))
    return [describe(db, monitor) for monitor in monitors]


@app.post("/api/monitors", status_code=201)
def add_monitor(data: MonitorCreate, background: BackgroundTasks, db: Db) -> MonitorOut:
    monitor = Monitor(name=data.name, type=data.type.value, target=data.target)
    db.add(monitor)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "A monitor with this name already exists")
    # First check right after the reply, without waiting for the next cycle.
    background.add_task(check_monitors, monitor.id)
    return describe(db, monitor)


@app.delete("/api/monitors/{monitor_id}", status_code=204)
def delete_monitor(monitor_id: int, db: Db) -> None:
    monitor = db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(404, "Monitor not found")
    db.execute(delete(CheckResult).where(CheckResult.monitor_id == monitor_id))
    db.delete(monitor)
    db.commit()


@app.get("/metrics")
def metrics(db: Db) -> Response:
    return Response(build_metrics(list_monitors(db)), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/monitors/{monitor_id}/history")
def monitor_history(monitor_id: int, db: Db) -> list[HistoryPoint]:
    if db.get(Monitor, monitor_id) is None:
        raise HTTPException(404, "Monitor not found")
    return get_history(db, monitor_id)


@app.get("/api/alerts")
def list_alerts(db: Db) -> list[Alert]:
    return get_alerts(db)
