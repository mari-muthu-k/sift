# Sift — AML Alert Triage System

AI-powered anti-money-laundering alert triage. A React frontend talks to a FastAPI backend which delegates triage decisions to an ADK agent running on Vertex AI Agent Engine, with Phoenix/OTEL tracing via Arize. A standalone judge service evaluates every decision against BigQuery ground truth and writes LLM annotations back to Phoenix. A self-healing loop runs in the background: it periodically reviews analyst dispositions, calls the judge service to synthesize lessons, and proposes rule changes that admins can approve to improve future decisions without redeploying.

```
Browser → Frontend (Cloud Run)
        → Backend  (Cloud Run) → Firestore
                               → Vertex AI Agent Engine
                               │    └─ ADK agent (gemini-2.5-flash)
                               │         └─ MCP server (sift-phoenix)
                               │               └─ Arize Phoenix → trace spans
                               │               └─ Backend API  → dispositions
                               │    └─ Phoenix OTEL tracing → Arize
                               └─ Judge Service (Cloud Run) → BigQuery (eval_ground_truth)
                                    ├─ POST /judge  → ADK agent (gemini-2.5-flash)
                                    │               └─ Phoenix ← LLM annotations
                                    └─ POST /consolidate → ADK agent (gemini-2.5-pro)
                                                         └─ lesson proposal → Firestore

Self-healing loop (background, every N minutes):
  Backend consolidation scheduler
    → dispositions since last cursor (Firestore)
    → Phoenix span fetch per decision (Arize)
    → group by typology → POST /consolidate (Judge Service)
    → write lesson_proposals → admin review (Healing page)
    → approve → lessons/{typology} → agent injection on next triage call
```

