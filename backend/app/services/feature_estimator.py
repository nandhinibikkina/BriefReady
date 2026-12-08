import json
import math
from typing import Any, Dict, List, Optional
from .llm import llm_service, response_validator


FEATURE_ESTIMATION_SYSTEM_PROMPT = """You are BriefReady AI, a pragmatic technical estimator helping a freelancer break down a single proposed feature addition.
Analyze ONLY the proposed feature title and description. Identify ONLY the engineering tasks actually required — never add unnecessary tasks (set database_hours=0 for UI-only changes; set integration_hours=0 when no external API/3rd-party integration is required) and never double count work.
Return STRICT JSON:
{
  "frontend_hours": number,
  "backend_hours": number,
  "database_hours": number,
  "integration_hours": number,
  "testing_hours": number,
  "required_tasks": ["short concise task description"],
  "suggested_deliverables": [{"title": "string", "description": "string"}],
  "explanation": "1-3 sentence explanation referencing the feature functionality and why each task hour is needed."
}
Do NOT invent pricing or return any budget figures."""


def _rule_based_feature_breakdown(title: str, description: str, reason: str = "") -> Dict[str, Any]:
    text = f"{title} {description} {reason}".lower()

    # Exact simple, transparent task breakdown heuristics (no bloat or duplicate counting)
    if any(k in text for k in ["wishlist", "wish list", "favorite", "favourite", "save for later", "bookmark"]):
        fe, be, db_h, integ, qa = 3.0, 2.0, 1.0, 0.0, 1.0
        tasks = [
            "Frontend: Wishlist button toggle and saved items page/list UI",
            "Backend: Add/remove/list wishlist API endpoints",
            "Database: Wishlist collection/table and user-product index",
            "Testing: Unit and integration tests for wishlist persistence",
        ]
        deliverables = [
            {"title": "Wishlist UI & Toggle Button", "description": "Save/remove toggle on product cards and dedicated wishlist view."},
            {"title": "Wishlist API & Database Persistence", "description": "Authenticated endpoints and database schema for saved items."},
        ]
        explanation = (
            "Wishlist requires UI state & saved list view (3h frontend), add/remove/fetch API routes (2h backend), "
            "user-product persistence (1h database), and verification (1h testing). No third-party integration is needed."
        )
    elif any(k in text for k in ["product review", "reviews", "rating", "ratings", "star rating", "testimonial"]):
        fe, be, db_h, integ, qa = 2.0, 1.5, 0.5, 0.0, 1.0
        tasks = [
            "Frontend: Rating stars display and review submission form",
            "Backend: Submit and fetch product reviews endpoints with average rating aggregation",
            "Database: Product reviews schema and product lookup index",
            "Testing: Validation and submission tests for reviews",
        ]
        deliverables = [
            {"title": "Product Reviews & Ratings UI", "description": "Star rating summary and verified review submission form."},
            {"title": "Reviews API & Schema", "description": "Endpoints and database storage for product ratings and comments."},
        ]
        explanation = (
            "Product Reviews requires a review form & star rating display (2h frontend), review CRUD/average aggregation API (1.5h backend), "
            "review storage schema (0.5h database), and QA testing (1h testing). No third-party integration is needed."
        )
    elif any(k in text for k in ["payment", "stripe", "razorpay", "paypal", "upi", "checkout", "billing", "subscription"]):
        fe, be, db_h, integ, qa = 4.0, 4.0, 2.0, 4.0, 2.0
        tasks = [
            "Frontend: Payment checkout UI and confirmation/error states",
            "Backend: Payment intent creation and order verification handlers",
            "Database: Payment transactions and invoice status tracking",
            "API Integration: Payment gateway SDK & webhook signature verification",
            "Testing: Sandbox payment and webhook verification tests",
        ]
        deliverables = [
            {"title": "Checkout & Payment Status UI", "description": "Interactive payment modal/page with receipt states."},
            {"title": "Payment Gateway Integration & Webhooks", "description": "Server-side payment verification and transaction records."},
        ]
        explanation = (
            "Payment integration requires checkout UI (4h frontend), order/verification APIs (4h backend), transaction schema (2h database), "
            "gateway SDK & webhook integration (4h API integration), and sandbox QA (2h testing)."
        )
    elif any(k in text for k in ["chatbot", "ai assistant", "llm", "recommendation", "smart search", "openai", "groq"]):
        fe, be, db_h, integ, qa = 4.0, 4.0, 1.0, 4.0, 2.0
        tasks = [
            "Frontend: Interactive AI/chat or recommendation widget",
            "Backend: Prompt/context orchestration endpoint and response validation",
            "Database: Conversation or query logging schema",
            "API Integration: External LLM/AI provider API client",
            "Testing: Edge-case prompt and fallback behavior tests",
        ]
        deliverables = [
            {"title": f"{title.strip() or 'AI Feature'} Interface", "description": "Interactive user-facing AI component."},
            {"title": "AI Service Integration & Endpoint", "description": "Backend API connecting project context to LLM service."},
        ]
        explanation = (
            "AI/LLM functionality requires user interaction UI (4h frontend), orchestration backend (4h backend), light storage (1h database), "
            "external AI API integration (4h integration), and response validation testing (2h testing)."
        )
    elif any(k in text for k in ["email", "notification", "sms", "whatsapp", "alert", "smtp", "sendgrid"]):
        fe, be, db_h, integ, qa = 1.5, 2.0, 1.0, 2.5, 1.0
        tasks = [
            "Frontend: Notification preference or trigger feedback UI",
            "Backend: Notification event dispatcher and template rendering",
            "Database: Notification log / user preference fields",
            "API Integration: Email/SMS provider (SMTP/webhook) hook",
            "Testing: Delivery trigger and template rendering tests",
        ]
        deliverables = [
            {"title": "Automated Notification Workflow", "description": "Transactional templates and delivery service hook."},
        ]
        explanation = (
            "Automated notifications require minimal UI feedback (1.5h frontend), dispatcher logic (2h backend), log tracking (1h database), "
            "email/SMS provider integration (2.5h API integration), and verification (1h testing)."
        )
    elif any(k in text for k in ["dark mode", "theme toggle", "animation", "layout tweak", "faq", "banner", "carousel", "static", "css", "styling"]):
        fe, be, db_h, integ, qa = 3.0, 0.0, 0.0, 0.0, 1.0
        tasks = [
            "Frontend: UI styling, responsive layout, and client-side interaction",
            "Testing: Cross-viewport responsive and UI verification",
        ]
        deliverables = [
            {"title": f"{title.strip() or 'UI Enhancement'}", "description": "Responsive frontend component and styling updates."},
        ]
        explanation = (
            "This is a frontend-only enhancement requiring UI/component work (3h frontend) and visual QA (1h testing). "
            "No backend, database, or external API changes are required."
        )
    elif any(k in text for k in ["admin", "dashboard", "analytics", "report", "chart", "export", "csv", "pdf"]):
        fe, be, db_h, integ, qa = 5.0, 3.5, 1.5, 0.0, 2.0
        tasks = [
            "Frontend: Dashboard charts/tables, filters, and export controls",
            "Backend: Aggregation API endpoints and role authorization",
            "Database: Aggregation queries and indexing optimization",
            "Testing: Role access, aggregation accuracy, and UI tests",
        ]
        deliverables = [
            {"title": f"{title.strip() or 'Analytics & Admin'} View", "description": "Role-protected dashboard tables and charts."},
            {"title": "Reporting API Endpoints", "description": "Backend data aggregation and export handlers."},
        ]
        explanation = (
            "Admin/analytics functionality requires data visualization & controls (5h frontend), aggregation APIs (3.5h backend), "
            "query/index tuning (1.5h database), and QA (2h testing)."
        )
    elif any(k in text for k in ["search", "filter", "sort", "pagination", "category"]):
        fe, be, db_h, integ, qa = 3.0, 2.0, 1.0, 0.0, 1.0
        tasks = [
            "Frontend: Search bar, filter controls, and instant results state",
            "Backend: Query parsing, filtering, and paginated search endpoint",
            "Database: Searchable fields and query indexes",
            "Testing: Filter combinations and edge-case tests",
        ]
        deliverables = [
            {"title": "Search & Filter Controls", "description": "Keyword search bar and filter UI wired to backend query API."},
        ]
        explanation = (
            "Search & filtering requires interactive UI controls (3h frontend), query endpoint (2h backend), "
            "index support (1h database), and QA (1h testing)."
        )
    else:
        # Generic full-stack feature fallback proportional to description complexity
        needs_db = not any(k in text for k in ["static", "copy change", "text update", "ui only"])
        needs_api = any(k in text for k in ["api", "third-party", "third party", "webhook", "oauth", "google", "maps", "external"])
        word_count = len(description.split())
        scale = 1.5 if word_count >= 35 else 1.0
        fe = round(3.0 * scale, 1)
        be = round(2.0 * scale, 1)
        db_h = round(1.0 * scale, 1) if needs_db else 0.0
        integ = round(2.0 * scale, 1) if needs_api else 0.0
        qa = round(1.0 * scale, 1)
        tasks = [
            f"Frontend: Build {title.strip() or 'feature'} UI components and form states",
            "Backend: Implement API endpoints and validation rules",
        ]
        if needs_db:
            tasks.append("Database: Add or update schema and queries")
        if needs_api:
            tasks.append("API Integration: Connect required third-party service")
        tasks.append("Testing: Functional and integration verification")
        deliverables = [
            {"title": f"{title.strip() or 'New Feature'} Implementation", "description": description.strip()[:220]},
        ]
        explanation = (
            f"Analyzed '{title.strip() or 'feature'}' into {fe}h frontend, {be}h backend, "
            f"{db_h}h database, {integ}h integration, and {qa}h testing."
        )

    return {
        "frontend_hours": fe,
        "backend_hours": be,
        "database_hours": db_h,
        "integration_hours": integ,
        "testing_hours": qa,
        "required_tasks": tasks,
        "suggested_deliverables": deliverables,
        "explanation": explanation,
    }


