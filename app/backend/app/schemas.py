"""Shape of the JSON that the API accepts and returns."""

import re
from datetime import datetime
from enum import Enum
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator


class MonitorType(str, Enum):
    http = "http"
    tcp = "tcp"
    dns = "dns"
    ssl = "ssl"


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["My website"])
    type: MonitorType = Field(examples=["http"])
    target: str = Field(min_length=1, max_length=480, examples=["https://example.com"])

    @model_validator(mode="after")
    def check_target(self):
        """Reject a target that does not fit the monitor type."""
        self.target = self.target.strip()

        if self.type == MonitorType.http:
            if "://" not in self.target:
                self.target = "https://" + self.target
            url = urlsplit(self.target)
            if url.scheme not in ("http", "https") or not url.hostname:
                raise ValueError("HTTP target must look like https://example.com")
            _ = url.port  # raises ValueError when the port is not valid
            return self

        # The other types take a host, or host:port, and never a full URL.
        address = urlsplit("//" + self.target)
        if not address.hostname or address.netloc != self.target or " " in self.target:
            raise ValueError("Target must be a host name, without https:// or a path")
        if self.type == MonitorType.tcp and not address.port:
            raise ValueError("TCP target must look like example.com:22")
        if self.type == MonitorType.dns and ":" in self.target:
            raise ValueError("DNS target must be a domain name, like example.com")
        _ = address.port  # raises ValueError when the port is not valid
        return self


class MonitorOut(BaseModel):
    id: int
    name: str
    type: MonitorType
    target: str
    status: str  # "up", "down" or "pending" (not checked yet)
    response_ms: float | None
    uptime_24h: float | None
    ssl_days_left: int | None
    last_checked_at: datetime | None
    error: str | None


class HistoryPoint(BaseModel):
    at: datetime
    response_ms: float


class Alert(BaseModel):
    monitor: str
    status: str  # "down", "up" (recovered) or "port" (a new open port)
    at: datetime
    error: str | None


DOMAIN_PATTERN = re.compile(
    r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]"
)


class SiteCreate(BaseModel):
    domain: str = Field(min_length=1, max_length=480, examples=["example.com"])

    @field_validator("domain")
    @classmethod
    def clean_domain(cls, value: str) -> str:
        """Turn https://Example.com/page into example.com."""
        value = value.strip()
        host = urlsplit(value if "://" in value else "//" + value).hostname or ""
        host = host.rstrip(".")
        # 240, because "_netpulse." is added in front and DNS allows 253.
        if len(host) > 240 or not DOMAIN_PATTERN.fullmatch(host):
            raise ValueError("Enter a domain name, like example.com")
        return host


class OpenPortOut(BaseModel):
    port: int
    service: str  # what usually runs on this port, not what we measured
    risk: str  # "high", "medium" or "normal"
    why: str
    fix: str
    is_new: bool


class SiteOut(BaseModel):
    id: int
    domain: str
    needs_code: bool  # False only for the practice site
    dns_name: str
    dns_value: str
    ip: str | None
    last_scan_at: datetime | None  # empty until the first scan
    error: str | None  # why the latest try did not scan
    ports_checked: int
    open_ports: list[OpenPortOut]
