import re
from typing import Any, Dict, List, Optional, Tuple
from ...models.llm_schemas import ExtractedRequirementItem, RequirementExtractionResult
from .llm_service import LLMServiceError, llm_service, resolve_authoritative_db_metadata
from .prompt_manager import prompt_manager
from .response_validator import dedupe_str_list, response_validator, split_exact_sentences


_TECH_KEYWORDS = [
    "react", "next.js", "nextjs", "vue", "angular", "tailwind", "html", "css", "javascript", "typescript",
    "python", "fastapi", "django", "flask", "node.js", "nodejs", "express", "mongodb", "postgresql",
    "mysql", "sqlite", "redis", "docker", "aws", "vercel", "netlify", "flutter", "react native",
]

_INTEGRATION_KEYWORDS = [
    "razorpay", "stripe", "paypal", "payu", "cashfree", "phonepe", "paytm", "upi",
    "shiprocket", "delhivery", "fedex", "dhl", "bluedart", "sendgrid", "ses", "mailgun",
    "resend", "twilio", "google analytics", "oauth", "google login", "whatsapp", "slack",
]

_FEATURE_EXTRACTION_RULES = [
    (["e-commerce", "ecommerce", "online store", "online shop", "storefront"],
     "E-commerce storefront web application", "Functional"),
    (["home page", "homepage", "landing page"],
     "Home / landing page", "Functional"),
    (["about page", "about us"],
     "About page", "Functional"),
    (["contact page", "contact form", "contact us"],
     "Contact page", "Functional"),
    (["product display", "product catalog", "product listing", "products page", "showcase products", "products"],
     "Product display and catalog", "Functional"),
    (["shopping cart", "cart", "add to cart"],
     "Shopping cart functionality", "Functional"),
    (["checkout", "place order", "order summary"],
     "Order checkout workflow", "Functional"),
    (["login", "register", "authentication", "sign up", "user account", "customer account"],
     "User authentication and accounts", "Functional"),
    (["search", "filter", "category", "categories"],
     "Product search, categories, and filtering", "Functional"),
    (["admin", "dashboard", "admin panel"],
     "Admin management dashboard", "Functional"),
    (["blog", "articles", "news"],
     "Blog / articles module", "Functional"),
    (["booking", "appointment", "schedule"],
     "Booking and scheduling system", "Functional"),
    (["mobile", "responsive", "phone", "tablet"],
     "Mobile-responsive layout across phone, tablet, and desktop", "Non-Functional"),
    (["ssl", "https", "security", "2fa", "rate limit", "pci"],
     "Application security and transport encryption", "Non-Functional"),
    (["fast", "performance", "seo", "caching", "cdn", "load time"],
     "Performance and page speed optimization", "Non-Functional"),
]


def _find_evidence_sentence(keywords: List[str], sentences: List[str], fallback: str = "") -> str:
    for s in sentences:
        low = s.lower()
        if any(k in low for k in keywords):
            return s
    return fallback or (sentences[0] if sentences else "Not explicitly stated in client input.")