async def analyze_feature_effort_and_cost(
    *,
    title: str,
    description: str,
    reason: str = "",
    hourly_rate: Optional[float] = None,
    daily_working_hours: float = 6.0,
    use_live_llm: bool = True,
) -> Dict[str, Any]:
    """
    Analyze a proposed feature description into task-level hours and apply exact, simple formulas:
      Total Additional Development Hours = sum(FE + BE + DB + Integration + Testing)
      Additional Feature Cost = Total Additional Development Hours * Hourly Rate (if configured)
      Additional Working Days = Total Additional Development Hours / Daily Working Hours
    """
    ai_mode = "rule_based"
    ai_model = "briefready-feature-estimator-v1"
    breakdown = _rule_based_feature_breakdown(title, description, reason)

    if use_live_llm and llm_service.is_live_enabled():
        try:
            user_prompt = (
                f"Proposed Feature Name: {title.strip()}\n"
                f"Feature Description: {description.strip()}\n"
                f"Reason / Context: {reason.strip() or 'Not provided'}"
            )
            raw_str, model_name = await llm_service.complete_json(
                FEATURE_ESTIMATION_SYSTEM_PROMPT,
                user_prompt,
                temperature=0.1,
            )
            parsed, _ = response_validator.parse_json_payload(raw_str)
            fe = max(0.0, min(80.0, float(parsed.get("frontend_hours", breakdown["frontend_hours"]))))
            be = max(0.0, min(80.0, float(parsed.get("backend_hours", breakdown["backend_hours"]))))
            db_h = max(0.0, min(40.0, float(parsed.get("database_hours", breakdown["database_hours"]))))
            integ = max(0.0, min(40.0, float(parsed.get("integration_hours", breakdown["integration_hours"]))))
            qa = max(0.5, min(30.0, float(parsed.get("testing_hours", breakdown["testing_hours"]))))
            if fe + be + db_h + integ + qa > 0:
                breakdown = {
                    "frontend_hours": round(fe, 2),
                    "backend_hours": round(be, 2),
                    "database_hours": round(db_h, 2),
                    "integration_hours": round(integ, 2),
                    "testing_hours": round(qa, 2),
                    "required_tasks": [str(t).strip() for t in (parsed.get("required_tasks") or breakdown["required_tasks"]) if str(t).strip()],
                    "suggested_deliverables": [
                        {"title": str(d.get("title", "")).strip(), "description": str(d.get("description", "")).strip()}
                        for d in (parsed.get("suggested_deliverables") or breakdown["suggested_deliverables"])
                        if isinstance(d, dict) and str(d.get("title", "")).strip()
                    ],
                    "explanation": str(parsed.get("explanation") or breakdown["explanation"]).strip(),
                }
                ai_mode = "live_llm"
                ai_model = model_name
        except Exception:
            pass

    work_breakdown = {
        "frontend_hours": round(float(breakdown["frontend_hours"]), 2),
        "backend_hours": round(float(breakdown["backend_hours"]), 2),
        "database_hours": round(float(breakdown["database_hours"]), 2),
        "integration_hours": round(float(breakdown["integration_hours"]), 2),
        "testing_hours": round(float(breakdown["testing_hours"]), 2),
    }
    total_hours = round(sum(work_breakdown.values()), 2)

    valid_daily = max(1.0, float(daily_working_hours or 6.0))
    working_days = round(total_hours / valid_daily, 2)
    estimated_days_int = max(1, math.ceil(working_days)) if total_hours > 0 else 0

    rate_val = float(hourly_rate) if (hourly_rate is not None and float(hourly_rate) > 0) else None
    additional_cost = round(total_hours * rate_val, 2) if rate_val is not None else 0.0

    return {
        "ai_mode": ai_mode,
        "ai_model": ai_model,
        "work_breakdown": work_breakdown,
        "estimated_development_hours": total_hours,
        "hourly_rate": rate_val,
        "hourly_rate_configured": rate_val is not None,
        "daily_working_hours": valid_daily,
        "additional_feature_cost": additional_cost,
        "additional_working_days": working_days,
        "estimated_days": estimated_days_int,
        "required_tasks": breakdown["required_tasks"],
        "suggested_deliverables": breakdown["suggested_deliverables"],
        "ai_estimation_explanation": breakdown["explanation"],
    }
