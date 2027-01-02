"""The four kinds of check. Each returns an Outcome and never raises."""

import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import certifi
import dns.resolver
import httpx

from .config import CHECK_TIMEOUT_SECONDS


@dataclass
class Outcome:
    is_up: bool
    response_ms: float | None = None
    ssl_days_left: int | None = None
    error: str | None = None


def get_ssl_days_left(host: str, port: int) -> int:
    """Connect with TLS, verify the certificate and return its days left."""
    context = ssl.create_default_context(cafile=certifi.where())
    with (
        socket.create_connection((host, port), timeout=CHECK_TIMEOUT_SECONDS) as raw,
        context.wrap_socket(raw, server_hostname=host) as secure,
    ):
        certificate = secure.getpeercert()
    expires_at = ssl.cert_time_to_seconds(certificate["notAfter"])
    return int((expires_at - time.time()) // 86400)


def check_http(target: str) -> Outcome:
    started = time.perf_counter()
    # stream() reads only the status and headers, not the whole page.
    with httpx.stream(
        "GET",
        target,
        timeout=CHECK_TIMEOUT_SECONDS,
        follow_redirects=True,
        headers={"User-Agent": "NetPulse/1.0"},
    ) as response:
        status_code = response.status_code
    outcome = Outcome(is_up=status_code < 400, response_ms=elapsed_ms(started))
    if not outcome.is_up:
        outcome.error = f"HTTP {status_code}"

    url = urlsplit(target)
    if url.scheme == "https":
        try:
            outcome.ssl_days_left = get_ssl_days_left(url.hostname, url.port or 443)
        except OSError:
            pass  # the site answered, so a failed expiry lookup is not "down"
    return outcome


def check_tcp(target: str) -> Outcome:
    address = urlsplit("//" + target)
    started = time.perf_counter()
    with socket.create_connection(
        (address.hostname, address.port), timeout=CHECK_TIMEOUT_SECONDS
    ):
        return Outcome(is_up=True, response_ms=elapsed_ms(started))


def check_dns(target: str) -> Outcome:
    started = time.perf_counter()
    dns.resolver.resolve(target, "A", lifetime=CHECK_TIMEOUT_SECONDS)
    return Outcome(is_up=True, response_ms=elapsed_ms(started))


def check_ssl(target: str) -> Outcome:
    address = urlsplit("//" + target)
    started = time.perf_counter()
    days_left = get_ssl_days_left(address.hostname, address.port or 443)
    return Outcome(is_up=True, response_ms=elapsed_ms(started), ssl_days_left=days_left)


def elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)


CHECKS = {"http": check_http, "tcp": check_tcp, "dns": check_dns, "ssl": check_ssl}


def run_check(monitor_type: str, target: str) -> Outcome:
    """Run the right check. Any failure means the target is down."""
    try:
        return CHECKS[monitor_type](target)
    except Exception as error:  # noqa: BLE001
        message = str(error) or type(error).__name__
        return Outcome(is_up=False, error=message[:300])
