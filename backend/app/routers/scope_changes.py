from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user, require_role
from ..models.llm_schemas import (
    ScopeApprovalOut,
    ScopeChangeAnalyzeRequest,
    ScopeChangeDecisionRequest,
    ScopeChangeOut,
    ScopeChangeSubmitProposalRequest,
)
from ..services.audit_service import create_notification, record_activity, resolve_client_user_id
from ..services.auth_service import new_id, utc_now_iso
from ..services.llm import memory_service, prompt_manager, scope_change_detector
from ..services.scope_service import apply_approved_proposal_to_scope

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Scope Change Detection & Approvals"])


@router.get("/scope-changes", response_model=List[ScopeChangeOut])
async def list_scope_changes(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db)
    docs = (
        await db.scope_changes.find({"project_id": project_id}, {"_id": 0})
        .sort("created_at", -1)
        .to_list(length=200)
    )
    for d in docs:
        d["project_name"] = project["name"]
    return docs


@router.post("/scope-changes/analyze", response_model=ScopeChangeOut, status_code=status.HTTP_201_CREATED)
async def analyze_scope_change(
    project_id: str,
    payload: ScopeChangeAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Analyze a newly requested client feature/change against the original approved scope.
    Accessible to both authorized freelancer and client. Never approves scope changes automatically.
    """
    project = await get_authorized_project(project_id, current_user, db)
    brief_doc = await db.project_briefs.find_one({"project_id": project_id}, {"_id": 0})
    deliverables = await db.deliverables.find({"project_id": project_id}, {"_id": 0}).to_list(length=500)
    memory_summary = await memory_service.build_isolated_project_memory(db, project_id)

    requested_text = payload.requested_change.strip()
    if payload.requester_notes.strip():
        requested_text = f"{requested_text}\nNotes: {payload.requester_notes.strip()}"

    analysis, ai_mode, ai_model, ai_notice, val_status = await scope_change_detector.detect_and_analyze(
        requested_text,
        project=project,
        brief_doc=brief_doc,
        deliverables=deliverables,
        memory_summary=memory_summary,
    )

    now = utc_now_iso()
    doc = {
        "id": new_id(),
        "project_id": project_id,
        "project_name": project["name"],
        "requested_change": payload.requested_change.strip(),
        "requester_id": current_user["id"],
        "requester_name": current_user["name"],
        "requester_role": current_user["role"],
        "ai_mode": ai_mode,
        "ai_model": ai_model,
        "ai_notice": ai_notice,
        "analysis": analysis.model_dump(),
        "status": "analyzed",
        "proposal_id": None,
        "decided_by_id": None,
        "decided_by_name": None,
        "decided_at": None,
        "client_comments": "",
        "created_at": now,
        "updated_at": now,
    }
    await db.scope_changes.insert_one(dict(doc))

    await memory_service.record_analysis_history(
        db,
        project_id=project_id,
        analysis_type="scope_change_detection",
        ai_mode=ai_mode,
        ai_model=ai_model,
        prompt_version=prompt_manager.get_version("scope_change"),
        validation_status=val_status,
        input_summary=payload.requested_change.strip()[:300],
        output_summary={
            "is_scope_change": analysis.is_scope_change,
            "new_requirements_count": len(analysis.new_requirements),
            "estimated_additional_days": analysis.estimated_additional_days,
            "estimated_additional_cost": analysis.estimated_additional_cost,
        },
        triggered_by_id=current_user["id"],
        triggered_by_role=current_user["role"],
    )

    await memory_service.append_memory(
        db,
        project_id=project_id,
        entry_type="scope_request",
        actor_role=current_user["role"],
        actor_name=current_user["name"],
        content=f"Requested scope analysis for: {payload.requested_change.strip()}",
        structured_data={"scope_change_id": doc["id"], "is_scope_change": analysis.is_scope_change},
    )

    await record_activity(
        db,
        project_id=project_id,
        project_name=project["name"],
        actor_id=current_user["id"],
        actor_name=current_user["name"],
        actor_role=current_user["role"],
        action="scope_change_analyzed",
        summary=f"Analyzed scope request: '{analysis.proposed_scope_change.title}' (Est. +{analysis.estimated_additional_days}d)",
        metadata={"scope_change_id": doc["id"], "is_scope_change": analysis.is_scope_change},
    )

    if current_user["role"] == "client":
        await create_notification(
            db,
            user_id=project["freelancer_id"],
            project_id=project_id,
            notif_type="scope_change_requested",
            title=f"Client Requested Additional Feature: {project['name']}",
            message=f"{current_user['name']} requested: {payload.requested_change.strip()[:120]}",
            link=f"/projects/{project_id}/scope-changes",
        )

    return doc


@router.post("/scope-changes/{scope_change_id}/submit-proposal", response_model=ScopeChangeOut)
async def submit_scope_change_proposal(
    project_id: str,
    scope_change_id: str,
    payload: ScopeChangeSubmitProposalRequest = ScopeChangeSubmitProposalRequest(),
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Freelancer converts an analyzed scope change into a formal Feature Proposal and submits it
    for explicit client approval. Official scope does NOT change until client approves.
    """
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    sc = await db.scope_changes.find_one({"id": scope_change_id, "project_id": project_id}, {"_id": 0})
    if not sc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scope change record not found.")

    if sc["status"] not in ("analyzed", "modification_requested"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot submit proposal when scope change status is '{sc['status']}'.",
        )

    draft = (sc.get("analysis") or {}).get("proposed_scope_change") or {}
    now = utc_now_iso()

    title = (payload.title or draft.get("title") or "Scope Change Proposal").strip()
    description = (payload.description or draft.get("description") or sc["requested_change"]).strip()
    reason = (payload.reason or draft.get("reason") or "Requested outside original baseline scope.").strip()
    client_benefits = (
        payload.client_benefits
        or draft.get("client_benefits")
        or "Delivers newly requested functionality safely."
    ).strip()
    estimated_days = int(payload.estimated_days if payload.estimated_days is not None else draft.get("estimated_days", 0))
    estimated_cost = float(payload.estimated_cost if payload.estimated_cost is not None else draft.get("estimated_cost", 0.0))
    add_delivs = (
        payload.additional_deliverables
        if payload.additional_deliverables is not None
        else draft.get("additional_deliverables", [])
    )
    notes = (payload.supporting_notes if payload.supporting_notes is not None else draft.get("supporting_notes", "")).strip()

    proposal_id = sc.get("proposal_id") or new_id()
    proposal_doc = {
        "id": proposal_id,
        "project_id": project_id,
        "title": title,
        "description": description,
        "reason": reason,
        "client_benefits": client_benefits,
        "estimated_days": estimated_days,
        "estimated_cost": estimated_cost,
        "additional_deliverables": [
            {"title": str(d.get("title", "")).strip(), "description": str(d.get("description", "")).strip()}
            for d in add_delivs
            if str(d.get("title", "")).strip()
        ],
        "supporting_notes": notes,
        "status": "pending_approval",
        "proposed_by_id": current_user["id"],
        "proposed_by_name": current_user["name"],
        "decided_by_id": None,
        "decided_by_name": None,
        "decided_at": None,
        "client_comments": "",
        "ai_suggestion_origin": True,
        "scope_change_id": scope_change_id,
        "created_at": now,
        "updated_at": now,
    }
    await db.feature_proposals.update_one({"id": proposal_id}, {"$set": proposal_doc}, upsert=True)

    await db.scope_changes.update_one(
        {"id": scope_change_id},
        {"$set": {"status": "pending_client_approval", "proposal_id": proposal_id, "updated_at": now}},
    )

    currency = project.get("currency", "₹")
    await record_activity(
        db,
        project_id=project_id,
        project_name=project["name"],
        actor_id=current_user["id"],
        actor_name=current_user["name"],
        actor_role="freelancer",
        action="proposal_submitted",
        summary=f"Submitted scope change proposal '{title}' (+{estimated_days}d, +{currency}{estimated_cost:,.0f})",
        metadata={"proposal_id": proposal_id, "scope_change_id": scope_change_id},
    )

    client_uid = await resolve_client_user_id(db, project)
    await create_notification(
        db,
        user_id=client_uid,
        project_id=project_id,
        notif_type="new_proposal",
        title=f"Scope Change Proposal: {title}",
        message=f"{current_user['name']} submitted a scope change proposal (+{currency}{estimated_cost:,.0f}, +{estimated_days} days) on {project['name']}.",
        link=f"/projects/{project_id}/portal",
    )

    updated = await db.scope_changes.find_one({"id": scope_change_id}, {"_id": 0})
    updated["project_name"] = project["name"]
    return updated


@router.post("/scope-changes/{scope_change_id}/decide", response_model=ScopeChangeOut)
async def decide_scope_change(
    project_id: str,
    scope_change_id: str,
    payload: ScopeChangeDecisionRequest,
    current_user: Dict[str, Any] = Depends(require_role("client")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Client explicitly approves, rejects, or requests modification on a pending scope change proposal.
    Only explicit client approval updates official scope, budget, deadline, and creates a new ScopeVersion.
    """
    project = await get_authorized_project(project_id, current_user, db)
    sc = await db.scope_changes.find_one({"id": scope_change_id, "project_id": project_id}, {"_id": 0})
    if not sc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scope change record not found.")

    if sc["status"] != "pending_client_approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Scope change must be pending client approval before decision (current: '{sc['status']}').",
        )

    comments = payload.comments.strip()
    if payload.decision == "modification_requested" and not comments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide comments explaining requested modifications.",
        )

    now = utc_now_iso()
    proposal_id = sc.get("proposal_id")
    version_num = None

    if payload.decision == "approved":
        if project.get("initial_scope_status") != "approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please confirm Initial Project Scope (Version 1) before approving additional scope changes.",
            )
        claimed = await db.scope_changes.find_one_and_update(
            {"id": scope_change_id, "project_id": project_id, "status": "pending_client_approval"},
            {
                "$set": {
                    "status": "approved",
                    "decided_by_id": current_user["id"],
                    "decided_by_name": current_user["name"],
                    "decided_at": now,
                    "client_comments": comments,
                    "updated_at": now,
                }
            },
            projection={"_id": 0},
            return_document=ReturnDocument.AFTER,
        )
        if not claimed:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Scope change already decided.")

        proposal = None
        if proposal_id:
            proposal = await db.feature_proposals.find_one({"id": proposal_id, "project_id": project_id}, {"_id": 0})
        if proposal:
            version_doc = await apply_approved_proposal_to_scope(
                db,
                project=project,
                proposal=proposal,
                client_user=current_user,
                comments=comments,
            )
            version_num = version_doc.get("version_number")
    else:
        await db.scope_changes.update_one(
            {"id": scope_change_id},
            {
                "$set": {
                    "status": payload.decision,
                    "decided_by_id": current_user["id"],
                    "decided_by_name": current_user["name"],
                    "decided_at": now,
                    "client_comments": comments,
                    "updated_at": now,
                }
            },
        )
        if proposal_id:
            await db.feature_proposals.update_one(
                {"id": proposal_id},
                {
                    "$set": {
                        "status": payload.decision,
                        "decided_by_id": current_user["id"],
                        "decided_by_name": current_user["name"],
                        "decided_at": now,
                        "client_comments": comments,
                        "updated_at": now,
                    }
                },
            )
        await record_activity(
            db,
            project_id=project_id,
            project_name=project["name"],
            actor_id=current_user["id"],
            actor_name=current_user["name"],
            actor_role="client",
            action="client_rejected" if payload.decision == "rejected" else "modification_requested",
            summary=f"Scope change '{sc['requested_change'][:60]}' -> {payload.decision}",
            metadata={"scope_change_id": scope_change_id, "comments": comments},
        )

    # Record ScopeApprovals & Conversation Memory
    await db.scope_approvals.insert_one(
        {
            "id": new_id(),
            "project_id": project_id,
            "approval_type": "scope_change_proposal",
            "scope_change_id": scope_change_id,
            "proposal_id": proposal_id,
            "decision": payload.decision,
            "decided_by_id": current_user["id"],
            "decided_by_name": current_user["name"],
            "comments": comments,
            "version_number": version_num,
            "created_at": now,
        }
    )

    await memory_service.append_memory(
        db,
        project_id=project_id,
        entry_type="scope_decision",
        actor_role="client",
        actor_name=current_user["name"],
        content=f"Client {payload.decision} scope change: {sc['requested_change'][:120]}",
        structured_data={"scope_change_id": scope_change_id, "decision": payload.decision, "version_number": version_num},
    )

    updated = await db.scope_changes.find_one({"id": scope_change_id}, {"_id": 0})
    updated["project_name"] = project["name"]
    return updated


@router.get("/scope-approvals", response_model=List[ScopeApprovalOut])
async def list_scope_approvals(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    return (
        await db.scope_approvals.find({"project_id": project_id}, {"_id": 0})
        .sort("created_at", -1)
        .to_list(length=200)
    )
