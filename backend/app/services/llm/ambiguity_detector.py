from typing import Any, Dict, List, Optional, Tuple
from ...models.llm_schemas import AmbiguityDetectionResult, AmbiguityItem, RequirementExtractionResult
from .llm_service import LLMServiceError, llm_service
from .prompt_manager import prompt_manager
from .response_validator import response_validator, split_exact_sentences


class AmbiguityDetectionEngine:
    """Identifies vague, incomplete, conflicting, or ambiguous client statements and explains why."""

    def deterministic_detect(
        self,
        raw_text: str,
        *,
        extraction: Optional[RequirementExtractionResult] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> AmbiguityDetectionResult:
        lower = (raw_text or "").lower()
        quotes = split_exact_sentences(raw_text)
        answered = (memory_summary or {}).get("answered_clarifications") or []
        answered_lower = " ".join(f"{a.get('question', '')} {a.get('answer', '')}" for a in answered).lower()

        items: List[AmbiguityItem] = []
        idx = 1

        def add_amb(
            amb_type: str,
            excerpt: str,
            issue: str,
            why: str,
            severity: str = "medium",
            related: str = "",
        ) -> None:
            nonlocal idx
            items.append(
                AmbiguityItem(
                    id=f"amb-{idx}",
                    ambiguity_type=amb_type,
                    excerpt=excerpt,
                    issue=issue,
                    why_clarification_needed=why,
                    severity=severity,
                    related_requirement=related,
                )
            )
            idx += 1

        def find_quote(keys: List[str]) -> str:
            for q in quotes:
                if any(k in q.lower() for k in keys):
                    return q
            return quotes[0] if quotes else (raw_text or "")[:120]

        if ("simple shopping cart" in lower or "simple cart" in lower) and not any(
            k in answered_lower for k in ["guest checkout", "cart", "tax", "shipping"]
        ):
            add_amb(
                "unclear_feature",
                find_quote(["simple shopping cart", "simple cart"]),
                "'Simple shopping cart' does not specify cart persistence, guest vs logged-in checkout, promo codes, or tax/shipping calculation.",
                "Cart persistence and checkout rules directly affect backend session design, database schema, and payment integration effort.",
                "high",
                "Shopping cart functionality",
            )
        elif ("simple" in lower or "basic" in lower or "modern" in lower or "clean" in lower) and len(answered) == 0:
            add_amb(
                "vague_description",
                find_quote(["simple", "basic", "modern", "clean"]),
                "Subjective quality terms ('simple', 'basic', 'modern') are used without concrete functional or visual acceptance criteria.",
                "Without measurable acceptance criteria, client and freelancer expectations on feature depth and UI polish can diverge.",
                "medium",
            )

        if any(k in lower for k in ["product display", "product catalog", "products"]) and not any(
            k in answered_lower for k in ["detail page", "categories", "variants", "sku", "gallery"]
        ):
            add_amb(
                "incomplete_requirement",
                find_quote(["product display", "product catalog", "products"]),
                "'Product display' does not specify whether dedicated product detail pages, multi-image galleries, categories, or search/filters are included.",
                "Building a static grid vs a searchable, categorized catalog with individual detail pages changes development scope significantly.",
                "high",
                "Product display and catalog",
            )

        if "mobile" in lower and not any(
            k in f"{lower} {answered_lower}" for k in ["responsive", "pwa", "native app", "ios app", "android app"]
        ):
            add_amb(
                "missing_technical_detail",
                find_quote(["mobile"]),
                "'Work on mobile' does not clarify whether a responsive web interface is sufficient or if a PWA or native mobile app is expected.",
                "Responsive web design is part of standard web builds, whereas native mobile apps require a separate codebase and app-store release.",
                "high",
                "Mobile-responsive layout",
            )

        if "contact page" in lower and "form" not in f"{lower} {answered_lower}":
            add_amb(
                "unspecified_deliverable",
                find_quote(["contact page"]),
                "'Contact page' does not specify whether it is static contact info or an interactive form with email notifications and spam protection.",
                "An interactive inquiry form requires backend validation, SMTP/email delivery setup, and anti-spam measures.",
                "low",
                "Contact page",
            )

        if any(k in lower for k in ["payment", "checkout", "pay online"]) and not any(
            p in f"{lower} {answered_lower}"
            for p in ["razorpay", "stripe", "paypal", "payu", "cashfree", "phonepe", "paytm", "upi", "cod"]
        ):
            add_amb(
                "missing_technical_detail",
                find_quote(["payment", "checkout", "pay online"]),
                "Payment/checkout capability is referenced without naming the payment provider or supported payment methods.",
                "Payment gateway SDKs, webhook verification, and merchant compliance vary by provider.",
                "high",
                "Order checkout workflow",
            )

        if any(k in lower for k in ["admin", "dashboard"]) and not any(
            r in f"{lower} {answered_lower}" for r in ["role", "permission", "single owner", "staff", "multi-user"]
        ):
            add_amb(
                "incomplete_requirement",
                find_quote(["admin", "dashboard"]),
                "Admin capabilities are mentioned without defining user roles, permissions, or audit controls.",
                "Role-based access control impacts authentication middleware and admin UI views.",
                "medium",
                "Admin management dashboard",
            )

        # Conflict check: e.g. 'quick/simple' with complex multi-module words
        if any(k in lower for k in ["simple", "quick", "small budget"]) and any(
            k in lower for k in ["marketplace", "multi-vendor", "erp", "real-time", "ai", "enterprise"]
        ):
            add_amb(
                "conflicting_statement",
                find_quote(["simple", "quick", "marketplace", "multi-vendor", "enterprise"]),
                "Request pairs 'simple/quick' framing with complex enterprise/marketplace capabilities.",
                "Conflicting scope expectations must be reconciled into MVP vs Phase 2 deliverables before signing off.",
                "high",
            )

        if not (extraction and extraction.project_constraints):
            if not any(k in f"{lower} {answered_lower}" for k in ["hosting", "domain", "deploy", "aws", "vercel"]):
                add_amb(
                    "missing_constraint",
                    quotes[0] if quotes else "Project request",
                    "Deployment environment, hosting ownership, and third-party service constraints are not specified.",
                    "Clarifying who owns hosting, domain, and API accounts prevents unexpected infrastructure work or extra costs.",
                    "medium",
                )

        summary = (
            f"Detected {len(items)} ambiguous or underspecified area(s) requiring client clarification."
            if items
            else "No major ambiguities remaining after incorporating client clarifications."
        )
        return AmbiguityDetectionResult(ambiguities=items, summary=summary)

    async def detect(
        self,
        raw_text: str,
        *,
        extraction: Optional[RequirementExtractionResult] = None,
        project: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Tuple[AmbiguityDetectionResult, str, str, str]:
        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(project=project, memory_summary=memory_summary)
            ext_json = extraction.model_dump_json() if extraction else "{}"
            user_prompt = f"{ctx}\n\nExtracted Requirements:\n{ext_json}\n\nClient Request:\n\"\"\"\n{raw_text}\n\"\"\""
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("ambiguity_detection"), user_prompt
                )
                result, val_status = response_validator.validate_ambiguities(raw_json_str)
                return result, "live_llm", model_name, val_status
            except (LLMServiceError, ValueError):
                pass

        result = self.deterministic_detect(raw_text, extraction=extraction, memory_summary=memory_summary)
        return result, "rule_based", "briefready-ambiguity-v2", "fallback"


ambiguity_detector = AmbiguityDetectionEngine()
