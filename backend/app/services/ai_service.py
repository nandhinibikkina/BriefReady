import json
from typing import Any, Dict, List, Optional
from .llm import (
    brief_generator,
    llm_service,
    prompt_manager,
    response_validator,
)


def _default_assumption_hourly_rate(currency: str, experience_years: int = 0) -> float:
    cur = (currency or "₹").strip()
    is_inr = cur in {"₹", "INR", "Rs", "Rs."}
    if experience_years >= 8:
        return 1800.0 if is_inr else 85.0
    if experience_years >= 5:
        return 1300.0 if is_inr else 60.0
    if experience_years >= 2:
        return 900.0 if is_inr else 40.0
    if experience_years == 1:
        return 600.0 if is_inr else 25.0
    return 800.0 if is_inr else 35.0


def _generate_rule_based_suggestions(
    project: Dict[str, Any],
    brief_content: Dict[str, Any],
    hourly_rate: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Generate contextual, optional feature suggestions priced strictly by engineering hours × rate assumption (never client budget)."""
    confirmed_text = " ".join(brief_content.get("confirmed_requirements", [])).lower()
    desc_text = (project.get("description") or "").lower()
    combined = f"{confirmed_text} {desc_text}"
    rate = float(hourly_rate) if hourly_rate and hourly_rate > 0 else _default_assumption_hourly_rate(project.get("currency", "₹"))

    catalog = [
        {
            "key": "chatbot",
            "skip_if": ["chatbot", "ai assistant"],
            "title": "AI Chatbot Assistant",
            "category": "AI & Customer Support",
            "purpose": "Provide instant 24/7 answers to customer questions about products, pricing, and contact details.",
            "expected_benefit": "Reduces manual support inquiries, guides shoppers to relevant products, and boosts conversion rates.",
            "estimated_hours": 18,
            "estimated_days": 3,
            "suggested_deliverables": [
                {"title": "Chatbot UI Widget", "description": "Responsive floating chat interface integrated across site pages.", "category": "Optional Feature"},
                {"title": "Chatbot Backend & FAQ Integration", "description": "Connect AI/FAQ knowledge base with product catalog context.", "category": "Optional Feature"},
            ],
        },
        {
            "key": "admin",
            "skip_if": ["admin dashboard", "admin panel"],
            "title": "Admin Product & Order Dashboard",
            "category": "Operations & Management",
            "purpose": "Allow the business owner to add, edit, or archive products and monitor incoming orders without developer help.",
            "expected_benefit": "Eliminates ongoing maintenance costs for catalog updates and centralizes order visibility.",
            "estimated_hours": 24,
            "estimated_days": 4,
            "suggested_deliverables": [
                {"title": "Admin Authentication & Protected Portal", "description": "Role-secured admin login and dashboard shell.", "category": "Optional Feature"},
                {"title": "Product CRUD & Order Status Table", "description": "Create/edit/delete products with image URLs, pricing, and stock status.", "category": "Optional Feature"},
            ],
        },
        {
            "key": "search",
            "skip_if": ["search and filter", "search bar"],
            "title": "Smart Product Search & Filtering",
            "category": "UX & Discovery",
            "purpose": "Enable visitors to search products by keyword and filter by category or price range.",
            "expected_benefit": "Improves product discoverability and reduces bounce rates as the catalog grows.",
            "estimated_hours": 12,
            "estimated_days": 2,
            "suggested_deliverables": [
                {"title": "Real-time Search Bar & Filter Sidebar", "description": "Category, price range, and sort controls.", "category": "Optional Feature"},
            ],
        },
        {
            "key": "email",
            "skip_if": ["email notification", "transactional email"],
            "title": "Automated Email Notifications",
            "category": "Communication",
            "purpose": "Send instant confirmation emails for contact form inquiries and shopping cart order requests.",
            "expected_benefit": "Builds immediate customer trust and ensures the team never misses a lead or order.",
            "estimated_hours": 10,
            "estimated_days": 2,
            "suggested_deliverables": [
                {"title": "Email Templates & SMTP/API Hook", "description": "Branded inquiry and order confirmation email workflows.", "category": "Optional Feature"},
            ],
        },
        {
            "key": "security",
            "skip_if": ["rate limiting", "security hardening"],
            "title": "Security Hardening & Form Spam Protection",
            "category": "Security & Reliability",
            "purpose": "Add input sanitization, API rate limiting, and anti-spam protection on public forms and endpoints.",
            "expected_benefit": "Protects business inbox and store endpoints from automated abuse and vulnerabilities.",
            "estimated_hours": 6,
            "estimated_days": 1,
            "suggested_deliverables": [
                {"title": "Rate Limiting & Validation Middleware", "description": "Server-side validation, CORS hardening, and anti-spam protection.", "category": "Optional Feature"},
            ],
        },
    ]

    suggestions = []
    for item in catalog:
        if any(skip in combined for skip in item["skip_if"]):
            continue
        est_cost = round(item["estimated_hours"] * rate, 2)
        suggestions.append(
            {
                "title": item["title"],
                "category": item["category"],
                "purpose": item["purpose"],
                "expected_benefit": item["expected_benefit"],
                "estimated_days": item["estimated_days"],
                "estimated_cost": float(est_cost),
                "suggested_deliverables": item["suggested_deliverables"],
            }
        )
    return suggestions[:5]


async def generate_project_brief(
    raw_client_request: str,
    project: Optional[Dict[str, Any]] = None,
    source_request: Optional[Dict[str, Any]] = None,
    memory_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a structured project brief using the modular ProjectBriefGenerator."""
    return await brief_generator.generate(
        raw_client_request,
        project=project,
        source_request=source_request,
        memory_summary=memory_summary,
    )


async def generate_ai_suggestions(
    project: Dict[str, Any],
    brief_content: Dict[str, Any],
    hourly_rate: Optional[float] = None,
    experience_years: int = 0,
) -> Dict[str, Any]:
    """Generate optional improvement suggestions for a project brief without copying client budget or altering official scope."""
    resolved_rate = (
        float(hourly_rate)
        if hourly_rate and hourly_rate > 0
        else _default_assumption_hourly_rate(project.get("currency", "₹"), experience_years)
    )
    if llm_service.is_live_enabled():
        user_prompt = (
            f"Project: {project.get('name')} | Currency: {project.get('currency', '₹')} | "
            f"Hourly Rate Assumption: {resolved_rate}/hr | Duration Target: {project.get('duration_days')} days\n"
            f"Confirmed Requirements: {json.dumps(brief_content.get('confirmed_requirements', []))}\n"
            f"Missing Information: {json.dumps(brief_content.get('missing_information', []))}"
        )
        try:
            raw_str, model_name = await llm_service.complete_json(
                prompt_manager.get_system_prompt("suggestions"), user_prompt
            )
            raw_json, _ = response_validator.parse_json_payload(raw_str)
            suggestions = raw_json.get("suggestions") or []
            return {
                "ai_mode": "live_llm",
                "ai_model": model_name,
                "ai_notice": f"Suggestions generated by Live LLM ({model_name}) using effort × hourly rate ({resolved_rate}/hr). Never alters official scope automatically.",
                "suggestions": suggestions,
            }
        except Exception as exc:
            return {
                "ai_mode": "rule_based",
                "ai_model": "briefready-suggester-v2",
                "ai_notice": f"External LLM unavailable ({type(exc).__name__}); used BriefReady effort-based suggestion analyzer ({resolved_rate}/hr).",
                "suggestions": _generate_rule_based_suggestions(project, brief_content, resolved_rate),
            }

    return {
        "ai_mode": "rule_based",
        "ai_model": "briefready-suggester-v2",
        "ai_notice": f"Calculated from estimated effort hours × editable hourly rate ({resolved_rate}/hr). Suggestions never alter official scope automatically.",
        "suggestions": _generate_rule_based_suggestions(project, brief_content, resolved_rate),
    }
