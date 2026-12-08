# BriefReady — System Architecture & Technical Design

**Tagline:** *From Project Clarity to Continuous Scope Management.*

## 1. Requirements Analysis

BriefReady bridges the communication and scope gap between freelancers/small dev teams and clients across two critical project lifecycle stages:

1. **Before Development (Requirement Clarity):**
   - Unstructured client messages (WhatsApp, chat, email) are parsed by an AI Brief Generator into 7 strictly separated sections: Confirmed Requirements, Unclear Requirements, Missing Information, Original Client Quotes, Deliverables Checklist, Questions for Client, and Suggested Assumptions.
   - Strict grounding rules prevent hallucinated requirements: missing details are explicitly marked `"Not specified"`, original quotes are preserved verbatim, and assumptions are isolated from confirmed requirements.
   - The resulting brief is stored with an immutable `original_snapshot` alongside an editable `current_brief` workspace supporting checklist tracking, clipboard copy, and PDF export.

2. **During Development (Continuous Scope Management):**
   - An AI Suggestion Assistant analyzes the current brief to propose optional value-add features without altering official scope.
   - Freelancers create **Smart Feature Proposals** with cost, timeline, deliverables, rationale, and client benefits.
   - The **Scope Impact Analyzer** previews estimated budget/deadline extensions (clearly labeled as estimates until approval).
   - Clients access a dedicated **Client Approval Portal** to approve, reject, or request modifications with comments.
   - **Automatic Scope Update** executes atomically only on approval: updating official requirements, deliverables, budget, deadline, creating an immutable `ScopeVersion` snapshot, emitting notifications, and writing audit logs.
   - **Original vs. Updated Brief Comparison**, **Scope Version Control**, and an **Approval Audit Trail** ensure complete transparency.

---

## 2. System Architecture

```mermaid
flowchart LR
    subgraph ClientTier ["Frontend (React + Vite + Tailwind CSS)"]
        UI["Pages & Workspace UI"]
        Charts["Recharts Analytics"]
        PDF["jsPDF Exporter"]
        Axios["Axios JWT Interceptor"]
    end

    subgraph APITier ["Backend (Python FastAPI)"]
        Auth["JWT Auth & RBAC Middleware"]
        Routers["REST API Routers"]
        ScopeSvc["Scope Impact & Auto-Update Engine"]
        AISvc["AI Brief & Suggestion Service"]
    end

    subgraph ExternalAI ["LLM Layer (Env Configured)"]
        LLM["OpenAI / Gemini API"]
        Fallback["Deterministic Demo Fallback Analyzer"]
    end

    subgraph DataTier ["Database (MongoDB)"]
        Collections[("Users, Projects, ProjectBriefs,\nDeliverables, FeatureProposals,\nScopeVersions, Notifications, ActivityLogs")]
    end

    UI --> Axios --> Auth --> Routers
    Routers --> ScopeSvc --> Collections
    Routers --> AISvc
    AISvc --> LLM
    AISvc -. "When API key absent" .-> Fallback
    UI --> Charts
    UI --> PDF
```

---

## 3. Folder Structure

```text
BriefReady/
├── ARCHITECTURE.md
├── README.md
├── .env.example
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── tests/
│   │   └── test_e2e_workflow.py
│   └── app/
│       ├── __init__.py
│       ├── main.py                  # FastAPI app, CORS, lifespan, router mounting
│       ├── config.py                # Pydantic settings from environment variables
│       ├── database.py              # Async Motor MongoDB client & index setup
│       ├── dependencies.py          # JWT decode, current_user, role & project auth guards
│       ├── models/                  # Pydantic request/response schemas
│       │   ├── __init__.py
│       │   ├── user.py
│       │   ├── project.py
│       │   ├── brief.py
│       │   ├── deliverable.py
│       │   ├── proposal.py
│       │   ├── scope_version.py
│       │   ├── notification.py
│       │   └── activity_log.py
│       ├── services/                # Business logic & AI orchestration
│       │   ├── __init__.py
│       │   ├── auth_service.py      # Password hashing (bcrypt) & JWT creation
│       │   ├── ai_service.py        # LLM integration + labeled Demo Fallback
│       │   ├── scope_service.py     # Scope Impact Analyzer & Atomic Scope Update
│       │   ├── audit_service.py     # ActivityLog & Notification helpers
│       │   └── demo_service.py      # 13-step E-Commerce Demo Workflow seeder
│       └── routers/                 # FastAPI REST endpoints
│           ├── __init__.py
│           ├── auth.py
│           ├── dashboard.py
│           ├── projects.py
│           ├── briefs.py
│           ├── deliverables.py
│           ├── proposals.py
│           ├── versions.py
│           ├── notifications.py
│           ├── activity.py
│           └── demo.py
└── frontend/
    ├── package.json
    ├── index.html
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── context/
        │   └── AuthContext.jsx
        ├── services/
        │   └── api.js               # Axios instance + domain API helpers
        ├── utils/
        │   ├── formatters.js        # Currency, date, status badge helpers
        │   └── pdfExport.js         # jsPDF professional brief & scope PDF builder
        ├── components/
        │   ├── layout/
        │   │   ├── AppLayout.jsx    # Sidebar + Topbar + Responsive drawer
        │   │   └── ProtectedRoute.jsx
        │   ├── common/
        │   │   ├── StatusBadge.jsx
        │   │   ├── Modal.jsx
        │   │   ├── EmptyState.jsx
        │   │   └── AIBadge.jsx
        │   └── scope/
        │       └── ScopeImpactCard.jsx
        └── pages/
            ├── LoginPage.jsx
            ├── RegisterPage.jsx
            ├── ProfilePage.jsx
            ├── DashboardPage.jsx
            ├── ProjectsPage.jsx
            ├── ProjectDetailPage.jsx
            ├── BriefGeneratorPage.jsx
            ├── BriefWorkspacePage.jsx
            ├── AISuggestionsPage.jsx
            ├── ProposalsPage.jsx
            ├── ClientPortalPage.jsx
            ├── ScopeComparisonPage.jsx
            ├── ScopeVersionsPage.jsx
            ├── AuditTrailPage.jsx
            ├── NotificationsPage.jsx
            └── DemoWorkflowPage.jsx
```

