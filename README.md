# SentinelGuard AI

> *Your engineering team's memory. Your next outage's prevention.*

**SentinelGuard AI** is a memory-powered **Incident Intelligence & Deployment Prevention Agent** built for **HackWithHyderabad 4.0 (Engineering & DevOps)**. It connects deployment history with incident history using **Hindsight Cloud** (`acreate_bank`, `aretain`, `arecall`, `areflect`), **Groq (`openai/gpt-oss-120b`)**, **FastAPI**, **SQLite**, and **React + Tailwind CSS**.

---

## Core Capabilities (Focused 3-Part Loop)

1. **Predict (Deployment Risk & Memory Replay):** Analyses proposed deployments, recalls matching historical incidents/deployments via Hindsight `arecall()`, computes a transparent deterministic rule-based risk score, and generates side-by-side **Deployment Memory Replay** timelines.
2. **Investigate (Incident Commander):** Investigates simulated production alerts against recalled organizational memory, ranking **verified working fixes** above hypotheses and flagging **previously failed fixes** so engineers don't repeat broken remediations.
3. **Learn (Verified Retention & On-Demand Reflection):** Persists human-confirmed resolutions via Hindsight `aretain()` across sessions and discovers cross-service recurring patterns on demand via `areflect()` with `based_on` provenance.

---

## Hindsight Integration & Memory Schema

- **Bank:** Single organizational bank `sentinelguard-demo` (`SentinelGuard Organizational Memory`) initialized idempotently via `acreate_bank()`.
- **Service Metadata & Tags:** `payment-service`, `auth-service`, `order-service`, `global-infra`, plus `outcome:success` / `outcome:failed_fix`.
- **Compressed Post-Mortem Format (`aretain`):** Never dumps raw multi-hundred-line stack traces; stores verified 8-field lessons (`Incident ID`, `Service`, `Symptom`, `Root Cause`, `Deployment`, `Resolution`, `Outcome`, `Verification`). Unverified investigations stay in SQLite as hypotheses and are **not** retained as confirmed fixes.
- **Resilience & Page-3 Error Handling:**
  - `memory_service.py`: Async timeouts, missing-key guards, and graceful empty/offline fallback without fabricating history.
  - `llm_service.py`: Groq `openai/gpt-oss-120b` (`reasoning_effort="medium"`) with bounded retry limit (`MAX_LLM_RETRIES = 2`), unexpected tool-call guard, Pydantic JSON schema validation (`DeploymentLLMOutput`, `IncidentLLMOutput`), and grounded rule-based fallback.
- **Strict Separation:** SQLite stores operational deployments, incidents, and audit records; Hindsight stores long-term organizational memory.

---

## Setup & Running Locally

### 1. Configure Environment Variables
Copy `backend/.env.example` to `backend/.env` and fill in:
- `HINDSIGHT_API_KEY` (base URL: `https://api.hindsight.ai`, bank: `sentinelguard-demo`)
- **LLM Key (either one works):**
  - `GROQ_API_KEY` (default model: `openai/gpt-oss-120b`), **or**
  - `GEMINI_API_KEY` (Google AI Studio free tier, default model: `gemini-2.5-flash`)

### 2. Verify Hindsight Connection (Milestone 1)
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe SentinelGuard-AI\backend\test_hindsight.py
```

### 3. Seed SQLite & Hindsight Organizational Memory
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe SentinelGuard-AI\backend\app\seed\generate_data.py
```
*(Or click **Sync Verified Incidents to Hindsight** inside the **Memory & Insights** UI tab.)*

### 4. Start the FastAPI Backend & React Frontend
- **Backend:**
  ```powershell
  Set-Location SentinelGuard-AI\backend
  .\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
  ```
- **Frontend:**
  ```powershell
  Set-Location SentinelGuard-AI\frontend
  npm run dev
  ```
Open `http://127.0.0.1:5173`.

---

## Demo Walkthrough (Memory OFF vs. ON + Learning Curve)

1. **Memory OFF vs. ON:** In **Deployments & Replay**, select `Payment v2.4 (Redis Pool Risk)` and click **Compare Memory OFF vs. ON Side-by-Side** — Memory OFF gives generic advice (`25/100`), while Memory ON recalls `INC-001` / `INC-002` / `INC-019`, flags failed fixes, and renders **Deployment Memory Replay**.
2. **Learning Across Multiple Interactions:**
   - Test a novel change (baseline `25/100`, `Insufficient` historical evidence).
   - Simulate an incident for that change in **Incidents & Triage**, confirm a verified resolution (`aretain()`), and see the *"What Just Got Saved"* toast in the **Live Memory Inspector**.
   - Re-submit the same deployment pattern — Hindsight immediately recalls the new lesson and elevates the risk assessment.
3. **Pattern Synthesis (`areflect()`):** In **Memory & Insights**, click **Run Pattern Synthesis** to view recurring root causes and `based_on` provenance.

---

## Running Backend Tests
```powershell
SentinelGuard-AI\backend\venv\Scripts\python.exe -m unittest SentinelGuard-AI\backend\tests\test_api.py -v
```
