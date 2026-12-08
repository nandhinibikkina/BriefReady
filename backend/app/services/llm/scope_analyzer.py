import re
from typing import Any, Dict, List, Optional
from ...models.llm_schemas import (
    ScopeChangeAnalysisResult,
    ScopeChangeComparison,
    ScopeChangeFeatureAssessment,
    ScopeChangeProposalDraft,
)


_FEATURE_CATALOG_ESTIMATES = [
    (["chatbot", "ai assistant", "chat widget", "live chat"], "AI Chatbot / Live Chat Assistant", 3, 2500, [
        {"title": "Chatbot / Live Chat UI Widget", "description": "Interactive customer support widget across storefront pages."}
    ]),
    (["wishlist", "save for later", "favorite"], "Customer Wishlist & Save-for-Later", 2, 1500, [
        {"title": "Wishlist UI & Persistence API", "description": "Allow customers to save and manage favorite products."}
    ]),
    (["review", "rating", "testimonial", "feedback"], "Product Reviews & Star Ratings", 2, 1800, [
        {"title": "Reviews & Ratings Module", "description": "Customer review submission, moderation, and average star rating display."}
    ]),
    (["coupon", "discount", "promo code", "voucher"], "Promo Codes & Discount Engine", 2, 1800, [
        {"title": "Coupon Validation & Checkout Discount", "description": "Percentage/flat promo code rules and checkout calculation."}
    ]),
    (["analytics", "report", "sales chart", "metrics"], "Sales Analytics & Reporting Dashboard", 3, 2500, [
        {"title": "Analytics Dashboard & CSV Export", "description": "Revenue, order volume, and top product insights."}
    ]),
    (["multi-language", "multilingual", "i18n", "translation", "hindi", "spanish"], "Multi-Language Localization (i18n)", 4, 3000, [
        {"title": "Localization & Language Switcher", "description": "Multi-language copy support and locale switching."}
    ]),
    (["mobile app", "ios", "android", "native app", "react native", "flutter"], "Native Mobile Application", 14, 12000, [
        {"title": "iOS & Android Mobile App Build", "description": "Dedicated native/cross-platform mobile app connected to backend API."}
    ]),
    (["admin", "dashboard", "cms", "inventory management"], "Admin Panel & Inventory Management", 4, 3200, [
        {"title": "Admin Management Dashboard", "description": "Protected CRUD workspace for products, orders, and inventory."}
    ]),
    (["blog", "articles", "content hub"], "Blog & Content Management Module", 3, 2000, [
        {"title": "Blog Listing & Article Editor", "description": "SEO-friendly blog posts and editorial management."}
    ]),
    (["notification", "sms", "whatsapp", "push"], "Automated SMS / WhatsApp / Push Alerts", 2, 1800, [
        {"title": "Messaging Webhook & Notification Alerts", "description": "Real-time order and status notifications via SMS/WhatsApp/Push."}
    ]),
    (["subscription", "recurring", "membership"], "Recurring Subscriptions & Billing", 5, 4500, [
        {"title": "Subscription Plans & Recurring Billing", "description": "Plan management, renewal billing, and cancellation flow."}
    ]),
]