---

## 4. MongoDB Schemas

All IDs use stringified UUIDs (`id`) or MongoDB ObjectIds mapped to `id` consistently across JSON payloads; timestamps are UTC ISO-8601 datetimes.

1. **`users`**:
   - `id` (UUID string, unique index), `name`, `email` (unique lowercase index), `password_hash`, `role` (`"freelancer" | "client"`), `company`, `title`, `created_at`, `updated_at`.
2. **`projects`**:
   - `id`, `name`, `client_name`, `client_email` (indexed), `client_id` (nullable, linked automatically when client registers/logs in), `freelancer_id` (indexed), `freelancer_name`, `description`, `currency` (default `"INR"` / `"₹"`), `original_budget` (float), `budget` (float), `original_deadline` (ISO date), `deadline` (ISO date), `original_duration_days` (int), `duration_days` (int), `status` (`"planning" | "active" | "on_hold" | "completed" | "archived"`), `current_version` (int, `0` before brief, `1+` after), `is_demo` (bool), `created_at`, `updated_at`.
3. **`project_briefs`**:
   - `id`, `project_id` (unique index), `raw_client_request` (text), `ai_mode` (`"live_llm" | "demo_fallback"`), `ai_model` (string), `original_snapshot` (immutable object with the 7 brief sections captured at first save), `current_brief` (editable object with `confirmed_requirements`, `unclear_requirements`, `missing_information`, `original_client_quotes`, `deliverables_checklist`, `questions_for_client`, `suggested_assumptions`, `approved_features`), `created_by`, `created_at`, `updated_at`.
4. **`deliverables`**:
   - `id`, `project_id` (indexed), `title`, `description`, `category`, `is_completed` (bool), `source` (`"initial_brief" | "manual" | "approved_proposal"`), `proposal_id` (nullable), `version_added` (int), `created_at`, `updated_at`.
5. **`feature_proposals`**:
   - `id`, `project_id` (indexed), `title`, `description`, `reason`, `client_benefits`, `estimated_days` (int), `estimated_cost` (float), `additional_deliverables` (list of `{title, description}`), `supporting_notes`, `status` (`"draft" | "pending_approval" | "approved" | "rejected" | "modification_requested"`), `proposed_by_id`, `proposed_by_name`, `decided_by_id`, `decided_by_name`, `decided_at`, `client_comments`, `ai_suggestion_origin` (bool), `created_at`, `updated_at`.
6. **`scope_versions`**:
   - `id`, `project_id` (indexed), `version_number` (int), `version_label` (e.g. `"v1.0"`, `"v1.1"`), `change_type` (`"initial_brief" | "feature_approved"`), `feature_name`, `proposal_id` (nullable), `freelancer_name`, `client_name`, `decision_date`, `budget_before`, `budget_after`, `deadline_before`, `deadline_after`, `previous_scope` (snapshot dict), `updated_scope` (snapshot dict), `comments`, `created_at`.
7. **`notifications`**:
   - `id`, `user_id` (indexed), `project_id`, `type` (`"new_proposal" | "proposal_approved" | "proposal_rejected" | "modification_requested" | "scope_updated"`), `title`, `message`, `link`, `is_read` (bool), `created_at`.
8. **`activity_logs`**:
   - `id`, `project_id` (indexed), `actor_id`, `actor_name`, `actor_role`, `action` (`"project_created" | "brief_generated" | "brief_edited" | "proposal_created" | "proposal_submitted" | "client_approved" | "client_rejected" | "modification_requested" | "scope_updated" | "budget_changed" | "deadline_changed" | "deliverable_updated" | "project_archived"`), `summary`, `metadata` (dict), `created_at`.

---

## 5. REST API Endpoints

