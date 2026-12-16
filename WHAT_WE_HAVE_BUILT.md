# What We Have Built — SentinelGuard AI

> [!CAUTION]
> **API KEYS HAVE NOT BEEN ADDED YET (ACTION REQUIRED BY TEAMMATES)**
>
> Neither `GROQ_API_KEY` nor `HINDSIGHT_API_KEY` is included in this repository (`backend/.env` is intentionally excluded by `.gitignore` for security).
>
> **Before running the live AI & Hindsight features**, another team member must:
> 1. Copy `backend/.env.example` to `backend/.env`
> 2. Fill in **`GROQ_API_KEY`** and **`HINDSIGHT_API_KEY`** inside `backend/.env`
> 3. Run `python backend/test_hindsight.py` to verify live Hindsight connection & bank creation
> 4. Run `python backend/app/seed/generate_data.py` (or click **"Sync Verified Incidents to Hindsight"** inside the **Memory & Insights** UI tab) to ingest the 19 verified historical incidents into Hindsight Cloud.

---

## Project Summary

**SentinelGuard AI** is an **Autonomous Incident Intelligence & Deployment Prevention Agent** built for **HackWithHyderabad 4.0 (Engineering & DevOps)**. It unifies pre-deployment risk prediction, incident triage, and organizational learning in one closed loop powered by **Hindsight** (`acreate_bank`, `aretain`, `arecall`, `areflect`), **Groq (`openai/gpt-oss-120b`)**, **FastAPI**, **SQLite**, and **React + Tailwind CSS**.

---

## Step-by-Step Log of Everything Built Today

### Step 1 — Architecture & Scope Refinement
- Unified the product around one connected learning loop:
  `Deployment Submitted -> Hindsight arecall() -> Rule-Based Risk Score + Groq Explanation -> Simulated Incident -> Ranked Triage -> Human-Verified Resolution -> Hindsight aretain() -> On-Demand areflect()`.
- Locked in key engineering safeguards:
  - **Human-approved only:** Recommends and explains actions; never auto-executes production changes.
  - **Storage separation:** SQLite stores operational deployment/incident state; Hindsight stores compressed long-term organizational memory (`sentinelguard-demo` bank).
  - **Transparent deterministic scoring:** Risk scores are calculated by documented rules in code (`risk_service.py`), not guessed by the LLM.
  - **Verified vs. unverified distinction:** Only verified outcomes are retained in Hindsight; unverified investigations remain hypotheses.
  - **Selected Groq model:** `openai/gpt-oss-120b` (`reasoning_effort="medium"`) with `openai/gpt-oss-20b` configured as optional fast fallback (replacing deprecated `qwen/qwen3-32b`).

### Step 2 — Repository Scaffolding, Environment & Milestone 1 Foundation
- Created the project structure under `SentinelGuard-AI/` with [`.gitignore`](.gitignore) excluding `.env`, `venv/`, `*.db`, and `node_modules/`.
- Created `backend/venv` (Python `3.14.8`) and installed dependencies via [`backend/requirements.txt`](backend/requirements.txt) (`hindsight-client==1.3.2`, `fastapi==0.168.1`, `uvicorn==0.58.0`, `groq==1.7.0`, `sqlalchemy>=2.0,<2.1`, `pydantic==2.14.4`, `python-dotenv==1.2.4`).
  - *Windows compatibility note:* Pinned `sqlalchemy>=2.0,<2.1` so pure-Python SQLAlchemy works cleanly when Windows Application Control blocks unsigned `.pyd` Cython extensions.
- Added [`backend/.env.example`](backend/.env.example) and [`backend/app/core/config.py`](backend/app/core/config.py) (with relative SQLite paths resolved consistently to `backend/`).
- Implemented [`backend/app/services/memory_service.py`](backend/app/services/memory_service.py) — an async Hindsight wrapper (`initialize_bank`, `retain_incident`, `recall_memories`, `reflect_patterns`) with timeouts, unconfigured-key checks, and graceful fallback when Hindsight is unreachable.
- Created [`backend/test_hindsight.py`](backend/test_hindsight.py) for the Milestone 1 smoke test (`create_bank`, `aretain`, `arecall`).

