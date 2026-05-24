# Sift

AML alert triage tool. Pulls financial crime alerts, surfaces them in a queue, and (eventually) runs an agent to recommend a disposition.


## running locally

```
git clone <repo>
docker compose up --build
```

Frontend at http://localhost:5173. Backend at http://localhost:8000.

## deploying

Edit the variables at the top of `deploy.sh` — at minimum set `PROJECT_ID`. Make sure the GCP APIs are enabled first:

```
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
```

Then:

```
bash deploy.sh
```

Deploys backend first, reads its URL, then deploys the frontend with `VITE_API_URL` wired in as a build arg. Finishes by updating the backend's CORS allowlist with the frontend URL.

## what's here

- `backend/` — FastAPI with mock endpoints for alerts, decisions, dispositions, and self-healing; runs on port 8000
- `frontend/` — React + Vite + Tailwind dashboard with four panes: Queue (alert list and agent decisions), Decision (full reasoning trace and MCP self-queries), Analyst (route-to-analyst alerts awaiting human disposition), and Healing (drift signals and fix proposals); runs on port 5173
- `docker-compose.yml` — local dev with hot reload on both sides
- `deploy.sh` — one-shot Cloud Run deploy, re-runnable

## todo

- hook up the real alert ingestion agent (gemini + tool calling)
- wire arize tracing so we can see what the model is actually doing
- build out the decision detail pane and analyst notes field
- figure out the self-healing loop for false positive suppression
- wire up real agent + arize behind these endpoints
