"""API for the port check: add a site, scan it, read the report."""

import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import RESULT_RETENTION_DAYS
from .database import get_db
from .history import ALERT_LIMIT, as_utc
from .models import OpenPort, Site, utc_now
from .port_catalog import PORTS
from .port_scanner import PRACTICE_SITE, dns_name, dns_value, scan_site
from .schemas import Alert, OpenPortOut, SiteCreate, SiteOut

router = APIRouter(prefix="/api/sites", tags=["port check"])
Db = Annotated[Session, Depends(get_db)]
RISK_ORDER = ["high", "medium", "normal"]


def new_ports_query():
    """Ports that opened after the first scan, in the last few days."""
    return (
        select(OpenPort, Site.domain)
        .join(Site, Site.id == OpenPort.site_id)
        .where(
            OpenPort.opened_at > Site.first_scan_at,
            OpenPort.opened_at >= utc_now() - timedelta(days=RESULT_RETENTION_DAYS),
        )
    )


def get_port_alerts(db: Session) -> list[Alert]:
    rows = db.execute(
        new_ports_query().order_by(OpenPort.opened_at.desc()).limit(ALERT_LIMIT)
    )
    return [
        Alert(
            monitor=domain,
            status="port",
            at=as_utc(row.opened_at),
            error=f"Port {row.port} ({PORTS[row.port].service})",
        )
        for row, domain in rows
        if row.port in PORTS
    ]


def describe(db: Session, site: Site) -> SiteOut:
    """Join a site with its open ports and what we know about each port."""
    open_now = db.scalars(
        select(OpenPort).where(
            OpenPort.site_id == site.id, OpenPort.closed_at.is_(None)
        )
    )
    new_ids = {
        row.id for row, _ in db.execute(new_ports_query().where(Site.id == site.id))
    }
    ports = [
        OpenPortOut(
            port=row.port,
            is_new=row.id in new_ids,
            **vars(PORTS[row.port]),
        )
        for row in open_now
        if row.port in PORTS
    ]
    ports.sort(key=lambda item: (RISK_ORDER.index(item.risk), item.port))
    return SiteOut(
        id=site.id,
        domain=site.domain,
        needs_code=site.domain != PRACTICE_SITE,
        dns_name=dns_name(site.domain),
        dns_value=dns_value(site.code),
        ip=site.ip,
        last_scan_at=as_utc(site.last_scan_at) if site.last_scan_at else None,
        error=site.error,
        ports_checked=len(PORTS),
        open_ports=ports,
    )


def find_site(db: Session, site_id: int) -> Site:
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found")
    return site


@router.get("")
def list_sites(db: Db) -> list[SiteOut]:
    return [describe(db, site) for site in db.scalars(select(Site).order_by(Site.id))]


@router.post("", status_code=201)
def add_site(data: SiteCreate, db: Db) -> SiteOut:
    site = Site(domain=data.domain, code=secrets.token_hex(16))
    db.add(site)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "This site is already in the list")
    return describe(db, site)


@router.post("/{site_id}/scan")
def scan(site_id: int, db: Db) -> SiteOut:
    """Takes a few seconds. If the scan could not run, "error" says why."""
    scan_site(site_id)
    return describe(db, find_site(db, site_id))


@router.delete("/{site_id}", status_code=204)
def delete_site(site_id: int, db: Db) -> None:
    site = find_site(db, site_id)
    db.execute(delete(OpenPort).where(OpenPort.site_id == site_id))
    db.delete(site)
    db.commit()
