"""Port check: does it scan only proven sites, and report the right ports?"""

from types import SimpleNamespace

import dns.resolver
import pytest

from app import port_scanner

PUBLIC_IP = "8.8.8.8"  # never contacted: is_open is replaced below


@pytest.fixture
def internet(monkeypatch):
    """A pretend internet: the test decides the DNS records and open ports."""
    fake = SimpleNamespace(txt=None, ip=PUBLIC_IP, open=set(), scanned=[])

    def resolve(name, kind, lifetime):
        if kind == "A":
            return [SimpleNamespace(address=fake.ip)]
        if fake.txt is None:
            raise dns.resolver.NXDOMAIN
        return [SimpleNamespace(strings=[fake.txt.encode()])]

    def is_open(ip, port):
        fake.scanned.append(port)
        return port in fake.open

    monkeypatch.setattr(port_scanner.dns.resolver, "resolve", resolve)
    monkeypatch.setattr(port_scanner, "is_open", is_open)
    return fake


@pytest.fixture
def site_id(client, internet):
    """A site whose owner has already put the code in DNS."""
    site = client.post("/api/sites", json={"domain": "example.com"}).json()
    internet.txt = site["dns_value"]
    return site["id"]


def scan(client, site_id):
    return client.post(f"/api/sites/{site_id}/scan").json()


@pytest.mark.parametrize("txt", [None, "netpulse-verify=wrong"])
def test_no_scan_without_the_right_code(client, internet, site_id, txt):
    internet.txt = txt
    report = scan(client, site_id)
    assert "not in DNS" in report["error"]
    assert report["last_scan_at"] is None
    assert internet.scanned == []


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "169.254.169.254"])
def test_private_address_is_never_scanned(client, internet, site_id, ip):
    internet.ip = ip
    assert "private" in scan(client, site_id)["error"]
    assert internet.scanned == []


def test_practice_site_needs_no_code_but_has_a_limit(client, internet):
    site = client.post("/api/sites", json={"domain": "scanme.nmap.org"}).json()
    assert site["needs_code"] is False
    assert scan(client, site["id"])["error"] is None
    internet.scanned.clear()
    assert "2 hours" in scan(client, site["id"])["error"]
    assert internet.scanned == []


def test_report_shows_highest_risk_first(client, internet, site_id):
    internet.open = {443, 22, 3306}
    report = scan(client, site_id)
    assert report["error"] is None
    assert [p["port"] for p in report["open_ports"]] == [3306, 22, 443]
    assert report["open_ports"][0]["risk"] == "high"
    assert report["open_ports"][0]["fix"]


def test_alert_only_for_a_newly_opened_port(client, internet, site_id):
    internet.open = {443}
    scan(client, site_id)
    assert client.get("/api/alerts").json() == []

    internet.open = {443, 6379}
    report = scan(client, site_id)
    assert {p["port"]: p["is_new"] for p in report["open_ports"]} == {
        6379: True,
        443: False,
    }
    [alert] = client.get("/api/alerts").json()
    assert alert["status"] == "port"
    assert "6379" in alert["error"]

    internet.open = {443}
    assert [p["port"] for p in scan(client, site_id)["open_ports"]] == [443]


def test_failed_scan_keeps_the_last_report(client, internet, site_id):
    internet.open = {443}
    scan(client, site_id)
    internet.txt = None
    report = scan(client, site_id)
    assert report["error"]
    assert [p["port"] for p in report["open_ports"]] == [443]


def test_daily_scan_skips_sites_that_were_never_proven(client, internet, monkeypatch):
    monkeypatch.setattr(port_scanner, "PORT_SCAN_INTERVAL_HOURS", 0)
    site = client.post("/api/sites", json={"domain": "example.com"}).json()
    internet.txt = site["dns_value"]
    port_scanner.scan_due_sites()
    assert internet.scanned == []
    scan(client, site["id"])
    internet.scanned.clear()
    port_scanner.scan_due_sites()
    assert len(internet.scanned) == len(port_scanner.PORTS)


def test_is_open_with_real_sockets(site, closed_port):
    for address, expected in [(site, True), (closed_port, False)]:
        ip, port = address.split(":")
        assert port_scanner.is_open(ip, int(port)) is expected


def test_domain_is_cleaned_and_unique(client):
    first = client.post("/api/sites", json={"domain": "https://Example.com/page"})
    assert first.json()["domain"] == "example.com"
    again = client.post("/api/sites", json={"domain": "example.com"})
    assert again.status_code == 409


@pytest.mark.parametrize("domain", ["8.8.8.8", "localhost", "db", "a b.com", "[::1]"])
def test_wrong_domain_is_rejected(client, domain):
    assert client.post("/api/sites", json={"domain": domain}).status_code == 422


def test_delete_site(client, internet, site_id):
    internet.open = {443}
    scan(client, site_id)
    assert client.delete(f"/api/sites/{site_id}").status_code == 204
    assert client.get("/api/sites").json() == []
    assert client.post(f"/api/sites/{site_id}/scan").status_code == 404
