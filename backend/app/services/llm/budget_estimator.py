import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from ...models.budget_estimation import (
    BudgetEstimationOut,
    BudgetEstimationRequest,
    BudgetParameterAnalysis,
    ClientBudgetComparison,
    CostBreakdown,
    EstimationChangeSummary,
    FeatureEffortItem,
    HourlyRateAssumption,
    PotentialAdditionalCostItem,
    TimelineEstimate,
    TimelineMilestone,
)
from ..auth_service import new_id, utc_now_iso
from .llm_service import format_currency_value, llm_service
from .memory_service import memory_service
from .prompt_manager import prompt_manager
from .response_validator import response_validator

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "of", "on", "or", "should", "that", "the", "this",
    "to", "will", "with", "application", "feature", "system", "platform", "website",
    "page", "module", "support", "including", "using", "build", "create",
}


def _clean_requirement_text(text: str) -> str:
    cleaned = re.sub(r"^\[(Clarified|Scope Approved|UNCONFIRMED)\]\s*", "", text.strip(), flags=re.I)
    return cleaned.strip(" -•\t\n")


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]{2,}", text.lower()))
    return {t for t in tokens if t not in _STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _canonical_module(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ["auth", "login", "signup", "register", "jwt", "oauth", "rbac", "role", "2fa", "security", "permission"]):
        return "Authentication & Security"
    if any(k in low for k in ["payment", "checkout", "stripe", "razorpay", "paypal", "billing", "invoice", "subscription"]):
        return "Payments & Checkout"
    if any(k in low for k in ["cart", "catalog", "product", "inventory", "sku", "shop", "store", "order", "ecommerce"]):
        return "Catalog & Orders"
    if any(k in low for k in ["admin", "dashboard", "cms", "moderation", "analytics", "reporting", "chart"]):
        return "Admin & Analytics"
    if any(k in low for k in ["ai", "llm", "chatbot", "ml", "recommendation", "nlp", "openai", "groq", "embedding"]):
        return "AI & Intelligent Automation"
    if any(k in low for k in ["database", "schema", "mongodb", "postgres", "sql", "migration", "redis"]):
        return "Database & Data Layer"
    if any(k in low for k in ["deploy", "hosting", "docker", "ci/cd", "cloud", "aws", "vercel", "nginx", "ssl"]):
        return "Deployment & Hosting"
    if any(k in low for k in ["email", "notification", "sms", "webhook", "api integration", "third-party", "third party", "maps", "shipping"]):
        return "Integrations & Notifications"
    if any(k in low for k in ["design", "ui/ux", "ui ", "ux ", "figma", "wireframe", "responsive", "theme", "hero", "landing"]):
        return "UI/UX & Frontend Experience"
    return "Core Functional Module"


def _detect_domain(combined_text: str, skills: List[str]) -> str:
    low = f"{combined_text} {' '.join(skills)}".lower()
    if any(k in low for k in ["ecommerce", "e-commerce", "shopping cart", "checkout", "product catalog", "skincare", "bakery", "storefront"]):
        return "E-Commerce Web Application"
    if any(k in low for k in ["ai", "llm", "chatbot", "machine learning", "nlp", "rag", "recommendation engine"]):
        return "AI / Machine Learning Application"
    if any(k in low for k in ["fintech", "banking", "wallet", "ledger", "loan", "kyc", "billing platform"]):
        return "FinTech / Payments Platform"
    if any(k in low for k in ["mobile app", "react native", "flutter", "ios", "android"]):
        return "Mobile / Cross-Platform Application"
    if any(k in low for k in ["saas", "multi-tenant", "subscription", "crm", "erp", "workflow"]):
        return "SaaS Web Platform"
    if any(k in low for k in ["portfolio", "landing page", "brochure", "showcase", "clinic", "restaurant website"]) and not any(
        k in low for k in ["dashboard", "payment", "admin panel", "database"]
    ):
        return "Portfolio / Marketing Website"
    if any(k in low for k in ["dashboard", "portal", "internal tool", "inventory", "booking"]):
        return "Business Portal & Dashboard"
    return "Custom Web Application"


def _match_technologies(feature_text: str, module: str, project_skills: List[str], freelancer_skills: List[str]) -> List[str]:
    text_low = feature_text.lower()
    pool = []
    for s in project_skills + freelancer_skills:
        s_clean = s.strip()
        if s_clean and s_clean not in pool:
            pool.append(s_clean)

    matched: List[str] = []
    for tech in pool:
        if tech.lower() in text_low:
            matched.append(tech)

    # Map standard layer technologies from project/freelancer skills
    fe_skills = [t for t in pool if t.lower() in {"react", "next.js", "vue", "angular", "tailwind", "tailwind css", "html", "css", "typescript", "javascript", "figma", "ui design", "flutter", "react native"}]
    be_skills = [t for t in pool if t.lower() in {"python", "fastapi", "django", "flask", "node.js", "express", "java", "spring boot", "go", "rest api"}]
    db_skills = [t for t in pool if t.lower() in {"mongodb", "postgresql", "mysql", "redis", "firebase", "sql", "prisma"}]

    if module == "UI/UX & Frontend Experience":
        matched.extend(fe_skills[:3] or ["Responsive UI Framework"])
    elif module == "Database & Data Layer":
        matched.extend(db_skills[:2] or ["Database Schema & Indexing"])
    elif module == "Deployment & Hosting":
        matched.extend([t for t in pool if t.lower() in {"docker", "aws", "gcp", "azure", "nginx", "ci/cd"}] or ["Cloud Hosting & HTTPS"])
    elif module == "AI & Intelligent Automation":
        matched.extend([t for t in pool if t.lower() in {"python", "fastapi", "openai", "groq", "langchain", "pytorch", "tensorflow"}] or ["LLM / AI API Integration"])
    else:
        matched.extend(fe_skills[:2])
        matched.extend(be_skills[:2])
        if any(k in text_low for k in ["store", "save", "database", "crud", "catalog", "order", "user", "auth", "history", "record"]):
            matched.extend(db_skills[:1] or ["Database Persistence"])

    dedup: List[str] = []
    for t in matched:
        if t and t not in dedup:
            dedup.append(t)
    return dedup[:5] or (pool[:3] if pool else ["Web Stack (TBD)"])


def _estimate_feature_hours(
    text: str,
    module: str,
    project_skills: List[str],
    freelancer_skills: List[str],
) -> Dict[str, Any]:
    low = text.lower()

    is_static_ui = any(
        k in low
        for k in [
            "landing", "hero", "about page", "about section", "faq", "static",
            "gallery", "branding", "typography", "brochure", "home page", "homepage",
        ]
    ) and not any(k in low for k in ["admin", "api", "payment", "auth", "database", "crud", "analytics", "filter"])

    has_complex_cues = any(
        k in low
        for k in [
            "payment", "stripe", "razorpay", "paypal", "webhook", "oauth", "2fa", "mfa",
            "rbac", "multi-tenant", "real-time", "realtime", "websocket", "ai ", "llm",
            "chatbot", "machine learning", "analytics", "dashboard", "inventory", "sync",
            "workflow", "encryption", "audit trail", "reporting", "pdf export", "upload",
        ]
    )

    has_medium_cues = any(
        k in low
        for k in [
            "auth", "login", "signup", "crud", "search", "filter", "cart", "checkout",
            "order", "catalog", "email", "notification", "form", "booking", "profile",
            "admin", "api", "database", "schema", "deploy", "hosting", "pagination",
        ]
    )

    if is_static_ui:
        complexity = "Simple"
        ui_ux, fe, be, db_h, integ, qa, deploy = 2.5, 4.0, 0.0, 0.0, 0.0, 1.5, 0.5
    elif has_complex_cues or len(_tokenize(text)) >= 14:
        complexity = "Complex"
        if module == "Payments & Checkout":
            ui_ux, fe, be, db_h, integ, qa, deploy = 3.0, 6.0, 8.0, 3.0, 6.0, 4.0, 1.0
        elif module == "AI & Intelligent Automation":
            ui_ux, fe, be, db_h, integ, qa, deploy = 2.5, 5.0, 10.0, 3.0, 6.0, 4.5, 1.0
        elif module == "Authentication & Security":
            ui_ux, fe, be, db_h, integ, qa, deploy = 2.0, 4.0, 7.0, 3.0, 2.5, 3.5, 1.0
        elif module == "Admin & Analytics":
            ui_ux, fe, be, db_h, integ, qa, deploy = 4.0, 8.0, 7.0, 3.5, 2.0, 3.5, 1.0
        else:
            ui_ux, fe, be, db_h, integ, qa, deploy = 3.0, 7.0, 8.0, 3.5, 3.5, 4.0, 1.0
    elif has_medium_cues:
        complexity = "Medium"
        if module == "Integrations & Notifications":
            ui_ux, fe, be, db_h, integ, qa, deploy = 1.0, 2.5, 4.5, 1.5, 4.0, 2.5, 0.5
        elif module == "Database & Data Layer":
            ui_ux, fe, be, db_h, integ, qa, deploy = 0.0, 0.0, 3.0, 6.0, 1.0, 2.0, 0.5
        elif module == "Deployment & Hosting":
            ui_ux, fe, be, db_h, integ, qa, deploy = 0.0, 0.0, 1.5, 1.0, 1.0, 2.0, 5.5
        elif module == "UI/UX & Frontend Experience":
            ui_ux, fe, be, db_h, integ, qa, deploy = 4.5, 6.5, 0.5, 0.0, 0.5, 2.0, 0.5
        else:
            ui_ux, fe, be, db_h, integ, qa, deploy = 2.0, 5.0, 5.0, 2.5, 1.5, 2.5, 0.5
    else:
        complexity = "Simple"
        ui_ux, fe, be, db_h, integ, qa, deploy = 2.0, 3.5, 2.0, 1.0, 0.5, 1.5, 0.5

    total = round(ui_ux + fe + be + db_h + integ + qa + deploy, 1)
    return {
        "complexity": complexity,
        "technologies": _match_technologies(text, module, project_skills, freelancer_skills),
        "ui_ux_hours": ui_ux,
        "frontend_hours": fe,
        "backend_hours": be,
        "database_hours": db_h,
        "integration_hours": integ,
        "testing_hours": qa,
        "deployment_hours": deploy,
        "total_hours": total,
    }


def _resolve_hourly_rate_assumption(
    *,
    currency: str,
    experience_years: int,
    experience_text: str,
    custom_rate: Optional[float],
    pricing_model: str,
) -> HourlyRateAssumption:
    cur = (currency or "₹").strip()
    is_inr = cur in {"₹", "INR", "Rs", "Rs."}

    if experience_years >= 8:
        tier = f"Lead / Principal ({experience_years}+ yrs)"
        tier_rate = 1800.0 if is_inr else 85.0
    elif experience_years >= 5:
        tier = f"Senior ({experience_years} yrs)"
        tier_rate = 1300.0 if is_inr else 60.0
    elif experience_years >= 2:
        tier = f"Mid-Level ({experience_years} yrs)"
        tier_rate = 900.0 if is_inr else 40.0
    elif experience_years == 1:
        tier = "Junior (1 yr)"
        tier_rate = 600.0 if is_inr else 25.0
    else:
        has_exp_text = bool((experience_text or "").strip())
        tier = experience_text.strip() if has_exp_text else "Experience Not Specified"
        tier_rate = 800.0 if is_inr else 35.0

    if custom_rate is not None and custom_rate > 0:
        return HourlyRateAssumption(
            rate=round(float(custom_rate), 2),
            currency=cur,
            pricing_model=pricing_model,  # type: ignore[arg-type]
            is_editable_assumption=False,
            rate_source_label=f"User-configured hourly rate ({pricing_model} pricing model)",
            experience_tier=tier,
            disclaimer="Calculated using the hourly rate explicitly configured for this estimation run.",
        )

    reliability_note = (
        "Freelancer experience years unavailable in profile; using editable baseline estimation assumption."
        if experience_years <= 0 and not (experience_text or "").strip()
        else f"Editable estimation assumption scaled to freelancer profile ({tier})."
    )
    return HourlyRateAssumption(
        rate=tier_rate,
        currency=cur,
        pricing_model=pricing_model,  # type: ignore[arg-type]
        is_editable_assumption=True,
        rate_source_label="Editable Estimation Assumption (Experience-Tier Baseline)",
        experience_tier=tier,
        disclaimer=(
            f"{reliability_note} This internal baseline is NOT an external market quotation and can be edited anytime."
        ),
    )


def _potential_cost_for_missing_item(text: str, hourly_rate: float) -> PotentialAdditionalCostItem:
    low = text.lower()
    if any(k in low for k in ["payment", "gateway", "stripe", "razorpay", "paypal"]):
        min_h, max_h = 8.0, 18.0
        area = "Payment Gateway Integration"
    elif any(k in low for k in ["shipping", "logistics", "delivery", "tax", "gst"]):
        min_h, max_h = 6.0, 16.0
        area = "Shipping / Tax Rules Engine"
    elif any(k in low for k in ["catalog", "inventory", "product", "sku", "variant", "size"]):
        min_h, max_h = 6.0, 14.0
        area = "Catalog Scale & Variant Management"
    elif any(k in low for k in ["admin", "role", "permission", "rbac"]):
        min_h, max_h = 6.0, 16.0
        area = "Admin & Role Permissions"
    elif any(k in low for k in ["hosting", "domain", "deploy", "cloud", "ssl", "server"]):
        min_h, max_h = 4.0, 10.0
        area = "Deployment & Hosting Setup"
    elif any(k in low for k in ["email", "notification", "sms", "whatsapp"]):
        min_h, max_h = 4.0, 10.0
        area = "Automated Notifications"
    elif any(k in low for k in ["ai", "chatbot", "analytics", "ml"]):
        min_h, max_h = 10.0, 24.0
        area = "AI / Analytics Capability"
    else:
        min_h, max_h = 4.0, 12.0
        area = "Unclarified Scope Area"

    return PotentialAdditionalCostItem(
        area=area,
        reason=text,
        min_hours=min_h,
        max_hours=max_h,
        min_cost=round(min_h * hourly_rate, 2),
        max_cost=round(max_h * hourly_rate, 2),
    )


def _build_estimation_diff(prev: Optional[Dict[str, Any]], curr: BudgetEstimationOut) -> Optional[EstimationChangeSummary]:
    if not prev:
        return None
    prev_cost = prev.get("cost_breakdown", {}) or {}
    prev_param = prev.get("parameter_analysis", {}) or {}
    prev_time = prev.get("timeline_estimate", {}) or {}

    prev_rec = float(prev_cost.get("recommended_budget", 0) or 0)
    prev_hours = float(prev_param.get("estimated_development_hours", 0) or 0)
    prev_days = int(prev_time.get("estimated_working_days", 0) or 0)
    prev_feats = int(prev_param.get("confirmed_features_count", 0) or 0)

    budget_delta = round(curr.cost_breakdown.recommended_budget - prev_rec, 2)
    hours_delta = round(curr.parameter_analysis.estimated_development_hours - prev_hours, 1)
    days_delta = curr.timeline_estimate.estimated_working_days - prev_days
    feats_delta = curr.parameter_analysis.confirmed_features_count - prev_feats

    changes: List[str] = []
    if feats_delta != 0:
        sign = "+" if feats_delta > 0 else ""
        changes.append(f"Confirmed features count changed by {sign}{feats_delta} (now {curr.parameter_analysis.confirmed_features_count}).")
    if hours_delta != 0:
        sign = "+" if hours_delta > 0 else ""
        changes.append(f"Estimated development effort changed by {sign}{hours_delta} hrs (now {curr.parameter_analysis.estimated_development_hours} hrs).")
    if budget_delta != 0:
        sign = "+" if budget_delta > 0 else ""
        changes.append(
            f"Recommended budget changed by {sign}{format_currency_value(budget_delta, curr.currency)} "
            f"(from {format_currency_value(prev_rec, curr.currency)} to {format_currency_value(curr.cost_breakdown.recommended_budget, curr.currency)})."
        )
    if days_delta != 0:
        sign = "+" if days_delta > 0 else ""
        changes.append(f"Estimated timeline changed by {sign}{days_delta} working day(s).")

    prev_rate = float((prev.get("hourly_rate_assumption") or {}).get("rate", 0) or 0)
    if prev_rate and prev_rate != curr.hourly_rate_assumption.rate:
        changes.append(
            f"Hourly rate updated from {format_currency_value(prev_rate, curr.currency)}/hr to {format_currency_value(curr.hourly_rate_assumption.rate, curr.currency)}/hr."
        )
    prev_missing = len(prev.get("missing_or_unclear_items") or [])
    curr_missing = len(curr.missing_or_unclear_items)
    if curr_missing != prev_missing:
        changes.append(f"Missing/unclear items changed from {prev_missing} to {curr_missing}.")

    if not changes:
        changes.append("Estimation inputs and confirmed scope matched the previous calculation.")

    return EstimationChangeSummary(
        previous_estimation_id=prev.get("id"),
        previous_recommended_budget=prev_rec,
        recommended_budget_delta=budget_delta,
        hours_delta=hours_delta,
        working_days_delta=days_delta,
        confirmed_features_delta=feats_delta,
        changes=changes,
    )


class BudgetEstimatorEngine:
    """
    Independent, explainable 16-parameter project effort, budget, and timeline estimator.
    Never copies client budget; never counts unapproved proposals as confirmed scope.
    """

    async def estimate(
        self,
        db: AsyncIOMotorDatabase,
        *,
        project: Dict[str, Any],
        config: BudgetEstimationRequest,
        user: Dict[str, Any],
    ) -> BudgetEstimationOut:
        project_id = project["id"]
        currency = (project.get("currency") or "₹").strip() or "₹"

        # 1. Gather authoritative project artifacts from MongoDB (strictly isolated per project)
        source_request = None
        if project.get("request_id"):
            source_request = await db.project_requests.find_one(
                {"id": project["request_id"]}, {"_id": 0, "attachments.data_base64": 0}
            )

        brief_doc = await db.project_briefs.find_one({"project_id": project_id}, {"_id": 0})
        current_brief = (brief_doc or {}).get("current_brief") or {}

        req_analysis = await db.project_requirements.find_one({"project_id": project_id}, {"_id": 0})
        deliverables = await db.deliverables.find({"project_id": project_id}, {"_id": 0}).sort("created_at", 1).to_list(length=500)

        all_proposals = await db.feature_proposals.find({"project_id": project_id}, {"_id": 0}).to_list(length=300)
        approved_proposals = [p for p in all_proposals if p.get("status") == "approved"]
        unapproved_proposals = [p for p in all_proposals if p.get("status") != "approved"]

        memory_summary = await memory_service.build_isolated_project_memory(db, project_id)
        answered_clarifications = memory_summary.get("answered_clarifications") or []
        combined_answers_text = (memory_summary.get("combined_answers_text") or "").lower()

        freelancer = await db.users.find_one(
            {"id": project.get("freelancer_id")},
            {"_id": 0, "password_hash": 0},
        )
        freelancer_skills = list((freelancer or {}).get("skills") or [])
        project_skills = list(project.get("required_skills") or [])
        exp_years = int((freelancer or {}).get("experience_years") or 0)
        exp_text = str((freelancer or {}).get("experience") or "")

        # 2. Collect confirmed candidate work items (strictly excluding unapproved proposals and [UNCONFIRMED] assumptions)
        candidates: List[Tuple[str, str]] = []  # (text, source)

        for req in current_brief.get("confirmed_requirements") or []:
            if "[UNCONFIRMED]" in str(req).upper():
                continue
            txt = _clean_requirement_text(str(req))
            if txt:
                src = "clarified_answer" if "[clarified]" in str(req).lower() else "confirmed_requirement"
                candidates.append((txt, src))

        if deliverables:
            for d in deliverables:
                title = (d.get("title") or "").strip()
                desc = (d.get("description") or "").strip()
                txt = f"{title}: {desc}" if desc and desc.lower() not in title.lower() else title
                if txt:
                    src = "approved_proposal" if d.get("source") == "proposal" else "deliverable"
                    candidates.append((txt, src))
        else:
            for d in current_brief.get("deliverables_checklist") or []:
                title = (d.get("title") or "").strip()
                desc = (d.get("description") or "").strip()
                txt = f"{title}: {desc}" if desc and desc.lower() not in title.lower() else title
                if txt:
                    candidates.append((txt, "deliverable"))

        for ap in approved_proposals:
            title = (ap.get("title") or "").strip()
            desc = (ap.get("description") or "").strip()
            txt = f"{title} — {desc}" if desc else title
            if txt:
                candidates.append((txt, "approved_proposal"))

        # Incorporate confirmed clarified answers directly if not already applied to brief
        existing_candidate_tokens = [_tokenize(c[0]) for c in candidates]
        for ans in answered_clarifications:
            ans_text = (ans.get("answer") or "").strip()
            q_text = (ans.get("question") or "").strip()
            if not ans_text or len(ans_text) < 3:
                continue
            # Avoid adding pure "not sure" / "no" non-feature answers
            if ans_text.lower() in {"yes", "no", "ok", "okay", "tbd", "not sure", "don't know"}:
                continue
            combined_qa = f"{q_text} -> {ans_text}"
            qa_tokens = _tokenize(ans_text)
            already_represented = any(_jaccard(qa_tokens, tok) >= 0.45 for tok in existing_candidate_tokens)
            if not already_represented and qa_tokens:
                candidates.append((f"Clarified Requirement: {combined_qa}", "clarified_answer"))
                existing_candidate_tokens.append(qa_tokens)

        # Fallback if no brief/deliverables exist yet: inspect requirement extraction or raw description
        if not candidates and req_analysis:
            ext = req_analysis.get("extraction") or {}
            for item in ext.get("classified_requirements") or []:
                if item.get("status") == "Confirmed":
                    candidates.append((_clean_requirement_text(item.get("statement", "")), "confirmed_requirement"))

        if not candidates:
            raw_desc = (
                (source_request or {}).get("detailed_requirements")
                or (source_request or {}).get("project_description")
                or project.get("description")
                or ""
            )
            sentences = [s.strip(" .•-\n") for s in re.split(r"[\n.;]+", raw_desc) if len(s.strip()) >= 8]
            for s in sentences[:8]:
                candidates.append((s, "confirmed_requirement"))
            if not candidates and project.get("name"):
                candidates.append((f"Core implementation for {project['name']}", "project_architecture"))

        # 3. Deduplicate overlapping work items so nothing is double-counted
        dedup_items: List[Dict[str, Any]] = []
        deduplicated_overlaps: List[str] = []

        for raw_text, src in candidates:
            tokens = _tokenize(raw_text)
            module = _canonical_module(raw_text)
            merged_idx: Optional[int] = None
            for idx, existing in enumerate(dedup_items):
                sim = _jaccard(tokens, existing["tokens"])
                same_mod = existing["module"] == module
                if sim >= 0.48 or (same_mod and sim >= 0.30):
                    merged_idx = idx
                    break
            if merged_idx is not None:
                target = dedup_items[merged_idx]
                note = f"Merged '{raw_text[:80]}' ({src}) into '{target['feature_name'][:60]}' to avoid double counting."
                target["notes"].append(note)
                deduplicated_overlaps.append(note)
                target["tokens"] |= tokens
                if len(raw_text) > len(target["full_text"]):
                    target["full_text"] = raw_text
            else:
                short_title = raw_text.split(":")[0].split("—")[0].strip()
                if len(short_title) > 90:
                    short_title = short_title[:87] + "..."
                dedup_items.append(
                    {
                        "id": f"feat-{len(dedup_items) + 1}",
                        "feature_name": short_title or raw_text[:80],
                        "full_text": raw_text,
                        "module": module,
                        "source": src,
                        "tokens": tokens,
                        "notes": [],
                    }
                )

        # Ensure foundational architecture/deployment isn't omitted if all items are purely functional,
        # but NEVER double count if deployment/DB already exists in effort items.
        existing_modules = {d["module"] for d in dedup_items}
        if "Deployment & Hosting" not in existing_modules and len(dedup_items) >= 2:
            dedup_items.append(
                {
                    "id": f"feat-{len(dedup_items) + 1}",
                    "feature_name": "Environment Setup, Integration QA & Production Deployment",
                    "full_text": "Configure staging/production environment, HTTPS, environment secrets, and end-to-end QA smoke verification.",
                    "module": "Deployment & Hosting",
                    "source": "project_architecture",
                    "tokens": {"deployment", "hosting", "qa", "environment"},
                    "notes": ["Added once at project level (not duplicated per feature)."],
                }
            )

        # 4. Compute deterministic baseline effort breakdown per deduplicated feature
        effort_items: List[FeatureEffortItem] = []
        for item in dedup_items:
            est = _estimate_feature_hours(
                item["full_text"],
                item["module"],
                project_skills,
                freelancer_skills,
            )
            effort_items.append(
                FeatureEffortItem(
                    id=item["id"],
                    feature_name=item["feature_name"],
                    module=item["module"],
                    source=item["source"],
                    complexity=est["complexity"],
                    technologies=est["technologies"],
                    ui_ux_hours=est["ui_ux_hours"],
                    frontend_hours=est["frontend_hours"],
                    backend_hours=est["backend_hours"],
                    database_hours=est["database_hours"],
                    integration_hours=est["integration_hours"],
                    testing_hours=est["testing_hours"],
                    deployment_hours=est["deployment_hours"],
                    total_hours=est["total_hours"],
                    deduplication_note=" | ".join(item["notes"]),
                )
            )

        # 5. Collect unresolved missing & unclear items (filtering out resolved by client clarification answers)
        raw_missing: List[str] = []
        for m in current_brief.get("missing_information") or []:
            if str(m).strip():
                raw_missing.append(str(m).strip())
        for u in current_brief.get("unclear_requirements") or []:
            if str(u).strip():
                raw_missing.append(str(u).strip())
        if req_analysis:
            miss_det = req_analysis.get("missing_info_detection") or {}
            for mi in miss_det.get("missing_items") or []:
                if not mi.get("resolved") and mi.get("description"):
                    raw_missing.append(f"{mi.get('area', 'Scope')}: {mi['description']}")
            amb_det = req_analysis.get("ambiguity_detection") or {}
            for am in amb_det.get("ambiguities") or []:
                if am.get("issue"):
                    raw_missing.append(str(am["issue"]).strip())

        # Deduplicate missing items and drop any clearly answered by client clarifications
        missing_or_unclear: List[str] = []
        seen_miss_toks: List[set[str]] = []
        answer_tokens = _tokenize(combined_answers_text)
        for m_text in raw_missing:
            m_toks = _tokenize(m_text)
            if not m_toks:
                continue
            # Check if client clarification answers directly addressed key domain nouns
            resolved_topics = [
                ("payment", ["stripe", "razorpay", "paypal", "cod", "cash on delivery", "upi"]),
                ("shipping", ["shipping", "delivery", "pickup", "flat rate", "courier"]),
                ("hosting", ["aws", "vercel", "render", "digitalocean", "netlify", "heroku", "client hosting"]),
                ("catalog", ["products", "items", "sku", "variants", "categories"]),
                ("email", ["smtp", "sendgrid", "resend", "mailgun", "email notification"]),
            ]
            is_resolved = False
            low_m = m_text.lower()
            for topic, answer_cues in resolved_topics:
                if topic in low_m and any(cue in combined_answers_text for cue in answer_cues):
                    is_resolved = True
                    break
            if not is_resolved and answer_tokens and len(m_toks & answer_tokens) >= max(2, len(m_toks) // 2):
                is_resolved = True
            if is_resolved:
                continue
            if any(_jaccard(m_toks, st) >= 0.55 for st in seen_miss_toks):
                continue
            seen_miss_toks.append(m_toks)
            missing_or_unclear.append(m_text)

        unconfirmed_assumptions: List[str] = [
            str(a).strip() for a in (current_brief.get("suggested_assumptions") or []) if str(a).strip()
        ]
        if not unconfirmed_assumptions and missing_or_unclear:
            unconfirmed_assumptions.append(
                "[UNCONFIRMED] Missing details above are excluded from Base Development Cost and tracked separately as potential add-ons."
            )

        # 6. Optional Live LLM refinement of feature hours (NEVER receives client budget so it cannot copy it!)
        all_confirmed_text = " ".join(item["full_text"] for item in dedup_items)
        domain_label = _detect_domain(f"{project.get('name', '')} {all_confirmed_text}", project_skills + freelancer_skills)
        ai_mode = "rule_based"
        ai_model = "briefready-estimator-v1"
        ai_notice = "Calculated with BriefReady deterministic 16-parameter engineering estimator."
        calc_narrative = ""
        llm_deployment_notes = ""

        if config.include_live_llm_enhancement and llm_service.is_live_enabled():
            try:
                compact_features = [
                    {
                        "id": f.id,
                        "feature_name": f.feature_name,
                        "module": f.module,
                        "source": f.source,
                    }
                    for f in effort_items
                ]
                user_prompt = (
                    f"Project Title: {project.get('name', 'Untitled')}\n"
                    f"Project Description: {(project.get('description') or '')[:800]}\n"
                    f"Requested Skills/Tech: {', '.join(project_skills) or 'Not specified'}\n"
                    f"Freelancer Skills: {', '.join(freelancer_skills) or 'Not specified'} | Experience Years: {exp_years}\n"
                    f"Pricing Model: {config.pricing_model}\n"
                    f"Deduplicated Confirmed Features (estimate ONLY these): {json.dumps(compact_features)}\n"
                    f"Unresolved Missing Items (do NOT include in confirmed feature hours): {json.dumps(missing_or_unclear[:8])}"
                )
                raw_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("budget_estimation"),
                    user_prompt,
                    temperature=0.1,
                )
                raw_json, _ = response_validator.parse_json_payload(raw_str)
                llm_feats = {str(f.get("id")): f for f in (raw_json.get("feature_estimates") or []) if f.get("id")}
                if llm_feats:
                    updated_effort: List[FeatureEffortItem] = []
                    for item in effort_items:
                        lf = llm_feats.get(item.id)
                        if lf:
                            ui_ux = max(0.0, min(40.0, float(lf.get("ui_ux_hours", item.ui_ux_hours))))
                            fe = max(0.0, min(80.0, float(lf.get("frontend_hours", item.frontend_hours))))
                            be = max(0.0, min(80.0, float(lf.get("backend_hours", item.backend_hours))))
                            db_h = max(0.0, min(40.0, float(lf.get("database_hours", item.database_hours))))
                            integ = max(0.0, min(40.0, float(lf.get("integration_hours", item.integration_hours))))
                            qa = max(0.5, min(30.0, float(lf.get("testing_hours", item.testing_hours))))
                            dep = max(0.0, min(20.0, float(lf.get("deployment_hours", item.deployment_hours))))
                            tot = round(ui_ux + fe + be + db_h + integ + qa + dep, 1)
                            if tot > 0:
                                comp = lf.get("complexity") if lf.get("complexity") in ("Simple", "Medium", "Complex") else item.complexity
                                techs = [str(t).strip() for t in (lf.get("technologies") or []) if str(t).strip()] or item.technologies
                                updated_effort.append(
                                    item.model_copy(
                                        update={
                                            "complexity": comp,
                                            "technologies": techs[:6],
                                            "ui_ux_hours": round(ui_ux, 1),
                                            "frontend_hours": round(fe, 1),
                                            "backend_hours": round(be, 1),
                                            "database_hours": round(db_h, 1),
                                            "integration_hours": round(integ, 1),
                                            "testing_hours": round(qa, 1),
                                            "deployment_hours": round(dep, 1),
                                            "total_hours": tot,
                                        }
                                    )
                                )
                                continue
                        updated_effort.append(item)
                    effort_items = updated_effort
                    if raw_json.get("project_type_and_domain"):
                        domain_label = str(raw_json["project_type_and_domain"]).strip()
                    if raw_json.get("calculation_narrative"):
                        calc_narrative = str(raw_json["calculation_narrative"]).strip()
                    if raw_json.get("deployment_notes"):
                        llm_deployment_notes = str(raw_json["deployment_notes"]).strip()
                    ai_mode = "live_llm"
                    ai_model = model_name
                    ai_notice = f"Effort hours analyzed by Live LLM ({model_name}); all costs, totals & client budget comparison computed deterministically."
            except Exception:
                pass

        # 7. Aggregate 16 parameters & exact deterministic cost math
        rate_assumption = _resolve_hourly_rate_assumption(
            currency=currency,
            experience_years=exp_years,
            experience_text=exp_text,
            custom_rate=config.hourly_rate,
            pricing_model=config.pricing_model,
        )
        rate = rate_assumption.rate

        total_ui_ux_h = round(sum(f.ui_ux_hours for f in effort_items), 1)
        total_fe_h = round(sum(f.frontend_hours for f in effort_items), 1)
        total_be_h = round(sum(f.backend_hours for f in effort_items), 1)
        total_db_integ_h = round(sum(f.database_hours + f.integration_hours for f in effort_items), 1)
        total_qa_h = round(sum(f.testing_hours for f in effort_items), 1)
        total_deploy_h = round(sum(f.deployment_hours for f in effort_items), 1)
        total_dev_hours = round(
            total_ui_ux_h + total_fe_h + total_be_h + total_db_integ_h + total_qa_h + total_deploy_h,
            1,
        )

        # Complexity classification driven strictly by features, integrations, security, and total effort
        detected_integrations: List[str] = []
        integration_keywords = {
            "Payment Gateway": ["payment", "stripe", "razorpay", "paypal", "checkout", "billing"],
            "Email / SMTP Notifications": ["email", "smtp", "sendgrid", "notification"],
            "AI / LLM API": ["ai", "llm", "chatbot", "groq", "openai", "nlp"],
            "Third-Party Webhooks / REST APIs": ["webhook", "third-party", "third party", "maps", "shipping api", "oauth"],
        }
        low_all = all_confirmed_text.lower()
        for label, keys in integration_keywords.items():
            if any(k in low_all for k in keys):
                detected_integrations.append(label)

        detected_security: List[str] = []
        security_keywords = {
            "User Authentication / JWT": ["auth", "login", "signup", "jwt", "session"],
            "Role-Based Access Control (RBAC)": ["role", "admin", "rbac", "permission"],
            "Input Validation & Rate Limiting": ["security", "validation", "rate limit", "spam", "encryption", "2fa", "mfa"],
        }
        for label, keys in security_keywords.items():
            if any(k in low_all for k in keys):
                detected_security.append(label)

        complex_count = sum(1 for f in effort_items if f.complexity == "Complex")
        medium_count = sum(1 for f in effort_items if f.complexity == "Medium")
        complexity_score = min(
            100,
            len(effort_items) * 7
            + complex_count * 14
            + medium_count * 6
            + len(detected_integrations) * 8
            + len(detected_security) * 6
            + (15 if total_dev_hours >= 100 else 6 if total_dev_hours >= 45 else 0),
        )
        if complexity_score >= 60 or complex_count >= 2 or total_dev_hours >= 95:
            overall_complexity = "Complex"
        elif complexity_score >= 30 or medium_count >= 2 or total_dev_hours >= 35:
            overall_complexity = "Medium"
        else:
            overall_complexity = "Simple"

        ui_ux_complexity = "High" if total_ui_ux_h >= 14 or overall_complexity == "Complex" else ("Medium" if total_ui_ux_h >= 6 else "Low")

        # Timeline calculation
        revision_hours_per_round = 3.0 if overall_complexity == "Simple" else (4.5 if overall_complexity == "Medium" else 6.0)
        revision_hours = round(config.additional_revision_rounds * revision_hours_per_round, 1)

        dev_only_hours = total_ui_ux_h + total_fe_h + total_be_h + total_db_integ_h
        qa_only_hours = total_qa_h + total_deploy_h

        development_days = round(dev_only_hours / config.daily_working_hours, 1)
        testing_and_qa_days = round(qa_only_hours / config.daily_working_hours, 1)
        revision_buffer_days = round(revision_hours / config.daily_working_hours, 1)
        estimated_working_days = max(
            1, math.ceil((dev_only_hours + qa_only_hours + revision_hours) / config.daily_working_hours)
        )

        client_duration_days = int(project.get("duration_days") or (source_request or {}).get("duration_days") or 0)
        client_deadline = (
            project.get("deadline")
            or (source_request or {}).get("expected_deadline")
            or "Not specified"
        )
        is_deadline_realistic = True
        additional_days_needed = 0
        urgency_level = "Normal"
        auto_urgency_multiplier = 1.0

        if client_duration_days > 0:
            if estimated_working_days > client_duration_days:
                is_deadline_realistic = False
                additional_days_needed = estimated_working_days - client_duration_days
                ratio = estimated_working_days / max(1, client_duration_days)
                if ratio >= 1.4:
                    urgency_level = "Critical"
                    auto_urgency_multiplier = 1.2
                else:
                    urgency_level = "Tight"
                    auto_urgency_multiplier = 1.1
            elif estimated_working_days >= client_duration_days * 0.9:
                urgency_level = "Tight"

        effective_urgency = (
            float(config.urgency_multiplier)
            if config.urgency_multiplier is not None
            else auto_urgency_multiplier
        )

        # 8. Deterministic Cost Breakdown (strictly Base = Hours * Rate; Final = Base + Additional + Contingency)
        base_dev_cost = round(total_dev_hours * rate, 2)
        ui_ux_cost = round(total_ui_ux_h * rate, 2)
        fe_cost = round(total_fe_h * rate, 2)
        be_cost = round(total_be_h * rate, 2)
        db_integ_cost = round(total_db_integ_h * rate, 2)
        qa_deploy_cost = round((total_qa_h + total_deploy_h) * rate, 2)

        additional_items: List[Dict[str, Any]] = []
        if config.additional_revision_rounds > 0:
            rev_cost = round(revision_hours * rate, 2)
            additional_items.append(
                {
                    "label": f"Additional Revision Rounds ({config.additional_revision_rounds} × {revision_hours_per_round} hrs)",
                    "hours": revision_hours,
                    "cost": rev_cost,
                }
            )
        if config.maintenance_months > 0:
            maint_hours = round(config.maintenance_months * 4.0, 1)
            maint_cost = round(maint_hours * rate, 2)
            additional_items.append(
                {
                    "label": f"Post-Launch Maintenance ({config.maintenance_months} mo × 4 hrs/mo)",
                    "hours": maint_hours,
                    "cost": maint_cost,
                }
            )
        if effective_urgency > 1.0:
            urg_cost = round(base_dev_cost * (effective_urgency - 1.0), 2)
            additional_items.append(
                {
                    "label": f"Deadline Urgency Buffer ({effective_urgency:.2f}× compressed schedule)",
                    "hours": 0.0,
                    "cost": urg_cost,
                }
            )

        additional_costs = round(sum(i["cost"] for i in additional_items), 2)
        contingency_cost = round((base_dev_cost + additional_costs) * (config.contingency_percent / 100.0), 2)
        recommended_budget = round(base_dev_cost + additional_costs + contingency_cost, 2)

        # Uncertainty spread (widens when unclear/missing items exist)
        base_spread = 0.08 if overall_complexity == "Simple" else (0.12 if overall_complexity == "Medium" else 0.18)
        missing_spread = min(0.18, 0.035 * len(missing_or_unclear))
        pricing_spread = 0.04 if config.pricing_model == "fixed" else 0.0
        max_spread = base_spread + missing_spread + pricing_spread
        min_spread = max(0.06, base_spread * 0.65)

        estimated_min_budget = round(max(base_dev_cost * 0.9, recommended_budget * (1.0 - min_spread)), 2)
        estimated_max_budget = round(recommended_budget * (1.0 + max_spread), 2)

        potential_addons = [_potential_cost_for_missing_item(m, rate) for m in missing_or_unclear]

        # 9. Client Budget Comparison (Read-only vs DB project budget)
        client_budget_val: Optional[float] = None
        if project.get("budget") is not None:
            client_budget_val = float(project["budget"])
        elif source_request and source_request.get("budget") is not None:
            client_budget_val = float(source_request["budget"])

        confirmed_reqs_count = len([c for c in dedup_items if c["source"] != "project_architecture"])
        too_much_missing = (
            (len(missing_or_unclear) >= 4 and confirmed_reqs_count <= 2)
            or (confirmed_reqs_count <= 1 and len(missing_or_unclear) >= 3)
        )

        if client_budget_val is None or client_budget_val <= 0 or too_much_missing:
            reason_missing = (
                "No client budget figure is recorded in the project database."
                if (client_budget_val is None or client_budget_val <= 0)
                else f"Too many core requirements remain missing/unclear ({len(missing_or_unclear)} unresolved items vs {confirmed_reqs_count} confirmed items) to reliably evaluate the client's budget."
            )
            budget_comparison = ClientBudgetComparison(
                client_budget=client_budget_val,
                currency=currency,
                status="Budget cannot be evaluated because information is missing.",
                difference_amount=None,
                difference_percent=None,
                explanation=reason_missing,
            )
        else:
            diff_amt = round(client_budget_val - recommended_budget, 2)
            diff_pct = round((diff_amt / recommended_budget) * 100.0, 1) if recommended_budget > 0 else 0.0
            if client_budget_val < estimated_min_budget:
                comp_status = "Budget may be insufficient."
                comp_expl = (
                    f"Client budget ({format_currency_value(client_budget_val, currency)}) is below the independent minimum estimate "
                    f"({format_currency_value(estimated_min_budget, currency)}) by {format_currency_value(estimated_min_budget - client_budget_val, currency)} "
                    f"and {abs(diff_pct):.1f}% below the recommended budget ({format_currency_value(recommended_budget, currency)})."
                )
            elif client_budget_val > estimated_max_budget * 1.15:
                comp_status = "Budget is higher than the estimated requirement."
                comp_expl = (
                    f"Client budget ({format_currency_value(client_budget_val, currency)}) exceeds the upper estimated range "
                    f"({format_currency_value(estimated_max_budget, currency)}) by {format_currency_value(client_budget_val - estimated_max_budget, currency)} "
                    f"(+{diff_pct:.1f}% above recommended {format_currency_value(recommended_budget, currency)}). Additional enhancements or contingency headroom could fit."
                )
            else:
                comp_status = "Budget is sufficient."
                comp_expl = (
                    f"Client budget ({format_currency_value(client_budget_val, currency)}) aligns well with the independent estimate range "
                    f"({format_currency_value(estimated_min_budget, currency)} – {format_currency_value(estimated_max_budget, currency)}, recommended {format_currency_value(recommended_budget, currency)})."
                )
            budget_comparison = ClientBudgetComparison(
                client_budget=client_budget_val,
                currency=currency,
                status=comp_status,  # type: ignore[arg-type]
                difference_amount=diff_amt,
                difference_percent=diff_pct,
                explanation=comp_expl,
            )

        # 10. Suggested Milestones
        p1_days = max(0.5, round((total_ui_ux_h / max(1.0, config.daily_working_hours)) + 0.5, 1))
        p2_days = max(1.0, round(((total_be_h + total_db_integ_h) / max(1.0, config.daily_working_hours)), 1))
        p3_days = max(1.0, round((total_fe_h / max(1.0, config.daily_working_hours)), 1))
        p4_days = max(0.5, round(((total_qa_h + total_deploy_h + revision_hours) / max(1.0, config.daily_working_hours)), 1))
        # Adjust final milestone so sum matches estimated_working_days
        raw_sum = p1_days + p2_days + p3_days + p4_days
        if raw_sum > 0:
            scale = estimated_working_days / raw_sum
            p1_days = max(0.5, round(p1_days * scale, 1))
            p2_days = max(0.5, round(p2_days * scale, 1))
            p3_days = max(0.5, round(p3_days * scale, 1))
            p4_days = max(0.5, round(estimated_working_days - (p1_days + p2_days + p3_days), 1))

        milestones = [
            TimelineMilestone(
                phase="Milestone 1",
                title="Architecture, Database Design & UI/UX Foundations",
                working_days=p1_days,
                dependencies=["Confirmed brief & clarification answers"],
                deliverables=[f.feature_name for f in effort_items[:2]],
            ),
            TimelineMilestone(
                phase="Milestone 2",
                title="Backend APIs, Security & Integrations",
                working_days=p2_days,
                dependencies=["Milestone 1"],
                deliverables=detected_security + detected_integrations or ["Core API & Data Layer"],
            ),
            TimelineMilestone(
                phase="Milestone 3",
                title="Frontend Implementation & Feature Integration",
                working_days=p3_days,
                dependencies=["Milestone 1", "Milestone 2"],
                deliverables=[f.feature_name for f in effort_items if f.frontend_hours > 0][:4] or ["Responsive UI"],
            ),
            TimelineMilestone(
                phase="Milestone 4",
                title="QA Testing, Deployment & Client Revisions",
                working_days=p4_days,
                dependencies=["Milestone 3"],
                deliverables=[
                    f"QA verification ({total_qa_h} hrs)",
                    f"Deployment setup ({total_deploy_h} hrs)",
                    f"{config.additional_revision_rounds} revision round(s)",
                ],
            ),
        ]

        if is_deadline_realistic:
            timeline_expl = (
                f"Estimated {estimated_working_days} working day(s) at {config.daily_working_hours} hrs/day "
                f"({development_days}d build + {testing_and_qa_days}d QA/deploy + {revision_buffer_days}d revisions). "
                + (
                    f"Fits within client's {client_duration_days}-day timeline."
                    if client_duration_days > 0
                    else "Client deadline duration not specified."
                )
            )
        else:
            timeline_expl = (
                f"Client's {client_duration_days}-day timeline is shorter than the {estimated_working_days} working days required; "
                f"{additional_days_needed} additional working day(s) are recommended to avoid scope compromise."
            )

        timeline_est = TimelineEstimate(
            estimated_working_days=estimated_working_days,
            daily_working_hours=config.daily_working_hours,
            development_days=development_days,
            testing_and_qa_days=testing_and_qa_days,
            revision_buffer_days=revision_buffer_days,
            client_deadline=str(client_deadline),
            client_duration_days=client_duration_days or None,
            is_deadline_realistic=is_deadline_realistic,
            additional_days_needed=additional_days_needed,
            milestones=milestones,
            explanation=timeline_expl,
        )

        # 11. Build 16-parameter summary & transparent explanation
        confirmed_delivs_count = len(deliverables) if deliverables else len(current_brief.get("deliverables_checklist") or [])
        complexity_rationale = (
            f"Classified as {overall_complexity} (score {complexity_score}/100) from {len(effort_items)} deduplicated work items "
            f"({complex_count} complex, {medium_count} medium), {len(detected_integrations)} integration group(s), and {total_dev_hours} total hours."
        )
        deploy_notes = (
            llm_deployment_notes
            or "Includes environment setup, production build configuration, and deployment smoke testing."
        )
        param_analysis = BudgetParameterAnalysis(
            project_type_and_domain=domain_label,
            project_complexity=overall_complexity,  # type: ignore[arg-type]
            complexity_score=complexity_score,
            complexity_rationale=complexity_rationale,
            confirmed_features_count=len(effort_items),
            deliverables_count=confirmed_delivs_count,
            deliverables_complexity_summary=f"{confirmed_delivs_count} confirmed deliverable(s); {len(approved_proposals)} approved add-on(s), {len(unapproved_proposals)} unapproved proposal(s) excluded.",
            frontend_effort_hours=total_fe_h,
            backend_effort_hours=total_be_h,
            database_integration_hours=total_db_integ_h,
            ui_ux_complexity=ui_ux_complexity,  # type: ignore[arg-type]
            ui_ux_effort_hours=total_ui_ux_h,
            third_party_and_payment_integrations=detected_integrations or ["None confirmed yet"],
            authentication_and_security_requirements=detected_security or ["Standard web validation"],
            testing_qa_debugging_hours=total_qa_h,
            deployment_and_hosting_hours=total_deploy_h,
            deployment_notes=deploy_notes,
            estimated_development_hours=total_dev_hours,
            freelancer_experience_years=exp_years,
            freelancer_experience_level=rate_assumption.experience_tier,
            expected_deadline=str(client_deadline),
            client_duration_days=client_duration_days,
            urgency_level=urgency_level,  # type: ignore[arg-type]
            revisions_and_maintenance_summary=(
                f"{config.additional_revision_rounds} revision round(s) ({revision_hours} hrs) + "
                f"{config.maintenance_months} month(s) maintenance"
            ),
        )

        formula_summary = (
            f"Base ({format_currency_value(base_dev_cost, currency)}) = {total_dev_hours} hrs × {format_currency_value(rate, currency)}/hr; "
            f"Final ({format_currency_value(recommended_budget, currency)}) = Base + Additional ({format_currency_value(additional_costs, currency)}) "
            f"+ Contingency {config.contingency_percent:.0f}% ({format_currency_value(contingency_cost, currency)})."
        )

        cost_breakdown = CostBreakdown(
            base_development_cost=base_dev_cost,
            frontend_development_cost=fe_cost,
            backend_development_cost=be_cost,
            database_and_integration_cost=db_integ_cost,
            ui_ux_design_cost=ui_ux_cost,
            testing_and_deployment_cost=qa_deploy_cost,
            additional_costs=additional_costs,
            additional_costs_items=additional_items,
            contingency_percent=config.contingency_percent,
            contingency_cost=contingency_cost,
            estimated_min_budget=estimated_min_budget,
            estimated_max_budget=estimated_max_budget,
            recommended_budget=recommended_budget,
            formula_summary=formula_summary,
        )

        explanation_parts = [
            f"Independently calculated for {domain_label} ({overall_complexity} complexity) across {len(effort_items)} deduplicated confirmed modules totaling {total_dev_hours} hrs.",
            formula_summary,
            f"Client budget comparison: {budget_comparison.status}",
        ]
        if calc_narrative:
            explanation_parts.append(calc_narrative)
        if unapproved_proposals:
            explanation_parts.append(
                f"Excluded {len(unapproved_proposals)} unapproved feature proposal(s) from confirmed scope."
            )
        if missing_or_unclear:
            explanation_parts.append(
                f"{len(missing_or_unclear)} unresolved missing/unclear item(s) widen the upper range and are itemized separately as potential add-ons."
            )

        now = utc_now_iso()
        est_id = new_id()

        # Fetch previous estimate before inserting current one for dynamic change diff
        prev_est = await db.budget_estimations.find_one(
            {"project_id": project_id},
            {"_id": 0},
            sort=[("created_at", -1)],
        )

        out = BudgetEstimationOut(
            id=est_id,
            project_id=project_id,
            project_name=project.get("name", "Untitled Project"),
            currency=currency,
            ai_mode=ai_mode,
            ai_model=ai_model,
            ai_notice=ai_notice,
            estimation_config=config,
            hourly_rate_assumption=rate_assumption,
            parameter_analysis=param_analysis,
            effort_breakdown=effort_items,
            deduplicated_overlaps=deduplicated_overlaps,
            excluded_unapproved_proposals_count=len(unapproved_proposals),
            cost_breakdown=cost_breakdown,
            client_budget_comparison=budget_comparison,
            timeline_estimate=timeline_est,
            missing_or_unclear_items=missing_or_unclear,
            unconfirmed_assumptions=unconfirmed_assumptions,
            potential_additional_costs=potential_addons,
            calculation_explanation=" ".join(explanation_parts),
            change_from_previous=None,
            triggered_by_id=user["id"],
            triggered_by_name=user["name"],
            created_at=now,
        )

        diff = _build_estimation_diff(prev_est, out)
        out.change_from_previous = diff

        await db.budget_estimations.insert_one(out.model_dump())

        await memory_service.record_analysis_history(
            db,
            project_id=project_id,
            analysis_type="budget_estimation",
            ai_mode=ai_mode,
            ai_model=ai_model,
            prompt_version=prompt_manager.get_version("budget_estimation"),
            validation_status="valid",
            input_summary=f"features={len(effort_items)}, rate={rate}, pricing={config.pricing_model}",
            output_summary={
                "total_hours": total_dev_hours,
                "recommended_budget": recommended_budget,
                "estimated_min": estimated_min_budget,
                "estimated_max": estimated_max_budget,
                "client_budget_status": budget_comparison.status,
                "estimated_working_days": estimated_working_days,
            },
            triggered_by_id=user["id"],
            triggered_by_role=user["role"],
        )

        return out


budget_estimator = BudgetEstimatorEngine()
