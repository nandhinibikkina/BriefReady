from typing import Any, Dict, List, Optional, Tuple
from ...models.llm_schemas import (
    AmbiguityDetectionResult,
    ClarificationGenerationResult,
    GeneratedClarificationQuestion,
    MissingInfoDetectionResult,
)
from .llm_service import LLMServiceError, llm_service
from .prompt_manager import prompt_manager
from .response_validator import response_validator


_AREA_QUESTION_MAP = {
    "Budget": ("What is your target budget range for the initial phase?", "high"),
    "Timeline": ("Do you have a target launch date or preferred delivery timeline?", "high"),
    "Payment Gateway": ("Do you need online payment integration, and which gateway (e.g., Razorpay, Stripe, PayPal, or COD) should be used?", "high"),
    "Shipping & Delivery": ("How will shipping and delivery be handled (flat-rate, local pickup, or courier API like Shiprocket/Delhivery)?", "medium"),
    "Return & Refund Policy": ("What is your return, refund, and order cancellation policy?", "medium"),
    "Product Catalog & Variants": ("How many products should the website support at launch, and do products have size/color variants or stock tracking?", "high"),
    "Admin Permissions": ("Do you require an admin dashboard, and do you need single-owner access or multiple staff roles?", "medium"),
    "Categories & Filters": ("Do you need product categories, attribute filters, and keyword search?", "medium"),
    "Hosting & Domain": ("Do you already own a domain and hosting account, or should deployment and hosting setup be included?", "medium"),
    "Security & Compliance": ("Are there specific security or compliance requirements (e.g., 2FA for admins, CAPTCHA, rate limiting, privacy policy)?", "high"),
    "Performance Targets": ("Do you have expected monthly traffic volume or specific page load performance targets?", "low"),
    "Email Notifications": ("Which email service (e.g., SMTP, SendGrid, Resend) should send order confirmations and inquiry alerts?", "medium"),
    "Brand & Content Assets": ("Will you provide brand assets (logo, product photos, page copy), or should asset creation be scoped?", "low"),
}


class ClarificationQuestionGenerator:
    """
    Generates targeted clarification questions strictly from unresolved ambiguities and missing info.
    Never generates duplicate questions or questions for already confirmed/answered requirements.
    """

    def deterministic_generate(
        self,
        *,
        ambiguities: AmbiguityDetectionResult,
        missing_info: MissingInfoDetectionResult,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> ClarificationGenerationResult:
        prev_questions = {q.strip().lower() for q in ((memory_summary or {}).get("previous_questions") or []) if q.strip()}
        answered = (memory_summary or {}).get("answered_clarifications") or []
        answered_topics = " ".join(f"{a.get('question', '')} {a.get('answer', '')}" for a in answered).lower()

        questions: List[GeneratedClarificationQuestion] = []
        skipped: List[str] = [item.area for item in (missing_info.resolved_items or [])]
        seen_q_text = set(prev_questions)

        def maybe_add(q_text: str, context: str, area: str, priority: str = "medium") -> None:
            key = q_text.strip().lower()
            if not key or key in seen_q_text:
                return
            seen_q_text.add(key)
            questions.append(
                GeneratedClarificationQuestion(
                    question=q_text.strip(),
                    context=context.strip(),
                    target_area=area,
                    priority=priority,
                )
            )

        # 1. Questions from unresolved ambiguities
        for amb in ambiguities.ambiguities:
            if amb.ambiguity_type == "unclear_feature" and "cart" in amb.issue.lower():
                if "cart" in answered_topics and ("guest" in answered_topics or "tax" in answered_topics):
                    skipped.append("Shopping cart details (already answered)")
                    continue
                maybe_add(
                    "What exact actions should the 'simple shopping cart' support (guest cart, tax/shipping calculation, or direct checkout)?",
                    amb.why_clarification_needed,
                    "UX",
                    amb.severity,
                )
            elif "product display" in amb.issue.lower() or "catalog" in amb.issue.lower():
                maybe_add(
                    "Do products need dedicated detail pages, multiple photos, and categories, or just a single listing grid?",
                    amb.why_clarification_needed,
                    "Catalog",
                    amb.severity,
                )
            elif "mobile" in amb.issue.lower():
                maybe_add(
                    "Should the website support mobile devices via a responsive browser layout only, or do you also expect a PWA/native mobile app?",
                    amb.why_clarification_needed,
                    "UX",
                    amb.severity,
                )
            elif "contact page" in amb.issue.lower():
                maybe_add(
                    "Should the Contact page include an automated inquiry form with email delivery, or static contact details only?",
                    amb.why_clarification_needed,
                    "UX",
                    amb.severity,
                )
            elif amb.ambiguity_type == "conflicting_statement":
                maybe_add(
                    "Which features are mandatory for MVP launch vs optional for Phase 2 given your timeline and budget?",
                    amb.why_clarification_needed,
                    "General",
                    "high",
                )

        # 2. Questions from unresolved missing items
        for miss in missing_info.missing_items:
            if miss.resolved:
                skipped.append(miss.area)
                continue
            mapped = _AREA_QUESTION_MAP.get(miss.area)
            if mapped:
                q_text, prio = mapped
                maybe_add(q_text, miss.why_important or miss.description, miss.area, prio)
            else:
                maybe_add(
                    f"Could you clarify your requirements regarding {miss.area}?",
                    miss.why_important or miss.description,
                    miss.area,
                    miss.priority,
                )

        return ClarificationGenerationResult(questions=questions, skipped_already_confirmed=skipped)

    async def generate(
        self,
        raw_text: str,
        *,
        ambiguities: AmbiguityDetectionResult,
        missing_info: MissingInfoDetectionResult,
        project: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Tuple[ClarificationGenerationResult, str, str, str]:
        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(project=project, memory_summary=memory_summary)
            user_prompt = (
                f"{ctx}\n\n"
                f"Detected Ambiguities:\n{ambiguities.model_dump_json()}\n\n"
                f"Missing Information:\n{missing_info.model_dump_json()}\n\n"
                f"Client Request:\n\"\"\"\n{raw_text}\n\"\"\""
            )
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("clarification_questions"), user_prompt
                )
                result, val_status = response_validator.validate_clarification_questions(raw_json_str)
                # Filter out exact duplicates of previously asked questions
                prev_qs = {q.strip().lower() for q in ((memory_summary or {}).get("previous_questions") or [])}
                filtered = [q for q in result.questions if q.question.strip().lower() not in prev_qs]
                result.questions = filtered
                return result, "live_llm", model_name, val_status
            except (LLMServiceError, ValueError):
                pass

        result = self.deterministic_generate(
            ambiguities=ambiguities, missing_info=missing_info, memory_summary=memory_summary
        )
        return result, "rule_based", "briefready-qgen-v2", "fallback"


question_generator = ClarificationQuestionGenerator()
