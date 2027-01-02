"""Past check results, for the chart and the alert list on the dashboard."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from .models import CheckResult, Monitor, utc_now
from .schemas import Alert, HistoryPoint

HISTORY_HOURS = 24
BUCKET_SECONDS = 300  # one chart point for every 5 minutes
ALERT_LIMIT = 6


def as_utc(moment: datetime) -> datetime:
    """SQLite drops the time zone. Every stored time is UTC, so put it back."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def get_history(db: Session, monitor_id: int) -> list[HistoryPoint]:
    """Response times of the last 24 hours, averaged per 5 minutes."""
    rows = db.execute(
        select(CheckResult.checked_at, CheckResult.response_ms)
        .where(
            CheckResult.monitor_id == monitor_id,
            CheckResult.checked_at >= utc_now() - timedelta(hours=HISTORY_HOURS),
            CheckResult.response_ms.is_not(None),
        )
        .order_by(CheckResult.checked_at)
    )
    buckets: dict[int, list[float]] = {}
    for checked_at, response_ms in rows:
        bucket = int(as_utc(checked_at).timestamp()) // BUCKET_SECONDS
        buckets.setdefault(bucket, []).append(response_ms)

    return [
        HistoryPoint(
            at=datetime.fromtimestamp(bucket * BUCKET_SECONDS, UTC),
            response_ms=round(sum(values) / len(values), 1),
        )
        for bucket, values in buckets.items()
    ]


def get_alerts(db: Session) -> list[Alert]:
    """The latest moments when a monitor went down or recovered."""
    # lag() puts the previous result of the same monitor next to each result.
    previous = func.lag(CheckResult.is_up).over(
        partition_by=CheckResult.monitor_id, order_by=CheckResult.checked_at
    )
    results = select(
        CheckResult.monitor_id,
        CheckResult.checked_at,
        CheckResult.is_up,
        CheckResult.error,
        previous.label("was_up"),
    ).subquery()

    changed = results.c.is_up != results.c.was_up
    down_from_the_start = and_(results.c.was_up.is_(None), results.c.is_up.is_(False))
    rows = db.execute(
        select(Monitor.name, results.c.checked_at, results.c.is_up, results.c.error)
        .join(results, results.c.monitor_id == Monitor.id)
        .where(or_(changed, down_from_the_start))
        .order_by(results.c.checked_at.desc())
        .limit(ALERT_LIMIT)
    )
    return [
        Alert(
            monitor=name,
            status="up" if is_up else "down",
            at=as_utc(checked_at),
            error=error,
        )
        for name, checked_at, is_up, error in rows
    ]
