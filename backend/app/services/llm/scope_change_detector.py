import json
from typing import Any, Dict, List, Optional, Tuple
from ...models.llm_schemas import ScopeChangeAnalysisResult
from .llm_service import LLMServiceError, llm_service
from .prompt_manager import prompt_manager
from .response_validator import response_validator
from .scope_analyzer import scope_analyzer


class ScopeChangeDetectionEngine:
    """
    Detects whether a new client request introduces out-of-scope work relative to the
    original approved scope and current official scope, and prepares a non-binding proposal draft.
    """

    async def detect_and_analyze(
        self,
        requested_change: str,
        *,
        project: Dict[str, Any],
        brief_doc: Optional[Dict[str, Any]] = None,
        deliverables: Optional[List[Dict[str, Any]]] = None,
        memory_summary: Optional[Dict[str, Any]] = None,
    ) -> Tuple[ScopeChangeAnalysisResult, str, str, str, str]:
        """
        Returns (ScopeChangeAnalysisResult, ai_mode, ai_model, ai_notice, validation_status).
        AI never approves scope changes; requires_client_approval is always True.
        """
        orig_snapshot = (brief_doc or {}).get("original_snapshot") or (brief_doc or {}).get("current_brief") or {}
        curr_brief = (brief_doc or {}).get("current_brief") or {}

        original_scope_items = list(orig_snapshot.get("confirmed_requirements") or [])
        if not original_scope_items and project.get("description"):
            original_scope_items = [project["description"]]

        current_scope_items = list(curr_brief.get("confirmed_requirements") or original_scope_items)
        deliverables = deliverables or []
        deliv_titles = [d.get("title", "") for d in deliverables if d.get("title")]

        if llm_service.is_live_enabled():
            ctx = prompt_manager.build_project_context_block(project=project, memory_summary=memory_summary)
            user_prompt = (
                f"{ctx}\n\n"
                f"Original Approved Scope (Baseline v1):\n{json.dumps(original_scope_items)}\n\n"
                f"Current Official Scope:\n{json.dumps(current_scope_items)}\n\n"
                f"Current Official Deliverables:\n{json.dumps(deliv_titles)}\n\n"
                f"Newly Requested Feature / Change:\n\"\"\"\n{requested_change}\n\"\"\""
            )
            try:
                raw_json_str, model_name = await llm_service.complete_json(
                    prompt_manager.get_system_prompt("scope_change"), user_prompt
                )
                result, val_status = response_validator.validate_scope_change(raw_json_str)
                return (
                    result,
                    "live_llm",
                    model_name,
                    f"Analyzed with Live LLM ({model_name}). Client approval is required before official scope changes.",
                    val_status,
                )
            except (LLMServiceError, ValueError) as exc:
                fallback = scope_analyzer.deterministic_analyze(
                    requested_change,
                    project=project,
                    original_scope_items=original_scope_items,
                    current_scope_items=current_scope_items,
                    deliverables=deliverables,
                )
                return (
                    fallback,
                    "rule_based",
                    "briefready-scope-detector-v1",
                    f"External LLM unavailable ({type(exc).__name__}); used BriefReady Scope Analysis Engine. Client approval required.",
                    "fallback",
                )

        fallback = scope_analyzer.deterministic_analyze(
            requested_change,
            project=project,
            original_scope_items=original_scope_items,
            current_scope_items=current_scope_items,
            deliverables=deliverables,
        )
        return (
            fallback,
            "rule_based",
            "briefready-scope-detector-v1",
            "Analyzed with BriefReady Scope Analysis Engine. Official scope never updates without explicit client approval.",
            "fallback",
        )


scope_change_detector = ScopeChangeDetectionEngine()
