# Learning log
## Step 1 - GitHub repo
- Learned: clone, commit, push and branch protection
- Problem: Git does not track empty folders
- Fix: added a README.md in each folder
## Step 2 - Backend app
- Learned: FastAPI endpoints, background checker and health check
- Problem: POST returned 409 Conflict
- Fix: the monitor name already existed, so I used a new name
## Step 3 - Dashboard
- Learned: nginx as a web server and reverse proxy, and a page that polls an API
- Problem: http://127.0.0.1:8000 showed "Not Found"
- Fix: port 8000 is only the backend. nginx serves the dashboard on http://localhost:8080
## Step 4 - Docker
- Learned: Dockerfile, image and container, and Docker Compose to run the database, backend and dashboard together
- Problem: Docker did not run on my laptop because WSL was broken
- Fix: ran Docker in GitHub Codespaces. `docker ps` showed all three containers healthy