### Step 3 — Operational Database Models & Synthetic Dataset
- Built SQLAlchemy models in [`backend/app/models/database.py`](backend/app/models/database.py), [`deployment.py`](backend/app/models/deployment.py), and [`incident.py`](backend/app/models/incident.py).
- Built Pydantic request/response schemas in [`backend/app/schemas/deployment_schema.py`](backend/app/schemas/deployment_schema.py) and [`incident_schema.py`](backend/app/schemas/incident_schema.py).
- Generated realistic simulated history across `payment-service`, `auth-service`, `order-service`, and `global-infra`:
  - [`sample_data/incidents.json`](sample_data/incidents.json): **20 simulated incidents** including verified successes, failed attempted fixes, repeated outages, unrelated infra incidents (for negative recall tests), and 1 unverified investigation (`INC-020`).
  - [`sample_data/deployments.json`](sample_data/deployments.json): **10 simulated deployment records** linking past config changes to incidents as well as clean deployments.
- Built idempotent seeder [`backend/app/seed/generate_data.py`](backend/app/seed/generate_data.py) and verified SQLite seeding (`20` incidents, `10` deployments inserted).

### Step 4 — Deterministic Risk Scoring, Deployment Memory Replay & Groq Reasoning
- Implemented [`backend/app/services/risk_service.py`](backend/app/services/risk_service.py):
  - Deterministic rule-based scoring (`evaluate_deployment_risk`): neutral baseline `25`, `+25` per verified matching failure (capped), `+10` if previously failed fixes exist, `-10` for clean deployment matches, excluding unrelated memories and unverified hypotheses.
  - Built **Deployment Memory Replay** (`build_memory_replay`) generating side-by-side *Previous Deployment (Failed)* vs. *New Deployment (Preventive Checks)* timelines.
- Implemented [`backend/app/core/prompts.py`](backend/app/core/prompts.py) and [`backend/app/services/llm_service.py`](backend/app/services/llm_service.py) using `AsyncGroq` (`openai/gpt-oss-120b`, `reasoning_effort="medium"`) with a deterministic grounded fallback when `GROQ_API_KEY` is not yet configured.
- Implemented orchestration services [`backend/app/services/deployment_service.py`](backend/app/services/deployment_service.py) (including side-by-side Memory OFF vs. ON comparison) and [`backend/app/services/incident_service.py`](backend/app/services/incident_service.py) (incident simulation + human-verified resolution retaining into Hindsight).

### Step 5 — FastAPI Endpoints & Automated Backend Tests
- Created [`backend/app/main.py`](backend/app/main.py) and wired all routes:
  - [`analytics.py`](backend/app/api/analytics.py): `GET /api/dashboard`
  - [`deployments.py`](backend/app/api/deployments.py): `POST /api/deployments/analyze`, `GET /api/deployments`, `POST /api/demo/memory-toggle`
  - [`incidents.py`](backend/app/api/incidents.py): `POST /api/incidents/simulate`, `GET /api/incidents`, `GET /api/incidents/{incident_id}`, `POST /api/incidents/{incident_id}/resolve`
  - [`memory.py`](backend/app/api/memory.py): `GET /api/memory/recall`, `POST /api/memory/reflect`, `POST /api/memory/seed`, `GET /api/memory/stats`
- Created [`backend/tests/test_api.py`](backend/tests/test_api.py) and verified **all 6 unit & API tests pass** (`python -m unittest backend/tests/test_api.py -v`), covering baseline Memory OFF, Memory ON matching + Memory Replay, unrelated-memory filtering, unverified exclusion, `/api/demo/memory-toggle`, and incident resolution lifecycle. *(Note: Hindsight calls in the unit tests were mocked because live API keys are pending.)*

