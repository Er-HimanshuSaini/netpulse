# NetPulse dashboard

Plain HTML, CSS and JavaScript. No React and no build step. It asks the backend for new data every 10 seconds.

nginx shows these files and passes every `/api/` request to the backend.

| File | What it does |
|---|---|
| `public/index.html` | What is on the page |
| `public/style.css` | How it looks (dark and light) |
| `public/app.js` | Gets the data and fills the page |
| `public/chart.js` | Draws the response time chart |
| `public/ports.js` | Port check: sites, DNS code and open ports |
| `nginx.conf` | Web server and reverse proxy settings (run without Docker) |
| `nginx.docker.conf` | The same settings inside Docker |
| `Dockerfile` | Packs the files above into an nginx image |

## Run it (Git Bash on Windows, without Docker)

Once: download the **Stable version** `nginx/Windows` zip from https://nginx.org/en/download.html, extract it and rename the folder so that `E:\nginx\nginx.exe` exists.

Terminal 1, the backend:

```bash
cd /e/netpulse/app/backend
source .venv/Scripts/activate
uvicorn app.main:app --reload
```

Terminal 2, the dashboard:

```bash
cd /e/netpulse/app/frontend
mkdir -p logs temp      # nginx writes its log and temporary files here
/e/nginx/nginx.exe -p "$(pwd -W)" -c nginx.conf &
```

Open http://localhost:8080

Stop nginx, from the same folder:

```bash
/e/nginx/nginx.exe -p "$(pwd -W)" -c nginx.conf -s quit
```

If the page does not open, read `logs/error.log`.
