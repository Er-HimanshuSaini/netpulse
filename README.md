# netpulse

[![CI](https://github.com/Er-HimanshuSaini/netpulse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Er-HimanshuSaini/netpulse/actions/workflows/ci.yml)

NetPulse checks websites and servers and shows their status on a dashboard.

## Run it with Docker

```bash
cp .env.example .env      # once; then change the password inside .env
docker compose up --build
```

Open http://localhost:8080. In GitHub Codespaces, open the **Ports** tab and click the globe next to port 8080.

| Container | What it does |
|---|---|
| `frontend` | nginx: shows the dashboard and passes `/api/` to the backend |
| `backend` | FastAPI app and the background checker |
| `db` | PostgreSQL, data kept in the `db-data` volume |

Stop it with `Ctrl+C`. `docker compose down` removes the containers but keeps the data. `docker compose down -v` deletes the data too.

There is no login yet, so keep port 8080 **private** in the Ports tab.
