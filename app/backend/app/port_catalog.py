"""The ports we look at: what usually runs there, the risk and the fix."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PortInfo:
    service: str
    risk: str  # "high", "medium" or "normal"
    why: str
    fix: str


CLOSE_DATABASE = "Close it to the internet. Allow only the app server's IP."
FIREWALL_OR_VPN = "Close it to the internet. Open it only through a VPN."

PORTS = {
    21: PortInfo(
        "FTP",
        "high",
        "Plain FTP sends passwords without encryption.",
        "Turn FTP off and use SFTP instead.",
    ),
    22: PortInfo(
        "SSH",
        "medium",
        "Attackers try many passwords here to log in to the server.",
        "Allow only your own IP. Use SSH keys and turn password login off.",
    ),
    23: PortInfo(
        "Telnet",
        "high",
        "Everything, even the password, is sent without encryption.",
        "Turn Telnet off and use SSH instead.",
    ),
    25: PortInfo(
        "SMTP (mail server)",
        "medium",
        "A badly configured mail server can be used to send spam.",
        "Close it if this is not a mail server. If it is, block open relay.",
    ),
    53: PortInfo(
        "DNS server",
        "medium",
        "An open resolver can be used in attacks on other sites.",
        "Close it if this is not a DNS server. If it is, turn recursion off.",
    ),
    80: PortInfo(
        "HTTP",
        "normal",
        "Normal for a website, but the traffic is not encrypted.",
        "Keep it open only to redirect visitors to HTTPS.",
    ),
    110: PortInfo(
        "POP3 (mail)",
        "medium",
        "Older mail login that may send passwords without encryption.",
        "Close it and use POP3 over TLS on port 995.",
    ),
    143: PortInfo(
        "IMAP (mail)",
        "medium",
        "Older mail login that may send passwords without encryption.",
        "Close it and use IMAP over TLS on port 993.",
    ),
    443: PortInfo(
        "HTTPS",
        "normal",
        "Normal for a website. Visitors need this port.",
        "Keep it open, and keep the site software and certificate up to date.",
    ),
    445: PortInfo(
        "SMB (Windows file sharing)",
        "high",
        "Ransomware such as WannaCry spread through this service.",
        FIREWALL_OR_VPN,
    ),
    1433: PortInfo(
        "Microsoft SQL Server",
        "high",
        "Attackers can try passwords directly on the database.",
        CLOSE_DATABASE,
    ),
    2375: PortInfo(
        "Docker API",
        "high",
        "It has no login. Anyone who connects can control the server.",
        "Close it now. Use Docker over SSH for remote access.",
    ),
    3000: PortInfo(
        "Development server or Grafana",
        "medium",
        "Development servers and admin pages are not meant for everyone.",
        "Put it behind nginx with HTTPS and a login, or close it.",
    ),
    3306: PortInfo(
        "MySQL / MariaDB",
        "high",
        "Attackers can try passwords directly on the database.",
        CLOSE_DATABASE,
    ),
    3389: PortInfo(
        "Windows Remote Desktop",
        "high",
        "A common way in for ransomware, through guessed or stolen passwords.",
        FIREWALL_OR_VPN,
    ),
    5432: PortInfo(
        "PostgreSQL",
        "high",
        "Attackers can try passwords directly on the database.",
        CLOSE_DATABASE,
    ),
    5900: PortInfo(
        "VNC (remote screen)",
        "high",
        "Weak passwords are common, and they give control of the screen.",
        FIREWALL_OR_VPN,
    ),
    6379: PortInfo(
        "Redis",
        "high",
        "Redis often runs without a password, so data can be read or changed.",
        "Close it to the internet and set a password.",
    ),
    6443: PortInfo(
        "Kubernetes API",
        "medium",
        "This port controls the whole cluster.",
        "Allow only your own IPs or a VPN.",
    ),
    8080: PortInfo(
        "Second web server or admin page",
        "medium",
        "Test sites and admin pages often run here without protection.",
        "Close it if nobody needs it, or add HTTPS and a login.",
    ),
    8443: PortInfo(
        "Second HTTPS server or admin page",
        "medium",
        "Control panels often run here.",
        "Allow only your own IP if it is an admin page.",
    ),
    9090: PortInfo(
        "Prometheus or server admin page",
        "medium",
        "It can show details about your servers to anyone.",
        "Close it to the internet, or add a login in front of it.",
    ),
    9200: PortInfo(
        "Elasticsearch",
        "high",
        "Without a login, anyone can read or delete all the data.",
        "Close it to the internet and turn on its security features.",
    ),
    11211: PortInfo(
        "Memcached",
        "high",
        "It normally has no login, so cached data can be read.",
        "Close it to the internet. Let it listen only on 127.0.0.1.",
    ),
    27017: PortInfo(
        "MongoDB",
        "high",
        "Databases left open without a login have been wiped for ransom.",
        "Close it to the internet and turn on authentication.",
    ),
}
