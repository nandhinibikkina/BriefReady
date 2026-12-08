import json
import re
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar
from pydantic import BaseModel, ValidationError
from ...models.brief import BriefContent
from ...models.llm_schemas import (
    AmbiguityDetectionResult,
    ClarificationGenerationResult,
    MissingInfoDetectionResult,
    RequirementExtractionResult,
    ScopeChangeAnalysisResult,
)

T = TypeVar("T", bound=BaseModel)


def dedupe_str_list(items: List[Any]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items or []:
        cleaned = str(item).strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            out.append(cleaned)
    return out


def split_exact_sentences(text: str) -> List[str]:
    """Split text into exact verbatim sentences/lines present in the source string."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    sentences: List[str] = []
    for ln in lines:
        parts = re.split(r"(?<=[.!?])\s+", ln)
        for p in parts:
            cleaned = p.strip()
            if cleaned and cleaned in text:
                sentences.append(cleaned)
    return dedupe_str_list(sentences) if sentences else ([text.strip()] if (text or "").strip() else [])


def verify_quotes(candidate_quotes: List[str], raw_text: str) -> List[str]:
    """Ensure every quote is a verbatim substring of raw_text; fallback to exact sentences."""
    verified = [
        q.strip()
        for q in (candidate_quotes or [])
        if isinstance(q, str) and q.strip() and q.strip() in (raw_text or "")
    ]
    if verified:
        return dedupe_str_list(verified)
    return split_exact_sentences(raw_text)


class AIResponseValidator:
    """
    Validates and sanitizes raw LLM JSON responses against strict Pydantic schemas,
    enforces grounding rules, and prevents invalid JSON or unsafe auto-approvals.
    """

    @staticmethod
    def parse_json_payload(raw_output: Any) -> Tuple[Dict[str, Any], str]:
        """Parse dict or string (including markdown-fenced JSON) into a dict."""
        if isinstance(raw_output, dict):
            return raw_output, "valid"
        if not isinstance(raw_output, str) or not raw_output.strip():
            raise ValueError("Empty LLM output")

        text = raw_output.strip()
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed, "valid"
        except json.JSONDecodeError:
            pass

        # Strip markdown fences or extract first JSON object block
        fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        try:
            parsed = json.loads(fenced)
            if isinstance(parsed, dict):
                return parsed, "repaired"
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed, "repaired"

        raise ValueError("Could not parse valid JSON object from LLM output.")

    @classmethod
    def validate_model(cls, raw_output: Any, schema_cls: Type[T]) -> Tuple[T, str]:
        payload, parse_status = cls.parse_json_payload(raw_output)
        try:
            model = schema_cls.model_validate(payload)
            return model, parse_status
        except ValidationError as exc:
            raise ValueError(f"Schema validation failed for {schema_cls.__name__}: {exc}") from exc

    @classmethod
    def validate_and_normalize_brief(
        cls,
        raw: Dict[str, Any],
        raw_text: str,
        *,
        db_budget_str: Optional[str] = None,
        db_timeline_str: Optional[str] = None,
        project: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Normalize brief payload, verify verbatim quotes, and enforce DB budget/timeline."""
        meta = raw.get("extracted_metadata") or {}
        deliverables = []
        seen_delivs = set()
        for d in raw.get("deliverables_checklist") or []:
            if isinstance(d, dict) and d.get("title"):
                title = str(d["title"]).strip()
                if title.lower() not in seen_delivs:
                    seen_delivs.add(title.lower())
                    deliverables.append(
                        {
                            "title": title,
                            "description": str(d.get("description") or "").strip(),
                            "category": str(d.get("category") or "Core").strip(),
                        }
                    )
            elif isinstance(d, str) and d.strip():
                title = d.strip()
                if title.lower() not in seen_delivs:
                    seen_delivs.add(title.lower())
                    deliverables.append({"title": title, "description": "", "category": "Core"})

        assumptions = []
        for a in dedupe_str_list(raw.get("suggested_assumptions") or []):
            if "[UNCONFIRMED]" not in a.upper():
                assumptions.append(f"[UNCONFIRMED] {a}")
            else:
                assumptions.append(a)

        confirmed = dedupe_str_list(raw.get("confirmed_requirements") or [])
        unclear = dedupe_str_list(raw.get("unclear_requirements") or [])
        missing = dedupe_str_list(raw.get("missing_information") or [])
        questions = dedupe_str_list(raw.get("questions_for_client") or [])
        quotes = verify_quotes(raw.get("original_client_quotes") or [], raw_text)

        bt = raw.get("budget_and_timeline") or {}
        currency = (project.get("currency") if project else None) or bt.get("currency") or "₹"
        budget_val = db_budget_str or str(meta.get("mentioned_budget") or bt.get("budget") or "Not specified").strip() or "Not specified"
        timeline_val = db_timeline_str or str(meta.get("mentioned_timeline") or bt.get("deadline") or "Not specified").strip() or "Not specified"
        duration_days = (project.get("duration_days") if project else None) or bt.get("duration_days")

        pending_reqs = dedupe_str_list(raw.get("pending_requirements") or (unclear + missing))
        unresolved_qs = dedupe_str_list(raw.get("unresolved_questions") or questions)

        normalized = {
            "project_overview": str(raw.get("project_overview") or meta.get("client_goal_summary") or "").strip()
            or (quotes[0] if quotes else "Not specified"),
            "project_objectives": dedupe_str_list(raw.get("project_objectives") or []),
            "pending_requirements": pending_reqs,
            "functional_scope": dedupe_str_list(raw.get("functional_scope") or confirmed),
            "technical_scope": dedupe_str_list(raw.get("technical_scope") or []),
            "dependencies": dedupe_str_list(raw.get("dependencies") or []),
            "budget_and_timeline": {
                "budget": budget_val,
                "currency": currency,
                "deadline": timeline_val,
                "duration_days": int(duration_days) if duration_days is not None else None,
                "notes": str(bt.get("notes") or "Authoritative budget and deadline reflect stored project terms.").strip(),
            },
            "unresolved_questions": unresolved_qs,
            "confirmed_requirements": confirmed,
            "unclear_requirements": unclear,
            "missing_information": missing,
            "original_client_quotes": quotes,
            "deliverables_checklist": deliverables,
            "questions_for_client": questions,
            "suggested_assumptions": assumptions,
            "extracted_metadata": {
                "target_platform": str(meta.get("target_platform") or "Not specified").strip() or "Not specified",
                "mentioned_budget": budget_val,
                "mentioned_timeline": timeline_val,
                "client_goal_summary": str(meta.get("client_goal_summary") or "Not specified").strip() or "Not specified",
            },
            "approved_features": [],
        }

        validated = BriefContent.model_validate(normalized)
        return validated.model_dump()

    @classmethod
    def validate_extraction(
        cls,
        raw_output: Any,
        raw_text: str,
        *,
        db_budget_str: Optional[str] = None,
        db_timeline_str: Optional[str] = None,
    ) -> Tuple[RequirementExtractionResult, str]:
        model, status = cls.validate_model(raw_output, RequirementExtractionResult)
        data = model.model_dump()
        data["original_client_quotes"] = verify_quotes(data.get("original_client_quotes") or [], raw_text)
        if db_budget_str:
            data["budget"] = db_budget_str
        if db_timeline_str:
            data["deadline"] = db_timeline_str
        assumptions = []
        for a in dedupe_str_list(data.get("unconfirmed_assumptions") or []):
            assumptions.append(a if "[UNCONFIRMED]" in a.upper() else f"[UNCONFIRMED] {a}")
        data["unconfirmed_assumptions"] = assumptions
        # Never allow assumptions to appear as Confirmed classified requirements
        for item in data.get("classified_requirements", []):
            if item.get("status") == "Confirmed" and "[UNCONFIRMED]" in (item.get("statement") or "").upper():
                item["status"] = "Needs Client Confirmation"
        return RequirementExtractionResult.model_validate(data), status

    @classmethod
    def validate_ambiguities(cls, raw_output: Any) -> Tuple[AmbiguityDetectionResult, str]:
        return cls.validate_model(raw_output, AmbiguityDetectionResult)

    @classmethod
    def validate_missing_info(cls, raw_output: Any) -> Tuple[MissingInfoDetectionResult, str]:
        return cls.validate_model(raw_output, MissingInfoDetectionResult)

    @classmethod
    def validate_clarification_questions(cls, raw_output: Any) -> Tuple[ClarificationGenerationResult, str]:
        return cls.validate_model(raw_output, ClarificationGenerationResult)

    @classmethod
    def validate_scope_change(cls, raw_output: Any) -> Tuple[ScopeChangeAnalysisResult, str]:
        payload, parse_status = cls.parse_json_payload(raw_output)
        # Enforce non-negotiable security invariant: AI NEVER auto-approves scope changes
        payload["ai_can_approve"] = False
        payload["requires_client_approval"] = True
        model = ScopeChangeAnalysisResult.model_validate(payload)
        return model, parse_status


response_validator = AIResponseValidator()