- **Auth (`/api/auth`)**: `POST /register`, `POST /login`, `GET /me`, `PUT /me`, `POST /change-password`
- **Dashboard (`/api/dashboard`)**: `GET /stats` (real DB counts, charts data, recent projects, recent activities)
- **Projects (`/api/projects`)**: `GET /`, `POST /`, `GET /{project_id}`, `PUT /{project_id}`, `POST /{project_id}/archive`, `DELETE /{project_id}`
- **AI & Brief Workspace (`/api/projects/{project_id}/brief`)**:
  - `GET /` (get brief + original snapshot + current brief)
  - `POST /generate` (AI analyzes raw client request -> returns structured 7-section draft with `ai_mode`)
  - `PUT /` (save/edit brief, sets immutable `original_snapshot` on first save + creates ScopeVersion v1.0)
  - `POST /suggestions` (AI Suggestion Assistant generates optional improvements)
- **Deliverables (`/api/projects/{project_id}/deliverables`)**:
  - `GET /`, `POST /`, `PATCH /{deliverable_id}`, `DELETE /{deliverable_id}`
- **Feature Proposals & Client Portal (`/api/projects/{project_id}/proposals` & `/api/proposals`)**:
  - `GET /api/proposals` (all accessible proposals across projects, filterable by status)
  - `GET /api/projects/{project_id}/proposals`
  - `POST /api/projects/{project_id}/proposals`
  - `PUT /api/projects/{project_id}/proposals/{proposal_id}`
  - `POST /api/projects/{project_id}/proposals/{proposal_id}/submit`
  - `POST /api/projects/{project_id}/proposals/{proposal_id}/decide` (Client Approve / Reject / Modification Request -> triggers Atomic Scope Update on Approve)
  - `GET /api/projects/{project_id}/proposals/{proposal_id}/impact` (Scope Impact Analyzer metrics)
- **Scope Comparison & Version Control (`/api/projects/{project_id}/versions`)**:
  - `GET /` (list all scope versions)
  - `GET /comparison` (Original v1.0 vs Current Scope diff)
  - `GET /compare?from_version=1&to_version=2` (any two versions side-by-side)
- **Notifications (`/api/notifications`)**: `GET /`, `PATCH /{id}/read`, `POST /read-all`
- **Audit Trail (`/api/activity`)**: `GET /` (global for user), `GET /projects/{project_id}`
- **Demo Workflow (`/api/demo`)**: `POST /seed` (creates or resets the complete E-Commerce Website demo data & optionally runs through steps), `GET /status`

---

## 6. Frontend Pages

- `/login` & `/register` — Role-aware auth with optional one-click Demo Freelancer / Demo Client fill.
- `/dashboard` — Live MongoDB KPIs, Recharts project/proposal analytics, recent projects, audit feed, quick actions.
- `/projects` & `/projects/:id` — Project CRUD, overview, status management, archive/delete confirmation.
- `/brief-generator` & `/projects/:id/brief-generator` — Raw request input, Generate Brief, regeneration, rule-compliant 7-section preview, Save to Workspace.
- `/projects/:id/brief` — Full Brief Workspace: edit all sections, deliverables checklist with completion toggles, original client request drawer, copy brief, **jsPDF** export.
- `/projects/:id/suggestions` — AI Suggestion Assistant with one-click "Convert to Feature Proposal".
- `/proposals` & `/projects/:id/proposals` — Smart Feature Proposal Manager + interactive Scope Impact Analyzer.
- `/client-portal` & `/projects/:id/portal` — Dedicated Client Approval Portal (brief viewer, impact cards, Approve / Reject / Request Modification with comments).
- `/projects/:id/comparison` — Original vs. Updated Brief Comparison with highlighted diffs.
- `/projects/:id/versions` — Scope Change History & Version Comparator.
- `/audit-trail` & `/projects/:id/audit` — Complete Approval Audit Trail.
- `/notifications` — Full notification center.
- `/demo-workflow` — Guided interactive 13-step E-Commerce Demo Workflow runner & inspector.
- `/profile` — User profile & password management.

---

## 7. AI Integration & Demo Fallback

- Configured via environment variables (`OPENAI_API_KEY` / `OPENAI_MODEL` / `OPENAI_BASE_URL` or `GEMINI_API_KEY` / `GEMINI_MODEL`).
- Uses strict JSON-schema prompting enforcing BriefReady's anti-hallucination rules: exact quote verification, strict separation of confirmed vs. unclear vs. missing info, `"Not specified"` defaults, and separate unconfirmed assumptions.
- **Demo Fallback Mode:** If no valid LLM API key is present in environment variables (or if `AI_MODE=demo`), BriefReady activates a transparent, rule-based NLP analyzer (`demo_fallback`) that extracts exact sentences, detects missing budget/timeline/auth/hosting/payment details, flags vague phrases ("simple", "modern", "work on mobile"), and generates contextual suggestions. Every API response and UI banner clearly displays whether **Live LLM** or **Demo Fallback** produced the output.
