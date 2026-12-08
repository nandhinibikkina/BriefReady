from typing import Any, Dict, List, Optional
from .ambiguity_detector import ambiguity_detector
from .llm_service import LLMServiceError, llm_service, resolve_authoritative_db_metadata
from .missing_info_detector import missing_info_detector
from .prompt_manager import prompt_manager
from .question_generator import question_generator
from .requirement_extractor import requirement_extractor
from .response_validator import dedupe_str_list, response_validator, split_exact_sentences


_DELIVERABLE_RULES = [
    (["e-commerce", "ecommerce", "online store", "online shop", "storefront"],
     "E-commerce website storefront",
     "Core E-Commerce Storefront Architecture",
     "Set up base storefront routing, layout shell, and responsive navigation.",
     "Architecture"),
    (["home page", "homepage", "landing page"],
     "Home page",
     "Home Page Implementation",
     "Build the main landing/home page with clear value proposition and navigation.",
     "Frontend Pages"),
    (["about page", "about us"],
     "About page",
     "About Page Implementation",
     "Create the About page presenting brand/company overview.",
     "Frontend Pages"),
    (["contact page", "contact form", "contact us"],
     "Contact page",
     "Contact Page Implementation",
     "Build Contact page with contact details and inquiry section.",
     "Frontend Pages"),
    (["product display", "product catalog", "product listing", "products page", "showcase products", "products"],
     "Product display / catalog section",
     "Product Display & Catalog Grid",
     "Implement product listing cards displaying product image, title, and price.",
     "E-Commerce Core"),
    (["shopping cart", "cart", "add to cart"],
     "Shopping cart functionality",
     "Shopping Cart Module",
     "Implement add-to-cart, item quantity adjustment, item removal, and cart subtotal calculation.",
     "E-Commerce Core"),
    (["checkout", "place order", "order summary"],
     "Order checkout flow",
     "Checkout Flow Implementation",
     "Implement order summary review and checkout submission workflow.",
     "E-Commerce Core"),
    (["mobile", "responsive", "phone", "tablet"],
     "Mobile-compatible / responsive website layout",
     "Mobile-Responsive Layout & Testing",
     "Ensure responsive breakpoints across mobile, tablet, and desktop viewports.",
     "UI/UX & QA"),
    (["login", "register", "authentication", "sign up", "user account", "customer account"],
     "User authentication / accounts",
     "User Authentication System",
     "Implement user registration, login, and session handling.",
     "Auth & Security"),
    (["blog", "articles", "news"],
     "Blog / articles section",
     "Blog & Content Listing",
     "Implement blog listing and article detail views.",
     "Content"),
    (["booking", "appointment", "schedule"],
     "Booking / appointment scheduling",
     "Booking & Scheduling Flow",
     "Implement date/time selection and booking confirmation flow.",
     "Core Feature"),
    (["search", "filter"],
     "Search and filtering",
     "Search & Filtering Controls",
     "Implement keyword search and attribute filters.",
     "Discovery"),
]


