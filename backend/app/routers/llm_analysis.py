from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user, require_role
from ..models.llm_schemas import (
    AmbiguityDetectionResult,
    AnalyzeRequirementsRequest,
    ClarificationGenerationResult,
    LLMAnalysisHistoryOut,
    MissingInfoDetectionResult,
    ProjectConversationHistoryOut,
    ProjectRequirementsOut,
    ReanalyzeWithAnswersRequest,
    RequirementExtractionResult,
)
from ..services.audit_service import record_activity
from ..services.auth_service import new_id, utc_now_iso
from ..services.llm import (
    ambiguity_detector,
    brief_generator,
    memory_service,
    missing_info_detector,
    prompt_manager,
    question_generator,
    requirement_extractor,
)

router = APIRouter(prefix="/api/projects/{project_id}", tags=["LLM Requirement Analysis & Memory"])


async def _resolve_raw_request_and_source(
    db: AsyncIOMotorDatabase, project: Dict[str, Any], provided_text: str | None = None
) -> tuple[str, Dict[str, Any] | None]:
    source_request = None
    if project.get("request_id"):
        source_request = await db.project_requests.find_one(
            {"id": project["request_id"]}, {"_id": 0, "attachments.data_base64": 0}
        )

    if provided_text and provided_text.strip():
        return provided_text.strip(), source_request

    brief_doc = await db.project_briefs.find_one({"project_id": project["id"]}, {"_id": 0})
    if brief_doc and brief_doc.get("raw_client_request"):
        return brief_doc["raw_client_request"], source_request

    if source_request:
        parts = [
            source_request.get("project_description", ""),
            source_request.get("detailed_requirements", ""),
        ]
        if source_request.get("expected_deliverables"):
            parts.append(f"Expected deliverables: {', '.join(source_request['expected_deliverables'])}.")
        combined = "\n\n".join(p for p in parts if p and p.strip())
        if combined:
            return combined, source_request

    desc = (project.get("description") or "").strip()
    if not desc:
        desc = f"Project: {project.get('name', 'Untitled Project')}"
    return desc, source_request


async def _run_full_requirement_analysis(
    db: AsyncIOMotorDatabase,
    *,
    project: Dict[str, Any],
    raw_text: str,
    source_request: Dict[str, Any] | None,
    user: Dict[str, Any],
    include_memory: bool = True,
) -> Dict[str, Any]:
    project_id = project["id"]
    memory_summary = (
        await memory_service.build_isolated_project_memory(db, project_id)
        if include_memory
        else {"previous_questions": [], "answered_clarifications": [], "approved_features": []}
    )

    extraction, ext_mode, ext_model, ext_val = await requirement_extractor.extract(
        raw_text, project=project, source_request=source_request, memory_summary=memory_summary
    )
    ambiguities, amb_mode, amb_model, amb_val = await ambiguity_detector.detect(
        raw_text, extraction=extraction, project=project, memory_summary=memory_summary
    )
    missing_info, miss_mode, miss_model, miss_val = await missing_info_detector.detect(
        raw_text, project=project, source_request=source_request, memory_summary=memory_summary
    )
    qgen, q_mode, q_model, q_val = await question_generator.generate(
        raw_text,
        ambiguities=ambiguities,
        missing_info=missing_info,
        project=project,
        memory_summary=memory_summary,
    )

    ai_mode = "live_llm" if "live_llm" in (ext_mode, amb_mode, miss_mode, q_mode) else "rule_based"
    ai_model = ext_model if ai_mode == "live_llm" else "briefready-analyzer-v2"
    answers_count = len(memory_summary.get("answered_clarifications") or [])
    ai_notice = (
        f"Requirement analysis completed ({ai_mode}: {ai_model}) incorporating {answers_count} client clarification answer(s)."
    )

    now = utc_now_iso()
    existing = await db.project_requirements.find_one({"project_id": project_id}, {"_id": 0})
    analysis_id = existing["id"] if existing else new_id()

    doc = {
        "id": analysis_id,
        "project_id": project_id,
        "raw_client_request": raw_text,
        "ai_mode": ai_mode,
        "ai_model": ai_model,
        "ai_notice": ai_notice,
        "extraction": extraction.model_dump(),
        "ambiguity_detection": ambiguities.model_dump(),
        "missing_info_detection": missing_info.model_dump(),
        "generated_questions": [q.model_dump() for q in qgen.questions],
        "answers_incorporated_count": answers_count,
        "created_by": existing.get("created_by", user["id"]) if existing else user["id"],
        "created_at": existing.get("created_at", now) if existing else now,
        "updated_at": now,
    }
    await db.project_requirements.update_one({"project_id": project_id}, {"$set": doc}, upsert=True)

    # Persist normalized ExtractedRequirements items
    await db.extracted_requirements.delete_many({"project_id": project_id})
    ext_items = []
    for item in extraction.classified_requirements:
        ext_items.append(
            {
                "id": new_id(),
                "analysis_id": analysis_id,
                "project_id": project_id,
                **item.model_dump(),
                "created_at": now,
            }
        )
    if ext_items:
        await db.extracted_requirements.insert_many(ext_items)

    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="requirement_analysis",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("requirement_extraction"),
        validation_status=ext_val,
        input_summary=raw_text[:300],
        output_summary={
            "classified_count": len(extraction.classified_requirements),
            "ambiguities_count": len(ambiguities.ambiguities),
            "missing_count": len(missing_info.missing_items),
            "questions_count": len(qgen.questions),
            "answers_incorporated": answers_count,
        },
        triggered_by_id=user["id"],
        triggered_by_role=user["role"],
    )

    await memory_service.append_memory(
        db,
        project_id=project_id,
        entry_type="requirement_analysis",
        actor_role=user["role"],
        actor_name=user["name"],
        content=f"Ran requirement analysis ({len(extraction.classified_requirements)} classified items, {len(ambiguities.ambiguities)} ambiguities, {len(missing_info.missing_items)} missing items).",
        structured_data={
            "analysis_id": analysis_id,
            "answers_incorporated": answers_count,
            "questions_generated": len(qgen.questions),
        },
    )

    await record_activity(
        db,
        project_id=project_id,
        project_name=project["name"],
        actor_id=user["id"],
        actor_name=user["name"],
        actor_role=user["role"],
        action="requirements_analyzed",
        summary=f"Analyzed project requirements ({ai_mode}) — {len(ambiguities.ambiguities)} ambiguities, {len(missing_info.missing_items)} missing details",
        metadata={"analysis_id": analysis_id, "answers_incorporated": answers_count},
    )

    return doc


