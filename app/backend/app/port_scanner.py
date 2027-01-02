"""Port check: prove who owns the site, then see which ports are open."""

import asyncio
import errno
import ipaddress
import logging
import socket
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Lock

import dns.exception
import dns.resolver
from sqlalchemy import select

from .config import CHECK_TIMEOUT_SECONDS, PORT_SCAN_INTERVAL_HOURS
from .database import SessionLocal
from .history import as_utc
from .models import OpenPort, Site, utc_now
from .port_catalog import PORTS

logger = logging.getLogger("uvicorn.error")
scan_lock = Lock()  # one scan at a time
LOOP_SECONDS = 600  # how often the loop looks for sites that are due

# The Nmap project lets everyone scan this one site, about 12 times a day.
# http://scanme.nmap.org and https://nmap.org/book/legal-issues.html
PRACTICE_SITE = "scanme.nmap.org"
PRACTICE_GAP = timedelta(hours=2)

NO_RECORD = (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer)
NOT_OPEN = (TimeoutError, ConnectionError)  # firewall, or nothing is listening


class ScanError(Exception):
    """The scan did not run. The message is shown to the user."""


def dns_name(domain: str) -> str:
    return f"_netpulse.{domain}"


def dns_value(code: str) -> str:
    return f"netpulse-verify={code}"


def check_owner(domain: str, code: str) -> None:
    """Only the owner can edit the DNS of a domain, so look for our code there."""
    try:
        answer = dns.resolver.resolve(
            dns_name(domain), "TXT", lifetime=CHECK_TIMEOUT_SECONDS
        )
        found = [b"".join(record.strings).decode(errors="replace") for record in answer]
    except NO_RECORD:
        found = []
    except dns.exception.DNSException as error:
        raise ScanError("The DNS lookup failed. Try again in a minute.") from error
    if dns_value(code) not in found:
        raise ScanError(
            "The code is not in DNS yet. A new record can take a few minutes to appear."
        )


def check_permission(domain: str, code: str, last_scan_at: datetime | None) -> None:
    """Raise ScanError unless we are allowed to scan this site now."""
    if domain != PRACTICE_SITE:
        check_owner(domain, code)  # every time: a domain can change hands
    elif last_scan_at and utc_now() - as_utc(last_scan_at) < PRACTICE_GAP:
        raise ScanError("The practice site can be scanned once every 2 hours.")


def find_public_ip(domain: str) -> str:
    """Return the IPv4 address, but never one inside a private network."""
    try:
        answer = dns.resolver.resolve(domain, "A", lifetime=CHECK_TIMEOUT_SECONDS)
    except dns.exception.DNSException as error:
        raise ScanError(f"No IPv4 address found for {domain}.") from error
    # min(), so a site with many addresses gives the same one every time.
    address = min(record.address for record in answer)
    if not ipaddress.ip_address(address).is_global:
        raise ScanError(f"{address} is a private address, so it is not scanned.")
    return address


def is_open(ip: str, port: int) -> bool:
    """A port is open when it accepts a TCP connection. We send no data."""
    try:
        with socket.create_connection((ip, port), timeout=CHECK_TIMEOUT_SECONDS):
            return True
    except NOT_OPEN:
        return False
    except OSError as error:
        if error.errno == errno.EHOSTUNREACH:
            return False  # this is how some firewalls say "no"
        raise ScanError("NetPulse could not reach the network.") from error


def find_open_ports(ip: str) -> set[int]:
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda port: is_open(ip, port), PORTS))
    return {port for port, opened in zip(PORTS, results) if opened}


def scan_site(site_id: int) -> None:
    """Check the permission, scan the ports and save what changed."""
    with scan_lock:
        with SessionLocal() as db:
            site = db.get(Site, site_id)
            if site is None:
                return
            domain, code, last_scan_at = site.domain, site.code, site.last_scan_at

        # The slow network work runs with no database session open.
        ip, ports, problem = None, set(), None
        try:
            check_permission(domain, code, last_scan_at)
            ip = find_public_ip(domain)
            ports = find_open_ports(ip)
        except ScanError as error:
            problem = str(error)

        with SessionLocal() as db:
            site = db.get(Site, site_id)
            if site is None:  # deleted while the scan was running
                return
            site.error = problem
            if problem is None:
                save_ports(db, site, ip, ports)
            db.commit()


def save_ports(db, site: Site, ip: str, ports: set[int]) -> None:
    now = utc_now()
    site.ip = ip
    site.last_scan_at = now
    site.first_scan_at = site.first_scan_at or now
    known = {
        row.port: row
        for row in db.scalars(
            select(OpenPort).where(
                OpenPort.site_id == site.id, OpenPort.closed_at.is_(None)
            )
        )
    }
    for port in ports - known.keys():
        db.add(OpenPort(site_id=site.id, port=port, opened_at=now))
    for port in known.keys() - ports:
        known[port].closed_at = now


def scan_due_sites() -> None:
    """Scan again every site whose last good scan is too old."""
    oldest = utc_now() - timedelta(hours=PORT_SCAN_INTERVAL_HOURS)
    with SessionLocal() as db:
        # A site that was never scanned has no time here, so it is skipped.
        due = list(db.scalars(select(Site.id).where(Site.last_scan_at < oldest)))
    for site_id in due:
        scan_site(site_id)


async def port_scan_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(scan_due_sites)
        except Exception:
            logger.exception("Port scan failed, will try again")
        await asyncio.sleep(LOOP_SECONDS)