class RequirementExtractionEngine:
    """Extracts structured requirements and classifies them with verbatim client evidence."""

    def deterministic_extract(
        self,
        raw_text: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> RequirementExtractionResult:
        lower = (raw_text or "").lower()
        quotes = split_exact_sentences(raw_text)
        answered = (memory_summary or {}).get("answered_clarifications") or []
        combined_answers = " ".join(f"{a.get('question', '')} {a.get('answer', '')}" for a in answered).lower()
        full_lower = f"{lower} {combined_answers}"

        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)
        if db_budget_str:
            budget_str = db_budget_str
        else:
            m = re.search(r"((?:₹|€|\$|\b(?:rs\.?|inr|usd|eur|gbp))\s*\d[\d,]*(?:\.\d+)?)", raw_text or "", re.I)
            budget_str = m.group(1).strip() if m else "Not specified"

        if db_timeline_str:
            deadline_str = db_timeline_str
        else:
            m = re.search(r"(\b\d+\s*(?:days?|weeks?|months?)\b)", raw_text or "", re.I)
            deadline_str = m.group(1).strip() if m else "Not specified"

        title = (
            (project.get("name") if project else None)
            or (source_request.get("project_title") if source_request else None)
            or "Not specified"
        )
        desc = (
            (project.get("description") if project else None)
            or (quotes[0] if quotes else None)
            or "Not specified"
        )

        objectives: List[str] = []
        if quotes:
            objectives.append(quotes[0])
        if source_request and source_request.get("project_description"):
            objectives.append(source_request["project_description"].strip())

        functional: List[str] = []
        non_functional: List[str] = []
        technical: List[str] = []
        classified: List[ExtractedRequirementItem] = []
        idx_counter = 1

        def add_classified(
            category: str,
            statement: str,
            status: str,
            evidence: str,
            rationale: str = "",
            clar_id: Optional[str] = None,
        ) -> None:
            nonlocal idx_counter
            classified.append(
                ExtractedRequirementItem(
                    id=f"req-{idx_counter}",
                    category=category,
                    statement=statement,
                    status=status,
                    evidence=evidence,
                    rationale=rationale,
                    resolved_by_clarification_id=clar_id,
                )
            )
            idx_counter += 1

        for keywords, statement, cat in _FEATURE_EXTRACTION_RULES:
            if any(kw in lower for kw in keywords):
                ev = _find_evidence_sentence(keywords, quotes)
                if cat == "Functional":
                    functional.append(statement)
                else:
                    non_functional.append(statement)
                add_classified(cat, statement, "Confirmed", ev, "Explicitly stated in client request.")

        # Check technologies
        req_tech = list((project or {}).get("required_skills") or [])
        for tech in _TECH_KEYWORDS:
            if re.search(rf"\b{re.escape(tech)}\b", full_lower):
                label = tech.upper() if tech in ("aws", "css", "html") else tech.title()
                if label.lower() not in {t.lower() for t in req_tech}:
                    req_tech.append(label)
        if req_tech:
            technical.append(f"Target technology stack: {', '.join(req_tech)}")
            add_classified(
                "Technology",
                f"Required technologies: {', '.join(req_tech)}",
                "Confirmed",
                f"Project / request specification: {', '.join(req_tech)}",
                "Confirmed from project skills or client text.",
            )
        else:
            add_classified(
                "Technology",
                "Preferred technology stack and architecture",
                "Missing",
                "Not specified in client request.",
                "Client did not specify preferred frontend, backend, or database stack.",
            )

        # Check third-party integrations from text + answers
        integrations: List[str] = []
        for integ in _INTEGRATION_KEYWORDS:
            if integ in full_lower:
                integrations.append(integ.title())
        integrations = dedupe_str_list(integrations)
        if integrations:
            technical.append(f"Third-party integrations: {', '.join(integrations)}")
            for integ in integrations:
                # Find whether evidence came from client answer or original text
                matched_ans = next((a for a in answered if integ.lower() in (a.get("answer") or "").lower()), None)
                if matched_ans:
                    add_classified(
                        "Integration",
                        f"Third-party integration: {integ}",
                        "Confirmed",
                        f"Client clarification answer: \"{matched_ans['answer']}\"",
                        "Confirmed via client clarification response.",
                        clar_id=matched_ans.get("clarification_id"),
                    )
                else:
                    add_classified(
                        "Integration",
                        f"Third-party integration: {integ}",
                        "Confirmed",
                        _find_evidence_sentence([integ.lower()], quotes),
                        "Explicitly named in client request.",
                    )

        # Incorporate every client clarification answer as Confirmed requirement
        for ans in answered:
            ans_text = (ans.get("answer") or "").strip()
            q_text = (ans.get("question") or "").strip()
            if not ans_text:
                continue
            stmt = f"[Clarified] {q_text} -> {ans_text}" if q_text else f"[Clarified] {ans_text}"
            functional.append(stmt)
            add_classified(
                "Functional",
                stmt,
                "Confirmed",
                f"Client answer: \"{ans_text}\"",
                "Confirmed directly by client clarification answer in project memory.",
                clar_id=ans.get("clarification_id"),
            )

        # Expected deliverables
        exp_deliverables: List[str] = []
        if source_request and source_request.get("expected_deliverables"):
            for d in source_request["expected_deliverables"]:
                exp_deliverables.append(str(d).strip())
        if not exp_deliverables:
            exp_deliverables = list(functional)

        # Constraints, Budget, Deadline
        constraints: List[str] = []
        if budget_str != "Not specified":
            constraints.append(f"Budget ceiling: {budget_str}")
            add_classified("Budget", f"Approved budget target: {budget_str}", "Confirmed", f"Authoritative project budget: {budget_str}")
        else:
            add_classified("Budget", "Project budget range", "Missing", "Not specified in request.", "Budget is required for scope estimation.")

        if deadline_str != "Not specified":
            constraints.append(f"Target timeline / deadline: {deadline_str}")
            add_classified("Deadline", f"Target delivery deadline: {deadline_str}", "Confirmed", f"Authoritative project deadline: {deadline_str}")
        else:
            add_classified("Deadline", "Target delivery deadline", "Missing", "Not specified in request.", "Timeline is required to plan milestones.")

        # Flag vague items as Unclear / Needs Client Confirmation
        if "simple shopping cart" in lower or "simple cart" in lower:
            add_classified(
                "Functional",
                "Shopping cart behavior (guest checkout, persistence, taxes, order submission)",
                "Unclear",
                _find_evidence_sentence(["simple shopping cart", "simple cart"], quotes),
                "'Simple shopping cart' does not define checkout, persistence, or tax rules.",
            )
        if "mobile" in lower and "native" not in full_lower and "pwa" not in full_lower and "responsive" not in full_lower:
            add_classified(
                "Non-Functional",
                "Mobile compatibility scope (responsive web vs PWA vs native app)",
                "Needs Client Confirmation",
                _find_evidence_sentence(["mobile"], quotes),
                "Client wrote 'work on mobile' without confirming responsive browser vs native app.",
            )
        if any(k in lower for k in ["e-commerce", "ecommerce", "store", "shop", "cart"]) and not any(
            p in full_lower for p in ["razorpay", "stripe", "paypal", "payu", "cashfree", "cod", "cash on delivery"]
        ):
            add_classified(
                "Integration",
                "Online payment gateway integration",
                "Missing",
                "Not specified in client request.",
                "E-commerce site was requested without specifying payment methods or gateway.",
            )

        assumptions = [
            "[UNCONFIRMED] Responsive mobile-web layout is assumed rather than native iOS/Android apps. — Explanation: 'Work on mobile' usually implies responsive web unless native apps are explicitly requested.",
            "[UNCONFIRMED] Single-vendor storefront architecture is assumed. — Explanation: Multi-vendor marketplace capabilities were not requested.",
        ]

        return RequirementExtractionResult(
            project_title=title,
            project_description=desc,
            project_objectives=dedupe_str_list(objectives),
            functional_requirements=dedupe_str_list(functional),
            non_functional_requirements=dedupe_str_list(non_functional),
            technical_requirements=dedupe_str_list(technical),
            expected_deliverables=dedupe_str_list(exp_deliverables),
            budget=budget_str,
            deadline=deadline_str,
            required_technologies=dedupe_str_list(req_tech),
            third_party_integrations=dedupe_str_list(integrations),
            project_constraints=dedupe_str_list(constraints),
            classified_requirements=classified,
            original_client_quotes=quotes,
            unconfirmed_assumptions=assumptions,
        )

    async def extract(
        self,
        raw_text: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Tuple[RequirementExtractionResult, str, str, str]:
        """Returns (RequirementExtractionResult, ai_mode, ai_model, validation_status)."""
        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)
        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(
                project=project,
                source_request=source_request,
                memory_summary=memory_summary,
                db_budget_str=db_budget_str,
                db_timeline_str=db_timeline_str,
            )
            user_prompt = f"{ctx}\n\nClient Project Description:\n\"\"\"\n{raw_text}\n\"\"\""
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("requirement_extraction"), user_prompt
                )
                result, val_status = response_validator.validate_extraction(
                    raw_json_str, raw_text, db_budget_str=db_budget_str, db_timeline_str=db_timeline_str
                )
                return result, "live_llm", model_name, val_status
            except (LLMServiceError, ValueError):
                pass

        result = self.deterministic_extract(
            raw_text, project=project, source_request=source_request, memory_summary=memory_summary
        )
        return result, "rule_based", "briefready-extractor-v2", "fallback"


requirement_extractor = RequirementExtractionEngine()
