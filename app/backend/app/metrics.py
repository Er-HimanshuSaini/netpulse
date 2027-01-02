"""Turn monitor data into the text format that Prometheus reads."""

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from .schemas import MonitorOut


def build_metrics(monitors: list[MonitorOut]) -> bytes:
    # A new registry each time, so deleted monitors never linger.
    registry = CollectorRegistry()
    labels = ["monitor", "type"]
    up = Gauge("netpulse_monitor_up", "1 if up, 0 if down", labels, registry=registry)
    response = Gauge(
        "netpulse_response_seconds", "Last response time", labels, registry=registry
    )
    ssl_days = Gauge(
        "netpulse_ssl_days_left",
        "Days until the certificate expires",
        labels,
        registry=registry,
    )

    for monitor in monitors:
        if monitor.status == "pending":
            continue
        values = (monitor.name, monitor.type.value)
        up.labels(*values).set(1 if monitor.status == "up" else 0)
        if monitor.response_ms is not None:
            response.labels(*values).set(monitor.response_ms / 1000)
        if monitor.ssl_days_left is not None:
            ssl_days.labels(*values).set(monitor.ssl_days_left)

    return generate_latest(registry)
