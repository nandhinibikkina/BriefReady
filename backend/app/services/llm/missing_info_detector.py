import re
from typing import Any, Dict, List, Optional, Tuple
from ...models.llm_schemas import MissingInfoDetectionResult, MissingInfoItem
from .llm_service import LLMServiceError, llm_service, resolve_authoritative_db_metadata
from .prompt_manager import prompt_manager
from .response_validator import response_validator


class MissingInformationDetectionEngine:
    """Detects missing functional, technical, and operational details, honoring resolved client answers."""

    def deterministic_detect(
        self,
        raw_text: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> MissingInfoDetectionResult:
        lower = (raw_text or "").lower()
        answered = (memory_summary or {}).get("answered_clarifications") or []
        answered_lower = " ".join(f"{a.get('question', '')} {a.get('answer', '')}" for a in answered).lower()
        full_lower = f"{lower} {answered_lower}"

        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)

        missing: List[MissingInfoItem] = []
        resolved: List[MissingInfoItem] = []
        m_idx = 1
        r_idx = 1

        def find_answer_evidence(keywords: List[str]) -> Optional[str]:
            for a in answered:
                blob = f"{a.get('question', '')} {a.get('answer', '')}".lower()
                if any(k in blob for k in keywords):
                    return f"Clarified by client: \"{a.get('answer', '')}\""
            return None

        def check_gap(
            area: str,
            description: str,
            why_important: str,
            priority: str,
            present_in_request: bool,
            answer_keywords: List[str],
            db_evidence: Optional[str] = None,
        ) -> None:
            nonlocal m_idx, r_idx
            if db_evidence:
                resolved.append(
                    MissingInfoItem(
                        id=f"res-{r_idx}",
                        area=area,
                        description=description,
                        why_important=why_important,
                        priority=priority,
                        resolved=True,
                        resolution_evidence=db_evidence,
                    )
                )
                r_idx += 1
                return
            ans_ev = find_answer_evidence(answer_keywords)
            if present_in_request or ans_ev:
                if ans_ev:
                    resolved.append(
                        MissingInfoItem(
                            id=f"res-{r_idx}",
                            area=area,
                            description=description,
                            why_important=why_important,
                            priority=priority,
                            resolved=True,
                            resolution_evidence=ans_ev,
                        )
                    )
                    r_idx += 1
                return
            missing.append(
                MissingInfoItem(
                    id=f"miss-{m_idx}",
                    area=area,
                    description=description,
                    why_important=why_important,
                    priority=priority,
                    resolved=False,
                    resolution_evidence="",
                )
            )
            m_idx += 1

        has_budget_in_text = bool(
            re.search(r"((?:₹|€|\$|\b(?:rs\.?|inr|usd|eur|gbp))\s*\d[\d,]*(?:\.\d+)?)", raw_text or "", re.I)
        )
        check_gap(
            "Budget",
            "Project budget / pricing expectations — Not specified.",
            "Budget determines feasible architecture, third-party services, and feature scope.",
            "high",
            has_budget_in_text,
            ["budget", "cost", "price", "₹", "$"],
            db_evidence=f"Stored project budget: {db_budget_str}" if db_budget_str else None,
        )

        has_timeline_in_text = bool(re.search(r"(\b\d+\s*(?:days?|weeks?|months?)\b)", raw_text or "", re.I))
        check_gap(
            "Timeline",
            "Target launch deadline or timeline — Not specified.",
            "Timeline controls milestone planning and delivery capacity.",
            "high",
            has_timeline_in_text,
            ["deadline", "launch", "timeline", "week", "month", "date"],
            db_evidence=f"Stored project deadline: {db_timeline_str}" if db_timeline_str else None,
        )

        is_ecommerce = any(k in lower for k in ["e-commerce", "ecommerce", "cart", "store", "shop", "product"])
        if is_ecommerce:
            pg_keys = ["razorpay", "stripe", "paypal", "payu", "cashfree", "phonepe", "paytm", "instamojo", "square", "cod", "cash on delivery"]
            check_gap(
                "Payment Gateway",
                "Payment gateway / provider name (e.g., Razorpay, Stripe, PayPal, or Cash on Delivery) — Not specified.",
                "Required to integrate checkout APIs, webhooks, and supported payment methods.",
                "high",
                any(k in lower for k in pg_keys),
                pg_keys + ["payment", "gateway", "upi"],
            )

            ship_keys = ["shiprocket", "delhivery", "fedex", "dhl", "bluedart", "shipping", "delivery integration", "delivery partner", "shipping rate", "tracking", "flat-rate", "pickup"]
            check_gap(
                "Shipping & Delivery",
                "Shipping and delivery integration (shipping partner API, delivery zones, flat vs. dynamic rates, tracking) — Not specified.",
                "Needed to calculate checkout shipping fees and order fulfillment workflows.",
                "medium",
                any(k in lower for k in ship_keys),
                ship_keys,
            )

            ret_keys = ["return policy", "refund", "cancellation policy", "exchange policy", "return", "cancellation"]
            check_gap(
                "Return & Refund Policy",
                "Return, refund, and order cancellation policy — Not specified.",
                "Defines post-purchase order states and customer self-service workflows.",
                "medium",
                any(k in lower for k in ["return policy", "refund", "cancellation policy", "exchange policy"]),
                ret_keys,
            )

            prod_keys = ["variant", "size", "color", "sku", "inventory", "quantity of products", "how many products", "products"]
            has_prod_count = bool(re.search(r"\b\d+\s+products?\b", full_lower))
            check_gap(
                "Product Catalog & Variants",
                "Product quantity and product variants (catalog size, SKUs, sizes, colors, stock tracking) — Not specified.",
                "Determines database schema for SKUs, pagination/search, and inventory tracking.",
                "high",
                any(k in lower for k in ["variant", "size", "color", "sku", "inventory", "quantity of products", "how many products"]) or bool(re.search(r"\b\d+\s+products?\b", lower)),
                prod_keys if has_prod_count or any(k in answered_lower for k in ["variant", "size", "color", "sku", "inventory", "catalog"]) else [],
            )

            admin_keys = ["admin role", "admin permission", "rbac", "staff role", "manager role", "super admin", "single owner", "admin"]
            check_gap(
                "Admin Permissions",
                "Admin permissions and roles (single owner vs. staff/manager role permissions for catalog & orders) — Not specified.",
                "Clarifies authentication and role-based authorization requirements for store management.",
                "medium",
                any(k in lower for k in ["admin role", "admin permission", "rbac", "staff role", "manager role", "super admin"]),
                admin_keys,
            )

            cat_keys = ["category", "categories", "filter", "filtering"]
            check_gap(
                "Categories & Filters",
                "Product categories, filters, and sorting behavior — Not specified.",
                "Impacts catalog navigation and backend query endpoints.",
                "medium",
                any(k in lower for k in cat_keys),
                cat_keys,
            )

        host_keys = ["domain", "hosting", "deploy", "server", "vercel", "aws", "netlify", "render", "digitalocean", "vps"]
        check_gap(
            "Hosting & Domain",
            "Hosting and domain requirements (domain ownership, cloud hosting provider, SSL setup) — Not specified.",
            "Clarifies deployment responsibility and recurring infrastructure costs.",
            "medium",
            any(k in lower for k in host_keys),
            host_keys,
        )

        sec_keys = ["security", "ssl", "https", "pci", "encryption", "2fa", "rate limit", "owasp", "data protection", "captcha"]
        check_gap(
            "Security & Compliance",
            "Security requirements (authentication standards, HTTPS/SSL, rate limiting, data privacy/compliance) — Not specified.",
            "Required to scope authentication hardening, compliance, and abuse protection.",
            "high",
            any(k in lower for k in sec_keys),
            sec_keys,
        )

        perf_keys = ["performance", "load time", "page speed", "lighthouse", "caching", "cdn", "traffic", "concurrent", "visitors"]
        check_gap(
            "Performance Targets",
            "Website performance expectations (page load targets, expected concurrent traffic, image/CDN optimization) — Not specified.",
            "Informs caching strategy, image optimization, and server sizing.",
            "low",
            any(k in lower for k in perf_keys),
            perf_keys,
        )

        email_keys = ["smtp", "sendgrid", "ses", "mailgun", "postmark", "resend", "email notification", "transactional email", "order email"]
        check_gap(
            "Email Notifications",
            "Email notification configuration (SMTP/provider like SendGrid/SES, order & inquiry email triggers) — Not specified.",
            "Determines transactional email provider and notification templates.",
            "medium",
            any(k in lower for k in email_keys),
            email_keys,
        )

        brand_keys = ["logo", "brand", "color", "copy", "images", "photos", "assets"]
        check_gap(
            "Brand & Content Assets",
            "Brand assets (logo, color palette, product photos, and page copy) — Not specified.",
            "Prevents launch delays waiting for client-supplied copy and media.",
            "low",
            any(k in lower for k in ["logo", "brand", "color", "copy", "images", "photos"]),
            brand_keys,
        )

        return MissingInfoDetectionResult(missing_items=missing, resolved_items=resolved)

    async def detect(
        self,
        raw_text: str,
        *,
        project: Optional[Dict[str, Any]] = None,
        source_request: Optional[Dict[str, Any]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Tuple[MissingInfoDetectionResult, str, str, str]:
        db_budget_str, db_timeline_str = resolve_authoritative_db_metadata(project, source_request)
        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(
                project=project,
                source_request=source_request,
                memory_summary=memory_summary,
                db_budget_str=db_budget_str,
                db_timeline_str=db_timeline_str,
            )
            user_prompt = f"{ctx}\n\nClient Request:\n\"\"\"\n{raw_text}\n\"\"\""
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("missing_info"), user_prompt
                )
                result, val_status = response_validator.validate_missing_info(raw_json_str)
                return result, "live_llm", model_name, val_status
            except (LLMServiceError, ValueError):
                pass

        result = self.deterministic_detect(
            raw_text, project=project, source_request=source_request, memory_summary=memory_summary
        )
        return result, "rule_based", "briefready-missing-v2", "fallback"


missing_info_detector = MissingInformationDetectionEngine()
