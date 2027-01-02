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

## Test it

With the virtual environment active:

```bash
pip install -r requirements-dev.txt
pytest                # tests
ruff check .          # lint
ruff format .         # fix the formatting
```

GitHub Actions runs the same checks on every pull request.

## Endpoints

| Endpoint | What it does |
|---|---|
| `GET /api/monitors` | List monitors with their current status |
| `POST /api/monitors` | Add a monitor |
| `DELETE /api/monitors/{id}` | Remove a monitor |
| `GET /api/monitors/{id}/history` | Response times of the last 24 hours, averaged per 5 minutes |
| `GET /api/alerts` | The 6 latest times a monitor went down or recovered |
| `GET /api/health` | Liveness check |
| `GET /metrics` | Numbers for Prometheus |

Target format: `http` takes `https://example.com`, `tcp` takes `example.com:22`, `dns` takes `example.com`, `ssl` takes `example.com` or `example.com:8443`.

There is no login yet, so run it only on your own machine.