@router.get("/analysis/requirements", response_model=ProjectRequirementsOut)
async def get_project_requirements_analysis(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    doc = await db.project_requirements.find_one({"project_id": project_id}, {"_id": 0})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No requirement analysis has been run yet for this project.",
        )
    return doc


@router.post("/analysis/requirements", response_model=ProjectRequirementsOut)
async def analyze_project_requirements(
    project_id: str,
    payload: AnalyzeRequirementsRequest = AnalyzeRequirementsRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    raw_text, source_request = await _resolve_raw_request_and_source(db, project, payload.raw_client_request)
    return await _run_full_requirement_analysis(
        db,
        project=project,
        raw_text=raw_text,
        source_request=source_request,
        user=current_user,
        include_memory=payload.include_memory,
    )


@router.post("/analysis/extract", response_model=RequirementExtractionResult)
async def extract_requirements_only(
    project_id: str,
    payload: AnalyzeRequirementsRequest = AnalyzeRequirementsRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    raw_text, source_request = await _resolve_raw_request_and_source(db, project, payload.raw_client_request)
    memory_summary = (
        await memory_service.build_isolated_project_memory(db, project_id) if payload.include_memory else None
    )
    result, ai_mode, ai_model, val_status = await requirement_extractor.extract(
        raw_text, project=project, source_request=source_request, memory_summary=memory_summary
    )
    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="requirement_extraction",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("requirement_extraction"),
        validation_status=val_status,
        input_summary=raw_text[:300],
        output_summary={"classified_count": len(result.classified_requirements)},
        triggered_by_id=current_user["id"],
        triggered_by_role="freelancer",
    )
    return result


@router.post("/analysis/ambiguities", response_model=AmbiguityDetectionResult)
async def detect_project_ambiguities(
    project_id: str,
    payload: AnalyzeRequirementsRequest = AnalyzeRequirementsRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    raw_text, _ = await _resolve_raw_request_and_source(db, project, payload.raw_client_request)
    memory_summary = (
        await memory_service.build_isolated_project_memory(db, project_id) if payload.include_memory else None
    )
    result, ai_mode, ai_model, val_status = await ambiguity_detector.detect(
        raw_text, project=project, memory_summary=memory_summary
    )
    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="ambiguity_detection",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("ambiguity_detection"),
        validation_status=val_status,
        input_summary=raw_text[:300],
        output_summary={"ambiguities_count": len(result.ambiguities)},
        triggered_by_id=current_user["id"],
        triggered_by_role="freelancer",
    )
    return result


@router.post("/analysis/missing-info", response_model=MissingInfoDetectionResult)
async def detect_project_missing_info(
    project_id: str,
    payload: AnalyzeRequirementsRequest = AnalyzeRequirementsRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    raw_text, source_request = await _resolve_raw_request_and_source(db, project, payload.raw_client_request)
    memory_summary = (
        await memory_service.build_isolated_project_memory(db, project_id) if payload.include_memory else None
    )
    result, ai_mode, ai_model, val_status = await missing_info_detector.detect(
        raw_text, project=project, source_request=source_request, memory_summary=memory_summary
    )
    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="missing_info_detection",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("missing_info"),
        validation_status=val_status,
        input_summary=raw_text[:300],
        output_summary={"missing_count": len(result.missing_items), "resolved_count": len(result.resolved_items)},
        triggered_by_id=current_user["id"],
        triggered_by_role="freelancer",
    )
    return result


@router.post("/analysis/clarification-questions", response_model=ClarificationGenerationResult)
async def generate_project_clarification_questions(
    project_id: str,
    payload: AnalyzeRequirementsRequest = AnalyzeRequirementsRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    raw_text, source_request = await _resolve_raw_request_and_source(db, project, payload.raw_client_request)
    memory_summary = (
        await memory_service.build_isolated_project_memory(db, project_id) if payload.include_memory else None
    )
    ambiguities, _, _, _ = await ambiguity_detector.detect(raw_text, project=project, memory_summary=memory_summary)
    missing_info, _, _, _ = await missing_info_detector.detect(
        raw_text, project=project, source_request=source_request, memory_summary=memory_summary
    )
    result, ai_mode, ai_model, val_status = await question_generator.generate(
        raw_text, ambiguities=ambiguities, missing_info=missing_info, project=project, memory_summary=memory_summary
    )
    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="clarification_questions",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("clarification_questions"),
        validation_status=val_status,
        input_summary=raw_text[:300],
        output_summary={"questions_count": len(result.questions)},
        triggered_by_id=current_user["id"],
        triggered_by_role="freelancer",
    )
    return result


@router.post("/analysis/reanalyze-with-answers", response_model=ProjectRequirementsOut)
async def reanalyze_requirements_with_client_answers(
    project_id: str,
    payload: ReanalyzeWithAnswersRequest = ReanalyzeWithAnswersRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Re-analyze project requirements using actual client clarification answers stored in Project Memory,
    updating requirement classifications and optionally refreshing the draft project brief.
    """
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    existing_req = await db.project_requirements.find_one({"project_id": project_id}, {"_id": 0})
    provided_raw = existing_req.get("raw_client_request") if existing_req else None
    raw_text, source_request = await _resolve_raw_request_and_source(db, project, provided_raw)

    analysis_doc = await _run_full_requirement_analysis(
        db,
        project=project,
        raw_text=raw_text,
        source_request=source_request,
        user=current_user,
        include_memory=True,
    )

    # Optionally refresh an existing draft brief with updated client answers
    if payload.update_brief:
        brief_doc = await db.project_briefs.find_one({"project_id": project_id}, {"_id": 0})
        if brief_doc:
            memory_summary = await memory_service.build_isolated_project_memory(db, project_id)
            regen = await brief_generator.generate(
                brief_doc.get("raw_client_request", raw_text),
                project=project,
                source_request=source_request,
                memory_summary=memory_summary,
            )
            new_brief = regen["brief"]
            preserved_approved = (brief_doc.get("current_brief") or {}).get("approved_features") or []
            if preserved_approved:
                new_brief["approved_features"] = preserved_approved
            now = utc_now_iso()
            update_fields: Dict[str, Any] = {
                "current_brief": new_brief,
                "ai_mode": regen["ai_mode"],
                "ai_model": regen["ai_model"],
                "updated_at": now,
            }
            if project.get("initial_scope_status") != "approved":
                update_fields["original_snapshot"] = new_brief
            await db.project_briefs.update_one({"project_id": project_id}, {"$set": update_fields})

    return analysis_doc


@router.get("/analysis/history", response_model=List[LLMAnalysisHistoryOut])
async def get_project_analysis_history(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    return await memory_service.get_analysis_history(db, project_id)


@router.get("/memory")
async def get_project_conversation_memory(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Retrieve strictly project-isolated conversation memory timeline and summary."""
    await get_authorized_project(project_id, current_user, db)
    timeline: List[ProjectConversationHistoryOut] = await memory_service.get_memory_timeline(db, project_id)
    summary = await memory_service.build_isolated_project_memory(db, project_id)
    return {"project_id": project_id, "summary": summary, "timeline": timeline}
