"""Does each check tell up from down correctly?"""

import pytest

from app import checks
from app.checks import run_check


def test_working_website_is_up(site):
    outcome = run_check("http", f"http://{site}/")
    assert outcome.is_up
    assert outcome.response_ms > 0
    assert outcome.error is None


@pytest.mark.parametrize("status", [404, 500])
def test_website_with_error_status_is_down(site, status):
    outcome = run_check("http", f"http://{site}/{status}")
    assert not outcome.is_up
    assert outcome.error == f"HTTP {status}"


def test_unreachable_website_is_down(closed_port):
    outcome = run_check("http", f"http://{closed_port}/")
    assert not outcome.is_up
    assert outcome.error


def test_open_tcp_port_is_up(site):
    assert run_check("tcp", site).is_up


def test_closed_tcp_port_is_down(closed_port):
    assert not run_check("tcp", closed_port).is_up


def test_ssl_check_reports_days_left(monkeypatch):
    monkeypatch.setattr(checks, "get_ssl_days_left", lambda host, port: 30)
    outcome = run_check("ssl", "example.com")
    assert outcome.is_up
    assert outcome.ssl_days_left == 30


def test_ssl_check_without_tls_is_down(site):
    assert not run_check("ssl", site).is_up


def test_failed_dns_lookup_is_down(monkeypatch):
    def fail(*args, **kwargs):
        raise checks.dns.resolver.NXDOMAIN

    monkeypatch.setattr(checks.dns.resolver, "resolve", fail)
    assert not run_check("dns", "no-such-site.example").is_up
