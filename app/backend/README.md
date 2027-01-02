# NetPulse backend

FastAPI app that checks websites and servers every 60 seconds (HTTP, TCP port, DNS, SSL expiry).

## Run it (Git Bash on Windows)

```bash
cd app/backend
python -m venv .venv
source .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs

## Endpoints

| Endpoint | What it does |
|---|---|
| `GET /api/monitors` | List monitors with their current status |
| `POST /api/monitors` | Add a monitor |
| `DELETE /api/monitors/{id}` | Remove a monitor |
| `GET /api/monitors/{id}/history` | Response times of the last 24 hours, averaged per 5 minutes |
| `GET /api/alerts` | The 6 latest times a monitor went down or recovered, or a new port opened |
| `GET /api/sites` | Sites in the port check, with their open ports, risk and fix |
| `POST /api/sites` | Add a site and get its DNS code |
| `POST /api/sites/{id}/scan` | Check the DNS code, then scan the ports |
| `DELETE /api/sites/{id}` | Remove a site |
| `GET /api/health` | Liveness check |
| `GET /metrics` | Numbers for Prometheus |

Target format: `http` takes `https://example.com`, `tcp` takes `example.com:22`, `dns` takes `example.com`, `ssl` takes `example.com` or `example.com:8443`.

## Port check

It tries a TCP connection to 25 common ports and shows the usual service, the risk and the fix for each open one.

- **Only with the owner's permission.** You can add any number of sites. A scan runs only when the DNS of the site has a TXT record `_netpulse.<domain>` with the code that NetPulse gives. The code is checked before every scan.
- **Practice site.** `scanme.nmap.org` needs no code, because the [Nmap project](http://scanme.nmap.org) lets everyone scan it a few times a day. NetPulse scans it at most once every 2 hours.
- **Never private addresses.** A domain that points to an address such as `10.0.0.5` is not scanned.
- After the first scan, each site is scanned again every 24 hours (`PORT_SCAN_INTERVAL_HOURS`). A port that was closed before makes an alert.
- An open port is not proof of a weakness, and the service name is a guess from the port number.
- If the site is behind a CDN such as Cloudflare, the result shows the ports of the CDN, not of your server.
- It checks TCP over IPv4 only. Some networks block outgoing port 25, which then looks closed.

There is no login yet, so run it only on your own machine.
