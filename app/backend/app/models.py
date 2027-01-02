"""Database tables."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class Monitor(Base):
    """One thing to watch, such as a website or a TCP port."""

    __tablename__ = "monitors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    type: Mapped[str] = mapped_column(String(10))
    target: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class CheckResult(Base):
    """The outcome of one check of one monitor."""

    __tablename__ = "check_results"
    __table_args__ = (Index("ix_results_monitor_time", "monitor_id", "checked_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[int] = mapped_column(ForeignKey("monitors.id"))
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    is_up: Mapped[bool]
    response_ms: Mapped[float | None]
    ssl_days_left: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(String(300))


class Site(Base):
    """A site for the port check. Scanned only when its DNS holds the code."""

    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    domain: Mapped[str] = mapped_column(String(253), unique=True)
    code: Mapped[str] = mapped_column(String(32))
    ip: Mapped[str | None] = mapped_column(String(15))
    first_scan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_scan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(String(400))


class OpenPort(Base):
    """One open port. closed_at stays empty while the port is open."""

    __tablename__ = "open_ports"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    port: Mapped[int]
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