class ProjectBriefGenerator:
    """
    Generates a comprehensive structured Project Brief containing both:
    - All Phase 6 executive/technical brief sections (overview, objectives, functional/technical scope, dependencies, etc.)
    - All BriefReady 7-section anti-hallucination workspace fields.
    """

    def deterministic_generate(
        self,
        raw_text: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        lower = (raw_text or "").lower()
        quotes = split_exact_sentences(raw_text)
        extraction = requirement_extractor.deterministic_extract(
            raw_text, project=project, source_request=source_request, memory_summary=memory_summary
        )
        ambiguities = ambiguity_detector.deterministic_detect(
            raw_text, extraction=extraction, memory_summary=memory_summary
        )
        missing_info = missing_info_detector.deterministic_detect(
            raw_text, project=project, source_request=source_request, memory_summary=memory_summary
        )
        qgen = question_generator.deterministic_generate(
            ambiguities=ambiguities, missing_info=missing_info, memory_summary=memory_summary
        )

        confirmed: List[str] = []
        deliverables: List[Dict[str, str]] = []
        seen_titles = set()

        for keywords, req_label, deliv_title, deliv_desc, deliv_cat in _DELIVERABLE_RULES:
            if any(kw in lower for kw in keywords):
                confirmed.append(req_label)
                if deliv_title.lower() not in seen_titles:
                    deliverables.append({"title": deliv_title, "description": deliv_desc, "category": deliv_cat})
                    seen_titles.add(deliv_title.lower())

        # Incorporate verified client clarification answers into confirmed requirements
        answered = (memory_summary or {}).get("answered_clarifications") or []
        for ans in answered:
            if ans.get("answer"):
                confirmed.append(f"[Clarified] {ans.get('question', '')} -> {ans['answer']}".strip())

        if source_request and source_request.get("expected_deliverables"):
            for exp in source_request["expected_deliverables"]:
                title = str(exp).strip()
                if title and title.lower() not in seen_titles:
                    deliverables.append(
                        {
                            "title": title,
                            "description": "Requested in client project brief submission.",
                            "category": "Client Requested",
                        }
                    )
                    seen_titles.add(title.lower())

        if not confirmed:
            confirmed.append("Custom software project based on client request (specific modules pending clarification)")
            deliverables.append(
                {
                    "title": "Initial Discovery & Architecture Specification",
                    "description": "Document confirmed pages, user flows, and technical architecture after client clarification.",
                    "category": "Discovery",
                }
            )

        unclear_strs = [a.issue for a in ambiguities.ambiguities]
        missing_strs = [m.description for m in missing_info.missing_items]
        question_strs = [q.question for q in qgen.questions]

        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)
        mentioned_budget = db_budget_str or extraction.budget
        mentioned_timeline = db_timeline_str or extraction.deadline

        platform = (
            "Website (Web Browser" + (" + Mobile Responsive)" if "mobile" in lower else ")")
            if any(k in lower for k in ["website", "web app", "storefront", "e-commerce", "ecommerce", "page"])
            else "Not specified"
        )

        is_ecommerce = any(k in lower for k in ["e-commerce", "ecommerce", "cart", "store", "shop", "product"])
        assumptions = [
            "[UNCONFIRMED] Responsive web browser layout is assumed for mobile support instead of native iOS/Android apps. "
            "Explanation: Client requested mobile compatibility without mentioning app-store distribution; requires client confirmation."
        ]
        if is_ecommerce:
            assumptions.append(
                "[UNCONFIRMED] Single-vendor storefront with a standard product catalog (no multi-warehouse or marketplace vendor splits) is assumed. "
                "Explanation: Multi-vendor and warehouse routing add substantial scope and were not requested."
            )
            assumptions.append(
                "[UNCONFIRMED] Third-party payment gateway fees, shipping carrier accounts, and paid email/SMS APIs are excluded from development cost. "
                "Explanation: Provider credentials and merchant accounts are typically owned directly by the client."
            )
        assumptions.append(
            "[UNCONFIRMED] Client will supply final logo, brand guidelines, product images, and legal/policy copy prior to launch. "
            "Explanation: Content copywriting and photography are not confirmed in the request."
        )

        dependencies: List[str] = [
            "Client sign-off on Initial Scope (Version 1) before active feature development.",
            "Client provision of brand assets, product catalog data, and legal/policy copy.",
        ]
        if extraction.third_party_integrations:
            dependencies.append(
                f"Client-owned API credentials/accounts for: {', '.join(extraction.third_party_integrations)}."
            )
        else:
            dependencies.append("Confirmation of third-party service credentials (payment, email, hosting/domain).")

        tech_scope = list(extraction.technical_requirements)
        if not tech_scope:
            tech_scope.append(f"Target Platform: {platform}")
        if extraction.required_technologies:
            tech_scope.append(f"Technologies: {', '.join(extraction.required_technologies)}")

        currency = (project.get("currency") if project else None) or "₹"
        duration_days = project.get("duration_days") if project else None
        overview = (
            f"{project.get('name')}: {quotes[0]}"
            if project and quotes
            else (quotes[0] if quotes else "Not specified")
        )

        raw_dict = {
            "project_overview": overview,
            "project_objectives": extraction.project_objectives or ([quotes[0]] if quotes else []),
            "pending_requirements": dedupe_str_list(unclear_strs + missing_strs),
            "functional_scope": dedupe_str_list(confirmed),
            "technical_scope": dedupe_str_list(tech_scope),
            "dependencies": dedupe_str_list(dependencies),
            "budget_and_timeline": {
                "budget": mentioned_budget,
                "currency": currency,
                "deadline": mentioned_timeline,
                "duration_days": int(duration_days) if duration_days is not None else None,
                "notes": "Budget and deadline reflect authoritative stored project agreement terms.",
            },
            "unresolved_questions": dedupe_str_list(question_strs),
            "confirmed_requirements": dedupe_str_list(confirmed),
            "unclear_requirements": dedupe_str_list(unclear_strs)
            if unclear_strs
            else ["No ambiguous phrases detected; confirm detailed acceptance criteria with the client."],
            "missing_information": dedupe_str_list(missing_strs),
            "original_client_quotes": quotes,
            "deliverables_checklist": deliverables,
            "questions_for_client": dedupe_str_list(question_strs),
            "suggested_assumptions": dedupe_str_list(assumptions),
            "extracted_metadata": {
                "target_platform": platform,
                "mentioned_budget": mentioned_budget,
                "mentioned_timeline": mentioned_timeline,
                "client_goal_summary": quotes[0] if quotes else "Not specified",
            },
            "approved_features": list((memory_summary or {}).get("approved_features") or []),
        }
        return response_validator.validate_and_normalize_brief(
            raw_dict,
            raw_text,
            db_budget_str=db_budget_str,
            db_timeline_str=db_timeline_str,
            project=project,
        )

    async def generate(
        self,
        raw_client_request: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)

        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(
                project=project,
                source_request=source_request,
                memory_summary=memory_summary,
                db_budget_str=db_budget_str,
                db_timeline_str=db_timeline_str,
            )
            user_prompt = f"{ctx}\n\nClient Request:\n\"\"\"\n{raw_client_request}\n\"\"\""
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("brief_generation"), user_prompt
                )
                parsed, _ = response_validator.parse_json_payload(raw_json_str)
                brief = response_validator.validate_and_normalize_brief(
                    parsed,
                    raw_client_request,
                    db_budget_str=db_budget_str,
                    db_timeline_str=db_timeline_str,
                    project=project,
                )
                return {
                    "ai_mode": "live_llm",
                    "ai_model": model_name,
                    "ai_notice": f"Generated using Live LLM ({model_name}). Budget and timeline reflect stored project values.",
                    "raw_client_request": raw_client_request,
                    "brief": brief,
                }
            except (LLMServiceError, ValueError) as exc:
                fallback_brief = self.deterministic_generate(
                    raw_client_request, project=project, source_request=source_request, memory_summary=memory_summary
                )
                return {
                    "ai_mode": "rule_based",
                    "ai_model": "briefready-nlp-v2",
                    "ai_notice": f"External LLM unavailable ({type(exc).__name__}); used BriefReady built-in NLP analyzer.",
                    "raw_client_request": raw_client_request,
                    "brief": fallback_brief,
                }

        fallback_brief = self.deterministic_generate(
            raw_client_request, project=project, source_request=source_request, memory_summary=memory_summary
        )
        return {
            "ai_mode": "rule_based",
            "ai_model": "briefready-nlp-v2",
            "ai_notice": "Analyzed with BriefReady built-in NLP rule engine using database project budget and deadline.",
            "raw_client_request": raw_client_request,
            "brief": fallback_brief,
        }


brief_generator = ProjectBriefGenerator()