class ScopeAnalysisEngine:
    """
    Compares newly requested features against the project's original approved scope (v1.0)
    and current official scope, computing affected deliverables and realistic time/cost estimates.
    """

    @staticmethod
    def _split_requested_clauses(text: str) -> List[str]:
        parts = re.split(r"(?:\n+|(?<=[.!?])\s+|,\s+and\s+|\s+and\s+(?=add|include|also|build|create|integrate|support))", text.strip(), flags=re.I)
        cleaned = [p.strip(" .;-") for p in parts if p and len(p.strip(" .;-")) >= 4]
        return cleaned or [text.strip()]

    @staticmethod
    def _check_inclusion(clause: str, original_items: List[str], current_items: List[str], deliverables: List[str]) -> str:
        c_low = clause.lower()
        c_tokens = {w for w in re.findall(r"[a-z0-9]+", c_low) if len(w) > 3 and w not in {"want", "need", "also", "please", "feature", "with", "that", "this", "should", "add", "new"}}
        if not c_tokens:
            return "new_out_of_scope"

        all_scope = [s.lower() for s in (original_items + current_items + deliverables)]
        best_overlap = 0.0
        for scope_item in all_scope:
            s_tokens = {w for w in re.findall(r"[a-z0-9]+", scope_item) if len(w) > 3}
            if not s_tokens:
                continue
            overlap = len(c_tokens & s_tokens) / max(1, len(c_tokens))
            if overlap > best_overlap:
                best_overlap = overlap

        if best_overlap >= 0.6:
            return "already_included"
        if best_overlap >= 0.3:
            return "partially_included"
        return "new_out_of_scope"

    def deterministic_analyze(
        self,
        requested_change: str,
        *,
        project: Dict[str, Any],
        original_scope_items: List[str],
        current_scope_items: List[str],
        deliverables: List[Dict[str, Any]],
    ) -> ScopeChangeAnalysisResult:
        deliv_titles = [d.get("title", "") for d in deliverables if d.get("title")]
        clauses = self._split_requested_clauses(requested_change)
        currency = project.get("currency", "₹")
        base_budget = float(project.get("budget", 10000) or 10000)
        scale = max(0.5, min(2.5, base_budget / 15000.0))

        assessments: List[ScopeChangeFeatureAssessment] = []
        already_included: List[str] = []
        new_requirements: List[str] = []
        affected_delivs: List[str] = []
        add_deliverables_draft: List[Dict[str, str]] = []
        total_days = 0
        total_cost = 0.0
        matched_titles: List[str] = []

        for clause in clauses:
            status = self._check_inclusion(clause, original_scope_items, current_scope_items, deliv_titles)
            if status == "already_included":
                already_included.append(clause)
                assessments.append(
                    ScopeChangeFeatureAssessment(
                        feature_name=clause,
                        inclusion_status="already_included",
                        explanation="Matches functionality already covered in the approved project scope.",
                        affected_deliverables=[t for t in deliv_titles if any(w in t.lower() for w in re.findall(r"[a-z0-9]{4,}", clause.lower()))][:2],
                    )
                )
                continue

            new_requirements.append(clause)
            c_low = clause.lower()
            matched_catalog = None
            for kws, title, days, cost, c_delivs in _FEATURE_CATALOG_ESTIMATES:
                if any(k in c_low for k in kws):
                    matched_catalog = (title, days, round(cost * scale, -1), c_delivs)
                    break

            if matched_catalog:
                title, days, cost, c_delivs = matched_catalog
                matched_titles.append(title)
                total_days += days
                total_cost += cost
                for cd in c_delivs:
                    if cd["title"] not in {x["title"] for x in add_deliverables_draft}:
                        add_deliverables_draft.append(cd)
                        affected_delivs.append(cd["title"])
            else:
                matched_titles.append(clause[:80])
                days = 2 if status == "partially_included" else 3
                cost = round((1500 if status == "partially_included" else 2200) * scale, -1)
                total_days += days
                total_cost += cost
                d_title = f"Scope Addition: {clause[:60]}"
                add_deliverables_draft.append({"title": d_title, "description": clause})
                affected_delivs.append(d_title)

            # Also check which existing deliverables could be touched
            for dt in deliv_titles:
                if any(w in dt.lower() for w in ["storefront", "checkout", "catalog", "architecture", "home", "cart"]):
                    if dt not in affected_delivs and len(affected_delivs) < 6:
                        affected_delivs.append(dt)

            assessments.append(
                ScopeChangeFeatureAssessment(
                    feature_name=clause,
                    inclusion_status=status,
                    explanation=(
                        "Partially overlaps existing deliverables; requires extension work beyond v1.0 baseline."
                        if status == "partially_included"
                        else "Not present in the original approved scope; constitutes new out-of-scope work."
                    ),
                    affected_deliverables=affected_delivs[:3],
                )
            )

        is_scope_change = len(new_requirements) > 0
        if not is_scope_change:
            summary = "Requested item appears to be covered within the existing approved scope. No additional cost or timeline extension estimated."
            proposal_title = "Scope Clarification (No Additional Charge)"
        else:
            summary = (
                f"Detected {len(new_requirements)} new out-of-scope requirement(s) not included in the original approved baseline. "
                f"Estimated impact: +{total_days} day(s) and +{currency}{total_cost:,.0f}."
            )
            proposal_title = matched_titles[0] if len(matched_titles) == 1 else f"Scope Change: {matched_titles[0]} (+{len(matched_titles) - 1} more)"

        time_expl = (
            f"Adds approximately +{total_days} development & QA day(s) beyond the current {project.get('duration_days', 0)}-day schedule."
            if total_days > 0
            else "No timeline impact expected."
        )
        cost_expl = (
            f"Estimated additional cost of +{currency}{total_cost:,.0f} on top of current {currency}{base_budget:,.0f} official budget."
            if total_cost > 0
            else "No budget increase required."
        )

        comparison = ScopeChangeComparison(
            original_approved_scope=original_scope_items[:12],
            newly_requested_features=clauses,
            additional_work=new_requirements or ["No additional out-of-scope work detected"],
            estimated_time_impact=f"+{total_days} day(s)" if total_days else "0 days",
            estimated_cost_impact=f"+{currency}{total_cost:,.0f}" if total_cost else f"{currency}0",
        )

        proposal_draft = ScopeChangeProposalDraft(
            title=proposal_title,
            description=requested_change.strip(),
            reason=(
                "Requested after initial scope agreement and not covered in the approved baseline."
                if is_scope_change
                else "Clarification against existing approved deliverables."
            ),
            client_benefits="Delivers the newly requested capabilities cleanly without compromising existing milestones.",
            estimated_days=total_days,
            estimated_cost=float(total_cost),
            additional_deliverables=add_deliverables_draft,
            supporting_notes="Generated by BriefReady Scope Analysis Engine. Requires explicit client approval before updating official scope.",
        )

        return ScopeChangeAnalysisResult(
            is_scope_change=is_scope_change,
            summary=summary,
            feature_assessments=assessments,
            already_included_items=already_included,
            new_requirements=new_requirements,
            affected_deliverables=affected_delivs,
            time_impact_explanation=time_expl,
            cost_impact_explanation=cost_expl,
            estimated_additional_days=total_days,
            estimated_additional_cost=float(total_cost),
            comparison=comparison,
            proposed_scope_change=proposal_draft,
            ai_can_approve=False,
            requires_client_approval=True,
        )


scope_analyzer = ScopeAnalysisEngine()
