# netpulse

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

## Port check

Add a site in the **Port check** card to see which of 25 common ports are open, the risk of each and the fix. NetPulse scans a site only after its owner adds a code to its DNS. To try it without a domain, add `scanme.nmap.org`. Details: [app/backend/README.md](app/backend/README.md#port-check)

There is no login yet, so keep port 8080 **private** in the Ports tab.