Built for the [Google Cloud Rapid Agent Hackathon](https://rapid-agent.devpost.com/) — Arize track. Deadline: **June 11, 2026**.

---

## Architecture

![Architecture Diagram](<diagrams/arch-diagram.png>)

![Deployment Flow Diagram](<diagrams/deployment-diagram.png>)

| Service | Runtime | Description |
|---|---|---|
| `frontend` | Cloud Run | React + nginx; fetches `/config.json` at boot for the backend URL |
| `backend` | Cloud Run | FastAPI; reads/writes Firestore; calls Agent Engine via Vertex AI SDK; runs the consolidation scheduler loop |
| `agent-service` | Vertex AI Agent Engine | ADK agent with AML tools; fetches Phoenix secrets from Secret Manager at startup |
| `mcp_server` | in-process with agent | FastMCP server; exposes 4 tools the agent calls to check accuracy, calibration, customer history, and drift against Phoenix trace data |
| `judge-service` | Cloud Run | Two endpoints: `POST /judge` evaluates triage decisions against BigQuery ground truth; `POST /consolidate` synthesizes lessons from batched analyst disagreements — see [judge-service/README.md](judge-service/README.md) |

---

## Self-Healing Loop

The self-healing system closes the feedback loop between analyst overrides and the agent's future behavior, without redeploying.

### How it works

1. **Consolidation scheduler** — runs inside the backend process every `CONSOLIDATION_INTERVAL_MINUTES` (default 30). On each tick it:
   - Reads dispositions written since the last watermark cursor from Firestore.
   - Fetches the corresponding Phoenix span for each decision (for the raw LLM input context).
   - Groups the enriched items by typology.
   - For each typology with no open proposal, calls `POST /consolidate` on the judge service with the full bundle.
   - If the judge returns a lesson, writes a `lesson_proposals` document with `status: proposed`.

2. **Admin review** — the Healing page (`/healing`) shows:
   - A typology summary table (approved lessons, open proposal indicator, feedback count, accuracy lift).
   - Open proposals for a selected typology, each with Approve / Reject actions.
   - The approved lessons timeline for that typology.

3. **Approving** — each approval runs atomically in a Firestore transaction:
   - Appends a versioned entry to `lessons/{typology}.entries`.
   - Writes a flat `rules` list to `lessons/{typology}.rules` — this is what the agent reads at triage time.
   - Flips the proposal to `status: approved`.

4. **Injection** — `agent_client.fetch_lessons(typology)` reads `lessons/{typology}.rules` before every triage call and embeds the strings into the alert payload under the `lessons` field. The agent prompt treats this as high-priority operator guidance.

### Concurrency safety

A run lock (`healing_state/consolidation` — `running` + `lock_ts`) prevents concurrent runs. Stale locks (older than `CONSOLIDATION_LOCK_STALE_SECONDS`, default 300 s) are taken over automatically.

The approve endpoint uses a Firestore transaction to prevent two admins from double-approving the same proposal. A 409 response means the proposal was already resolved — the UI silently refetches rather than showing an error.

---

## Local Development

```bash
# Clone and set up env
cp .env.example .env
# Fill in GOOGLE_CLOUD_PROJECT, credentials, and Phoenix values

# Start everything
docker compose up --build
```

When running via Docker Compose:
- **Frontend**: `http://localhost:8001`
- **Backend**: `http://localhost:8000`
- **Agent Service**: `http://localhost:8080`
- **Judge Service**: `http://localhost:8090`
- **Firestore Emulator**: `http://localhost:4000` (UI) / `8085` (API)

Or run services individually (Frontend defaults to `http://localhost:5173`):

```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Agent (local ADK server)
cd agent-service && pip install -r requirements.txt
adk api_server --host 0.0.0.0 --port 8080

# Frontend
cd frontend && npm install && npm run dev
```

### Local env vars (`.env`)

| Variable | Description |
|---|---|
| `IS_DEV` | `true` for local dev mode |
| `GOOGLE_GENAI_USE_VERTEXAI` | `1` to use Vertex AI ADC instead of API key |
| `GOOGLE_CLOUD_PROJECT` | GCP project ID |
| `GOOGLE_CLOUD_LOCATION` | Region (`us-central1`) |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to service account JSON |
| `VITE_API_URL` | Backend URL for the frontend |
| `AGENT_URL` / `SIFT_BACKEND_URL` / `JUDGE_SERVICE_URL` | Local service URLs for cross-communication |
| `FRONTEND_ORIGIN` | Allowed CORS origin for the backend |
| `PII_TOKEN_SALT` | Salt used for PII tokenization |
| `PHOENIX_API_KEY` | Arize Phoenix API key |
| `PHOENIX_COLLECTOR_ENDPOINT` | Phoenix OTEL collector endpoint |
| `PHOENIX_PROJECT_NAME` | Phoenix project name |
| `PROMPT_FILE_PATH` | Path to main AML prompt file |
| `FIRESTORE_EMULATOR_HOST` | Set to `localhost:8085` when running against the local emulator |

### Additional Environment Files

- `deployment.env.example`: A template for deployment pipelines. Copy this to `deployment.env` to locally track and manage deployment configurations (like `GCP_DEPLOY_SA`, `GCP_WIF_PROVIDER`, `SERVICE_ACCOUNT_EMAIL`) and production Phoenix credentials.
- `agent.env`: A standalone configuration file for running the agent service locally without the full stack.

---

## Database

### Local

The Firestore emulator starts automatically with `docker compose up` on port 8085. Once it's running, seed the demo data:

```bash
cd migrator
cp .env.example .env   # already set for local emulator
pip install -r requirements.txt
python migrate.py
```

The script is idempotent — safe to run again; it skips any document that already exists and prints a created/skipped summary per collection.

### Firestore Collections

| Collection | Key | Description |
|---|---|---|
| `alerts` | `alert_id` | Incoming AML alerts |
| `decisions` | `alert_id` | Agent triage outcomes with span IDs |
| `dispositions` | `alert_id` | Analyst overrides with rationale |
| `lessons` | `typology` | Approved lessons per typology — `entries[]` (structured, for UI) and `rules[]` (flat strings, injected into the agent at triage time) |
| `lesson_proposals` | UUID | Proposed lessons pending admin review — `status`: `proposed` → `approved` or `rejected` |
| `healing_state` | `consolidation` | Consolidation run lock: `running` (true/false), `lock_ts` (timestamp), `cursor` (watermark timestamp) |

### Production

**1. Enable the Firestore API**

```bash
gcloud services enable firestore.googleapis.com --project=$PROJECT_ID
```

**2. Create the default database** (one-time, if it doesn't exist yet)

```bash
gcloud firestore databases create --location=us-central1 --project=$PROJECT_ID
```

**3. Grant the backend SA Firestore access**

```bash
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:sift-backend-sa@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/datastore.user"
```

**4. Seed after the first deploy**

```bash
gcloud auth application-default login
cd migrator
# edit .env: comment out FIRESTORE_EMULATOR_HOST, set GOOGLE_CLOUD_PROJECT to the real project
python migrate.py
```

No `FIRESTORE_EMULATOR_HOST` in prod — the client falls back to ADC automatically.

---

## One-time GCP Setup

### 1. Enable APIs

```bash
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  aiplatform.googleapis.com \
  secretmanager.googleapis.com
```

### 2. Run the setup script

```bash
cd gcp
bash setup_cloudbuild_sa.sh
```

Creates `cloudbuild-sa` with all required roles, creates the Artifact Registry repo `sift`, grants the Vertex AI Reasoning Engine service agent access to Phoenix secrets, and automatically configures BigQuery read/job access for `sift-backend-sa`.

### 3. Create runtime service accounts

```bash
PROJECT_ID=$(gcloud config get-value project -q)

# Backend SA
gcloud iam service-accounts create sift-backend-sa \
  --display-name="Sift Backend SA" --project=$PROJECT_ID

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:sift-backend-sa@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/aiplatform.user"

# BigQuery access — judge service runs as sift-backend-sa and queries sift.eval_ground_truth
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:sift-backend-sa@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/bigquery.dataViewer"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:sift-backend-sa@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/bigquery.jobUser"

# Grant backend SA access to the agent resource name secret
# (run this after the first agent deploy, which creates the secret)
gcloud secrets add-iam-policy-binding agent-engine-resource-name \
  --member="serviceAccount:sift-backend-sa@$PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor" --project=$PROJECT_ID
```

> [!TIP]
> The BigQuery roles (`roles/bigquery.dataViewer` and `roles/bigquery.jobUser`) are automatically configured by `setup_cloudbuild_sa.sh`. Additionally, the `run.invoker` binding for the judge Cloud Run service is applied automatically by `cloudbuild.yaml` on every deploy.

### 4. Store Phoenix secrets in Secret Manager

```bash
echo -n "your-phoenix-api-key" | \
  gcloud secrets create phoenix-api-key --data-file=- --project=$PROJECT_ID

echo -n "https://your-phoenix-collector-endpoint" | \
  gcloud secrets create phoenix-collector-endpoint --data-file=- --project=$PROJECT_ID
```

### 5. Set up Workload Identity Federation

Follow the [GCP WIF guide](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) to connect GitHub Actions to `cloudbuild-sa`.

### 6. Set GitHub Actions variables

In **GitHub → Settings → Variables**:

| Variable | Value |
|---|---|
| `GCP_WIF_PROVIDER` | WIF provider resource name |
| `GCP_DEPLOY_SA` | `cloudbuild-sa@PROJECT_ID.iam.gserviceaccount.com` |
| `GOOGLE_CLOUD_PROJECT` | GCP project ID |

> [!NOTE]
> Copy the `deployment.env.example` template to `deployment.env` in the repository root to locally and manage the agent deployment configurations and the production Phoenix credentials.

---

## Deploying

Two independent workflows — trigger manually from **GitHub → Actions**:

### `deploy-agent.yml` — when agent code changes

Deploys the ADK agent to Vertex AI Agent Engine. First run creates the `agent-engine-resource-name` secret; subsequent runs update the existing engine.

To run locally instead:

```bash
gcloud auth application-default login

pip install google-adk \
  "google-cloud-aiplatform[agent_engines,adk]>=1.87" \
  google-cloud-secret-manager pydantic>=2.0

python agent-service/deploy_to_agent_engine.py \
  --project PROJECT_ID \
  --location us-central1
```

### `deploy-services.yml` — when backend or frontend changes

Builds Docker images, pushes to Artifact Registry, then triggers Cloud Build (`gcp/cloudbuild.yaml`) to deploy both services to Cloud Run.

---

## Runtime Environment Variables

### Backend (Cloud Run) — set by `gcp/cloudbuild.yaml`

| Variable | How set | Description |
|---|---|---|
| `GOOGLE_CLOUD_PROJECT` | `--set-env-vars` | GCP project ID |
| `GOOGLE_CLOUD_LOCATION` | `--set-env-vars` | GCP region |
| `AGENT_ENGINE_RESOURCE_NAME` | `--set-secrets` | Vertex AI reasoning engine resource name |
| `FRONTEND_ORIGIN` | `--update-env-vars` | Set after frontend deploys (CORS) |
| `JUDGE_SERVICE_URL` | `--set-env-vars` | Base URL of the judge service — required for consolidation |
| `CONSOLIDATION_INTERVAL_MINUTES` | `--set-env-vars` | How often the consolidation scheduler runs (default: `30`) |
| `CONSOLIDATION_FIRST_RUN_WINDOW_HOURS` | `--set-env-vars` | How far back the first run looks for dispositions (default: `24`) |
| `CONSOLIDATION_LOCK_STALE_SECONDS` | `--set-env-vars` | Seconds before a held run lock is considered stale (default: `300`) |

### Agent Engine — set manually in GCP Console or via `deploy_to_agent_engine.py`

| Variable | Description |
|---|---|
| `GOOGLE_CLOUD_PROJECT` | GCP project ID (used to fetch secrets from Secret Manager) |
| `GOOGLE_CLOUD_LOCATION` | GCP region |
| `PHOENIX_PROJECT_NAME` | Phoenix project name (default: `Sift-Prod`) |
| `PHOENIX_API_KEY` | Fetched from Secret Manager at runtime |
| `PHOENIX_COLLECTOR_ENDPOINT` | Fetched from Secret Manager at runtime |

---

## Phoenix Tracing & Span ID Capturing

To ensure highly reliable OpenTelemetry tracing and LLM evaluations, Sift dynamically captures and propagates active trace span IDs from the Vertex AI Agent Engine execution flow back to the database and Arize Phoenix:

```
[Agent Engine (Vertex AI)]
       │
       ├── (Callback) after_model_callback -> captures active span & parent span context
       │                                       from OpenTelemetry SDK
       ▼
 [State Delta] (call_llm_span_id, parent_span_id)
       │
       ├── returned via run event stream
       ▼
[Backend Client (FastAPI)]
       │
       ├── extracts span IDs from event delta
       ├── persists parent_span_id & call_llm_span_id to Firestore (Decision)
       ▼
[Phoenix Annotation Flow]
       │
       └── directly targets call_llm_span_id/parent_span_id (bypasses resolve lookup)
```

### Key Components

*   **Callback-Driven Capturing (Agent-side)**: An `after_model_callback` hooks into `root_agent` execution in `agent-service/agent/agent.py`. It retrieves the current active recording span from `opentelemetry.trace`. It extracts the `call_llm_span_id` (the current LLM generation span) and the `parent_span_id`, formats them as 16-character hex strings, and commits them to the agent's `session_state` delta.
*   **Backend Extraction & Persistence**: The FastAPI backend client (`backend/app/agent_client.py`) parses the `/run` event stream returned by the agent server. It extracts `parent_span_id` and `call_llm_span_id` from the `stateDelta` / `state_delta` field of the event objects, which are then stored in the Firestore `Decision` model.
*   **Direct Span Annotation**: When the backend invokes the `judge-service` or records analyst overrides, it passes the captured `call_llm_span_id` along. The `phoenix_client` (`backend/app/phoenix_client/__init__.py`) directly annotates the target span ID (`annotate_span_id`) instead of running expensive and rate-limited Phoenix query-based span resolution.

### Logged Annotations

The following annotations are recorded against the LLM span in Phoenix:

*   **`disposition_rationale`** (Freeform): The free-text override reasoning, which is dynamically fetched by the agent via MCP tools to learn from past mistakes.
*   **`eval_outcome`** (Categorical: `true_positive`, `true_negative`, `false_positive`, `false_negative`, `deferred`): Evaluates the output of the LLM against expected outcomes or ground truth.
*   **`reasoning_quality`** (Categorical: `strong`, `weak`, `insufficient_evidence`): The quality of the agent's reasoning supporting its outcome and confidence.

---

## Project Structure

```
sift/
├── agent-service/
│   ├── agent/
│   │   └── agent.py                    # root_agent definition
│   ├── mcp_server/                     # FastMCP server — sift-phoenix
│   │   ├── server.py                   # 4 tools: check_recent_accuracy, check_customer_history,
│   │   │                               #           check_calibration, check_drift
│   │   ├── phoenix/
│   │   │   ├── api_client.py           # Phoenix client; SpanQuery-based span fetching
│   │   │   ├── queries.py              # query functions for typology, customer, calibration, drift
│   │   │   └── const.py
│   │   └── utils/
│   │       ├── alert.py                # parse alert_id / amount from span input
│   │       └── span.py                 # parse outcome / confidence from LLM output
│   ├── tools/__init__.py               # AML tool functions (sanctions, baseline, risk, pattern)
│   ├── models/__init__.py              # AgentDecision output schema
│   ├── prompts/
│   │   ├── aml_prompt_v1.txt
│   │   └── adaptive_prompt.txt
│   ├── prompts.py                      # Loads prompt files (env var or relative fallback)
│   ├── instrumentation.py              # Phoenix OTEL tracing; fetches API key from Secret Manager
│   ├── adk_app.py                      # ADK app entrypoint
│   ├── deploy_to_agent_engine.py       # Creates/updates Agent Engine, stores resource name
│   ├── pyproject.toml                  # Makes agent-service a pip-installable package
│   ├── requirements.txt
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI app; starts consolidation scheduler in lifespan
│   │   ├── agent_client.py             # Vertex AI Agent Engine client; injects lessons into alert payload
│   │   ├── db.py                       # Cached Firestore client; emulator-aware via ADC
│   │   ├── models/
│   │   │   ├── alert.py
│   │   │   ├── decision.py
│   │   │   ├── disposition.py
│   │   │   ├── drift_signal.py
│   │   │   ├── healing.py              # ApproveBody, RejectBody request models
│   │   │   ├── lesson.py               # LessonResult (judge /consolidate response)
│   │   │   └── proposal.py
│   │   ├── repositories/               # One module per Firestore collection; no business logic
│   │   │   ├── alerts.py
│   │   │   ├── decisions.py
│   │   │   ├── dispositions.py
│   │   │   ├── healing_state.py        # acquire_lock / release_lock for the consolidation run lock
│   │   │   ├── lesson_proposals.py     # CRUD for lesson_proposals collection
│   │   │   ├── lessons.py              # CRUD for lessons collection + approve_proposal transaction
│   │   │   └── proposals.py
│   │   ├── routes/                     # alerts, decisions, dispositions, healing, health
│   │   ├── services/
│   │   │   ├── consolidation.py        # Consolidation scheduler: enrichment, judge call, dedup, proposal write
│   │   │   └── decisions.py
│   │   └── utils/                      # mcp, parse, pii, exceptions, file, mode
│   ├── requirements.txt
│   └── Dockerfile
├── judge-service/
│   ├── app/
│   │   ├── agent.py                    # ADK agent + lookup_ground_truth FunctionTool
│   │   ├── consolidation_agent.py      # ADK agent for POST /consolidate — lesson synthesis
│   │   ├── main.py                     # FastAPI app — POST /judge and POST /consolidate
│   │   ├── bq/                         # BigQuery 3-tier lookup against eval_ground_truth
│   │   ├── models/                     # AlertInput, DecisionInput, JudgeRequest/Response,
│   │   │                               # ConsolidateRequest/Response, ConsolidationOutput
│   │   └── utils/eval.py               # expected_outcome() + eval_outcome() — deterministic, no LLM
│   ├── requirements.txt
│   ├── Dockerfile
│   └── README.md                       # Concepts, formulas, BQ tiers, rubric — read this first
├── migrator/                           # Standalone seed tool — not part of the Docker build
│   ├── migrate.py                      # Idempotent seed; reads mock_data.json
│   ├── mock_data.json                  # Fixture data for all 5 Firestore collections
│   ├── models.py                       # Pydantic models mirroring backend/app/models/
│   ├── db.py                           # Firestore client
│   ├── .env.example                    # Template — copy to .env before running
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/                      # Queue, Decision, Analyst, Healing
│   │   │   └── Healing.tsx             # Typology table, open proposals, approved lessons timeline
│   │   ├── components/                 # AlertCard, ProposalCard, McpQueryCard, etc.
│   │   ├── interfaces/types.ts         # Shared types incl. TypologySummary, LessonProposal, LessonEntry
│   │   ├── api/
│   │   │   ├── base.ts                 # req() helper; exports ApiError (carries HTTP status for 409 handling)
│   │   │   └── main.ts                 # All API calls incl. healing endpoints
│   │   └── main.tsx                    # Fetches /config.json before rendering
│   ├── nginx.conf
│   └── Dockerfile                      # Writes /config.json from $BACKEND_URL at startup
├── gcp/
│   ├── cloudbuild.yaml                 # Deploys backend + frontend to Cloud Run
│   └── setup_cloudbuild_sa.sh          # One-time IAM + Artifact Registry setup
├── firebase.json                       # Firestore emulator config (port 8085) + UI (port 4000)
└── .github/workflows/
    ├── deploy-agent.yml                # Deploys agent to Vertex AI Agent Engine
    └── deploy-services.yml             # Builds images + triggers Cloud Build
```
