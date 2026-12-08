# BriefReady

**Tagline:** *From Project Clarity to Continuous Scope Management.*

BriefReady is a full-stack Client–Freelancer collaboration and AI-powered scope management SaaS platform built with React, Tailwind CSS, Python FastAPI, and MongoDB.

---

## Real Client–Freelancer Workflow

1. **Client & Freelancer Registration:** Separate role-based registration and profile management (Client company details; Freelancer skills, experience, portfolio URL, and availability).
2. **Freelancer Discovery & Project Requests:** Clients browse registered freelancers, filter by skills/experience/availability, inspect profiles, and send structured project requests (with requirements, deliverables, budget, deadline, and optional file attachments).
3. **Request Acceptance / Rejection:** Only the targeted freelancer receives the request. Accepting creates an assigned project; rejecting closes the request without creating a project.
4. **AI Project Brief Generator:** Freelancers analyze the client's submitted request into Confirmed Requirements, Unclear Requirements, Missing Information, Exact Original Client Quotes, Deliverables Checklist, and Questions for Client, with full edit, copy, and PDF export (`jsPDF`).
5. **Clarification Questions Workflow:** Freelancers send clarification questions to the client, clients submit answers, and freelancers apply clarified requirements to the brief while preserving the original client request.
6. **Initial Scope Agreement:** Freelancers share the finalized brief for client sign-off. Client confirmation locks the `v1.0` original scope baseline and starts active development.
7. **Smart Feature Proposals & Scope Impact Analyzer:** During development, freelancers propose additional features with editable time/cost/deliverable estimates.
8. **Client Approval Portal & Version Control:** Clients approve, reject, or request modifications. Only approved proposals update official scope, budget, deadline, deliverables, and create a new `ScopeVersion` (`v1.1`, `v1.2`, ...) with Original vs. Updated comparison and complete Approval Audit Trail.

---

## LLM & AI Configuration

BriefReady supports both **Live LLM** providers (OpenAI-compatible or Google Gemini) and a built-in deterministic **Rule-Based NLP Engine** (`rule_based` / `demo`) when no API key is configured.

Create a `.env` file in `BriefReady\` (or `BriefReady\backend\`) from `.env.example`:
```powershell
Copy-Item c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\.env.example c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\.env
```
Set your preferred LLM provider in `.env`:
- **Grok (xAI)**: `GROK_API_KEY` (or `XAI_API_KEY`), `GROK_MODEL=grok-3-mini`, `GROK_BASE_URL=https://api.x.ai/v1`
- **Groq**: `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `GROQ_BASE_URL=https://api.groq.com/openai/v1`
- **OpenAI**: `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-4o-mini`
- **Gemini**: `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.0-flash`

Set `AI_MODE=auto` (or `live` / `demo` / `rule_based`). Never commit `.env` or expose API keys in frontend code.

---

## Running Locally

### 1. Start MongoDB
```powershell
New-Item -ItemType Directory -Force -Path "c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\.mongodb_data" | Out-Null
mongod --dbpath "c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\.mongodb_data" --port 27017 --bind_ip 127.0.0.1
```

### 2. Start Backend (FastAPI)
```powershell
cd c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\backend
$env:PYTHONPATH=".venv\Lib\site-packages"
C:\Users\Bikki\AppData\Local\Programs\Python\Python313\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Start Frontend (React + Vite)
```powershell
cd c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\frontend
npm run dev
```
App URL: `http://localhost:5173`

### 4. Run End-to-End Backend Tests
```powershell
cd c:\Users\Bikki\Downloads\BriefReady_New\BriefReady\backend
$env:PYTHONPATH=".venv\Lib\site-packages"
C:\Users\Bikki\AppData\Local\Programs\Python\Python313\python.exe -m pytest tests\ -v
```
