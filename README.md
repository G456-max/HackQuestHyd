# SentinelGuard AI

> *Your engineering team's memory. Your next outage's prevention.*

**SentinelGuard AI** is an Autonomous Incident Intelligence & Deployment Prevention Agent built for **HackWithHyderabad 4.0 (Engineering & DevOps)**. It connects deployment history with incident history using **Hindsight** persistent organizational memory (`acreate_bank`, `aretain`, `arecall`, `areflect`), **Groq (`openai/gpt-oss-120b`)**, **FastAPI**, **SQLite**, and **React**.

---

## Architecture & Core Loop

```text
Deployment Submitted -> Hindsight arecall() -> Rule-Based Risk Score + Groq Explanation
   -> Simulated Incident -> Ranked Triage -> Human-Verified Resolution -> Hindsight aretain()
   -> On-Demand areflect() Pattern Synthesis -> Stronger Future Assessments
```

- **Operational DB (`SQLite`):** Stores simulated deployments, incidents, statuses, and audit history.
- **Organizational Memory (`Hindsight`):** Bank `sentinelguard-demo` stores compressed, human-verified post-mortem lessons (`Incident ID`, `Service`, `Symptom`, `Root Cause`, `Deployment`, `Resolution`, `Outcome`, `Verification`) with service tags (`payment-service`, `auth-service`, `order-service`, `global-infra`).
- **Deterministic Risk Scoring (`risk_service.py`):** Computes a transparent rule-based score (never an LLM-invented probability) grounded strictly in verified historical matches.
- **Human-Approved Only:** Recommends and explains actions for human sign-off; never auto-executes production changes.

---

## Setup & Running Locally

### 1. Configure Environment Variables
Edit `backend/.env` and insert your keys:
- `GROQ_API_KEY` (default model: `openai/gpt-oss-120b`)
- `HINDSIGHT_API_KEY` (base URL: `https://api.hindsight.ai`, bank: `sentinelguard-demo`)

### 2. Verify Hindsight Connection (Milestone 1)
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe SentinelGuard-AI\backend\test_hindsight.py
```

### 3. Seed SQLite & Hindsight Organizational Memory
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe SentinelGuard-AI\backend\app\seed\generate_data.py
```
*(You can also click **Sync Verified Incidents to Hindsight** inside the **Memory & Insights** UI tab after adding your key.)*

### 4. Start the FastAPI Backend
```powershell
Set-Location SentinelGuard-AI\backend
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 5. Start the React Frontend
```powershell
Set-Location SentinelGuard-AI\frontend
npm run dev
```
Open `http://localhost:5173`.

---

## Running Backend Tests
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe -m unittest SentinelGuard-AI\backend\tests\test_api.py -v
```