### Step 6 — Dark-Mode React Observability Dashboard
- Scaffolded `frontend/` with Vite, React 19, Tailwind CSS v4, `react-router-dom`, `axios`, `recharts`, and `lucide-react`.
  - *Windows compatibility note:* Configured `"overrides": { "rollup": "npm:@rollup/wasm-node@^4.29.0" }` in [`frontend/package.json`](frontend/package.json) so Vite builds cleanly under Windows Application Control without unsigned native `.node` binaries.
- Built core UI shell and components:
  - [`Sidebar.jsx`](frontend/src/components/Sidebar.jsx), [`Navbar.jsx`](frontend/src/components/Navbar.jsx) (with global **Hindsight Memory ON/OFF** toggle and live key-status badges), [`MemoryInspector.jsx`](frontend/src/components/MemoryInspector.jsx) (real retrieved count, provenance IDs, failed-fix warnings, and *"What Just Got Saved"* toast), [`MemoryReplayTimeline.jsx`](frontend/src/components/MemoryReplayTimeline.jsx), [`RiskCard.jsx`](frontend/src/components/RiskCard.jsx), and [`IncidentCard.jsx`](frontend/src/components/IncidentCard.jsx).
- Built streamlined workflow pages:
  - [`Overview.jsx`](frontend/src/pages/Overview.jsx) — SQLite-derived KPIs, service health matrix, and Recharts risk breakdown.
  - [`Deployments.jsx`](frontend/src/pages/Deployments.jsx) — Deployment risk analyzer, preset demo scenarios, **Memory OFF vs. ON Side-by-Side Comparison**, and **Deployment Memory Replay**.
  - [`Incidents.jsx`](frontend/src/pages/Incidents.jsx) & [`IncidentDetail.jsx`](frontend/src/pages/IncidentDetail.jsx) — Simulated alert triage, ranked actions, and human-confirmed resolution triggering `aretain()`.
  - [`Insights.jsx`](frontend/src/pages/Insights.jsx) — Live `arecall()` explorer, one-click **Sync Verified Incidents to Hindsight**, and on-demand `areflect()` Pattern Synthesis.
- Verified `npm run build` succeeds cleanly (`2077` modules bundled into `frontend/dist/`).

---

## Remaining Steps for Teammates (To Complete Live Setup & Demo)

1. **Add API Keys (Required First):**
   Create `SentinelGuard-AI/backend/.env` from `backend/.env.example` and add:
   - `GROQ_API_KEY=<your_groq_key>`
   - `HINDSIGHT_API_KEY=<your_hindsight_key>`
2. **Create & Verify Virtual Environments on Your Machine:**
   - Backend:
     ```powershell
     cd SentinelGuard-AI\backend
     python -m venv venv
     .\venv\Scripts\activate
     pip install -r requirements.txt
     python test_hindsight.py
     python app\seed\generate_data.py
     ```
   - Frontend:
     ```powershell
     cd SentinelGuard-AI\frontend
     npm install
     ```
3. **Run Backend & Frontend Together:**
   - Terminal 1 (Backend):
     ```powershell
     cd SentinelGuard-AI\backend
     .\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
     ```
   - Terminal 2 (Frontend):
     ```powershell
     cd SentinelGuard-AI\frontend
     npm run dev
     ```
4. **Live End-to-End Verification & Hackathon Deliverables:**
   - Verify live **Memory OFF vs. ON** on `payment-service v2.4` (`Redis max_connections pool configuration`) with real Groq (`openai/gpt-oss-120b`) + Hindsight.
   - Simulate a new incident, confirm its verified resolution, and prove the newly retained lesson is recalled immediately afterward.
   - Run on-demand `areflect()` in **Memory & Insights** and inspect `based_on` provenance.
   - Capture screenshots into `screenshots/`, record the 90-second demo video into `demo/`, and complete Band AI Desktop + article/social post submissions.
