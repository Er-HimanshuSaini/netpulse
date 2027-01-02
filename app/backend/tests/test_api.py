"""Does the API answer correctly?"""

import pytest

from app.checker import check_monitors


def add(client, name="My site", type="http", target="https://example.com"):
    return client.post(
        "/api/monitors", json={"name": name, "type": type, "target": target}
    )


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_working_website_shows_up(client, site):
    assert add(client, target=f"http://{site}/").status_code == 201
    [monitor] = client.get("/api/monitors").json()
    assert monitor["status"] == "up"
    assert monitor["uptime_24h"] == 100


def test_down_website_shows_down(client, closed_port):
    add(client, target=f"http://{closed_port}/")
    [monitor] = client.get("/api/monitors").json()
    assert monitor["status"] == "down"
    assert monitor["uptime_24h"] == 0
    assert monitor["error"]


def test_same_name_twice_is_rejected(client, site):
    add(client, type="tcp", target=site)
    assert add(client, type="tcp", target=site).status_code == 409


@pytest.mark.parametrize(
    ("type", "target"),
    [
        ("http", "ftp://example.com"),
        ("tcp", "example.com"),  # no port
        ("dns", "https://example.com"),
        ("ssl", "example.com/page"),
        ("ping", "example.com"),  # no such type
    ],
)
def test_wrong_target_is_rejected(client, type, target):
    assert add(client, type=type, target=target).status_code == 422
    assert client.get("/api/monitors").json() == []


def test_delete_monitor(client, site):
    monitor_id = add(client, type="tcp", target=site).json()["id"]
    assert client.delete(f"/api/monitors/{monitor_id}").status_code == 204
    assert client.get("/api/monitors").json() == []
    assert client.delete(f"/api/monitors/{monitor_id}").status_code == 404


def test_history_has_response_times(client, site):
    monitor_id = add(client, type="tcp", target=site).json()["id"]
    points = client.get(f"/api/monitors/{monitor_id}/history").json()
    assert len(points) == 1
    assert client.get("/api/monitors/999/history").status_code == 404


def test_alert_only_when_status_changes(client, closed_port):
    add(client, name="Broken", type="tcp", target=closed_port)
    check_monitors()  # still down, so this must not make a second alert
    [alert] = client.get("/api/alerts").json()
    assert alert["monitor"] == "Broken"
    assert alert["status"] == "down"


def test_metrics_for_prometheus(client, closed_port):
    add(client, name="Broken", type="tcp", target=closed_port)
    text = client.get("/metrics").text
    assert 'netpulse_monitor_up{monitor="Broken",type="tcp"} 0.0' in text
