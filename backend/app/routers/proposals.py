import math
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user, require_role
from ..models.proposal import (
    FeatureAnalyzeRequest,
    FeatureAnalyzeResponse,
    ProposalCreate,
    ProposalDecisionRequest,
    ProposalOut,
    ProposalUpdate,
    ScopeImpactAnalysis,
)
from ..services.audit_service import create_notification, record_activity, resolve_client_user_id
from ..services.auth_service import new_id, utc_now_iso
from ..services.feature_estimator import analyze_feature_effort_and_cost
from ..services.llm import memory_service
from ..services.scope_service import apply_approved_proposal_to_scope, calculate_scope_impact

router = APIRouter(tags=["Feature Proposals & Client Portal"])


def _enrich_proposal(project: Dict[str, Any], proposal: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(proposal)
    out.pop("_id", None)
    out["project_name"] = project.get("name", "")
    out.setdefault("work_breakdown", None)
    out.setdefault("estimated_development_hours", 0.0)
    out.setdefault("hourly_rate", None)
    out.setdefault("daily_working_hours", 6.0)
    out.setdefault(
        "additional_working_days",
        round(float(out.get("estimated_development_hours") or 0) / max(1.0, float(out.get("daily_working_hours") or 6.0)), 2)
        if out.get("estimated_development_hours")
        else float(out.get("estimated_days") or 0),
    )
    out.setdefault("ai_estimation_explanation", "")
    out.setdefault("original_project_budget", float(project.get("original_budget", project.get("budget", 0)) or 0))
    out.setdefault("updated_project_budget", None)
    out["impact_analysis"] = calculate_scope_impact(project, out)
    return out


def _resolve_effort_fields(
    *,
    payload: ProposalCreate | ProposalUpdate,
    current_user: Dict[str, Any],
    existing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    wb_dict = (
        payload.work_breakdown.model_dump()
        if payload.work_breakdown is not None
        else (existing.get("work_breakdown") if existing else None)
    )
    if payload.work_breakdown is not None:
        total_hours = round(
            float(wb_dict["frontend_hours"])
            + float(wb_dict["backend_hours"])
            + float(wb_dict["database_hours"])
            + float(wb_dict["integration_hours"])
            + float(wb_dict["testing_hours"]),
            2,
        )
    elif payload.estimated_development_hours is not None:
        total_hours = round(float(payload.estimated_development_hours), 2)
    else:
        total_hours = round(float(existing.get("estimated_development_hours", 0) or 0), 2) if existing else 0.0

    rate = (
        float(payload.hourly_rate)
        if payload.hourly_rate is not None
        else (
            existing.get("hourly_rate")
            if (existing and existing.get("hourly_rate") is not None)
            else current_user.get("hourly_rate")
        )
    )
    rate_val = float(rate) if (rate is not None and float(rate) > 0) else None

    daily_hours = (
        float(payload.daily_working_hours)
        if payload.daily_working_hours is not None
        else float(
            (existing.get("daily_working_hours") if existing else None)
            or current_user.get("daily_working_hours")
            or 6.0
        )
    )
    daily_hours = max(1.0, daily_hours)

    working_days = round(total_hours / daily_hours, 2) if total_hours > 0 else float(
        payload.estimated_days if payload.estimated_days is not None else (existing.get("estimated_days", 0) if existing else 0)
    )

    if payload.auto_calculate_from_hours or (payload.estimated_cost is None and existing is None):
        if rate_val is not None and total_hours > 0:
            est_cost = round(total_hours * rate_val, 2)
        elif payload.estimated_cost is not None:
            est_cost = float(payload.estimated_cost)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please configure an hourly rate (or enter an estimated cost) to calculate feature cost.",
            )
    elif payload.estimated_cost is not None:
        est_cost = float(payload.estimated_cost)
    else:
        est_cost = float(existing.get("estimated_cost", 0) or 0) if existing else 0.0

    if payload.auto_calculate_from_hours or (payload.estimated_days is None and existing is None):
        est_days = max(1, math.ceil(working_days)) if total_hours > 0 else int(payload.estimated_days or 0)
    elif payload.estimated_days is not None:
        est_days = int(payload.estimated_days)
    else:
        est_days = int(existing.get("estimated_days", 0) or 0) if existing else 0

    return {
        "work_breakdown": wb_dict,
        "estimated_development_hours": total_hours,
        "hourly_rate": rate_val,
        "daily_working_hours": daily_hours,
        "additional_working_days": working_days,
        "estimated_cost": est_cost,
        "estimated_days": est_days,
    }


@router.get("/api/proposals", response_model=List[ProposalOut])
async def list_all_accessible_proposals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if current_user["role"] == "freelancer":
        proj_query: Dict[str, Any] = {"freelancer_id": current_user["id"]}
    else:
        email = current_user["email"].lower()
        proj_query = {"$or": [{"client_id": current_user["id"]}, {"client_email": email}]}

    projects = await db.projects.find(proj_query, {"_id": 0}).to_list(length=500)
    proj_map = {p["id"]: p for p in projects}
    if not proj_map:
        return []

    prop_query: Dict[str, Any] = {"project_id": {"$in": list(proj_map.keys())}}
    if current_user["role"] == "client":
        prop_query["status"] = {"$ne": "draft"}
    if status_filter:
        if current_user["role"] == "client" and status_filter == "draft":
            return []
        prop_query["status"] = status_filter

    docs = await db.feature_proposals.find(prop_query, {"_id": 0}).sort("updated_at", -1).to_list(length=500)
    return [_enrich_proposal(proj_map[d["project_id"]], d) for d in docs if d["project_id"] in proj_map]


@router.get("/api/projects/{project_id}/proposals", response_model=List[ProposalOut])
async def list_project_proposals(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db)
    query: Dict[str, Any] = {"project_id": project_id}
    if current_user["role"] == "client":
        query["status"] = {"$ne": "draft"}
    docs = await db.feature_proposals.find(query, {"_id": 0}).sort("created_at", -1).to_list(length=200)
    return [_enrich_proposal(project, d) for d in docs]


@router.post("/api/projects/{project_id}/proposals/analyze-feature", response_model=FeatureAnalyzeResponse)
async def analyze_proposed_feature(
    project_id: str,
    payload: FeatureAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Analyze a proposed additional feature description and calculate hours, cost (hours × hourly_rate), and working days."""
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)

    rate = payload.hourly_rate if payload.hourly_rate is not None else current_user.get("hourly_rate")
    daily_hours = (
        float(payload.daily_working_hours)
        if payload.daily_working_hours is not None
        else float(current_user.get("daily_working_hours") or 6.0)
    )

    if payload.save_rate_to_profile and (payload.hourly_rate is not None or payload.daily_working_hours is not None):
        user_updates: Dict[str, Any] = {"updated_at": utc_now_iso()}
        if payload.hourly_rate is not None:
            user_updates["hourly_rate"] = float(payload.hourly_rate)
        if payload.daily_working_hours is not None:
            user_updates["daily_working_hours"] = daily_hours
        await db.users.update_one({"id": current_user["id"]}, {"$set": user_updates})

    analysis = await analyze_feature_effort_and_cost(
        title=payload.title,
        description=payload.description,
        reason=payload.reason,
        hourly_rate=rate,
        daily_working_hours=daily_hours,
        use_live_llm=payload.use_live_llm,
    )

    orig_budget = float(project.get("original_budget", project.get("budget", 0)) or 0)
    curr_budget = float(project.get("budget", 0) or 0)
    updated_budget = round(curr_budget + analysis["additional_feature_cost"], 2)

    return {
        **analysis,
        "currency": project.get("currency", "₹"),
        "original_project_budget": orig_budget,
        "current_project_budget": curr_budget,
        "estimated_updated_budget": updated_budget,
    }


@router.post("/api/projects/{project_id}/proposals", response_model=ProposalOut, status_code=status.HTTP_201_CREATED)
async def create_proposal(
    project_id: str,
    payload: ProposalCreate,
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    now = utc_now_iso()
    initial_status = "pending_approval" if payload.submit_immediately else "draft"
    resolved = _resolve_effort_fields(payload=payload, current_user=current_user)
    orig_budget = float(project.get("original_budget", project.get("budget", 0)) or 0)

    doc = {
        "id": new_id(),
        "project_id": project_id,
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "reason": payload.reason.strip(),
        "client_benefits": payload.client_benefits.strip(),
        "estimated_days": resolved["estimated_days"],
        "estimated_cost": resolved["estimated_cost"],
        "work_breakdown": resolved["work_breakdown"],
        "estimated_development_hours": resolved["estimated_development_hours"],
        "hourly_rate": resolved["hourly_rate"],
        "daily_working_hours": resolved["daily_working_hours"],
        "additional_working_days": resolved["additional_working_days"],
        "ai_estimation_explanation": payload.ai_estimation_explanation.strip(),
        "original_project_budget": orig_budget,
        "updated_project_budget": None,
        "additional_deliverables": [d.model_dump() for d in payload.additional_deliverables],
        "supporting_notes": payload.supporting_notes.strip(),
        "status": initial_status,
        "proposed_by_id": current_user["id"],
        "proposed_by_name": current_user["name"],
        "decided_by_id": None,
        "decided_by_name": None,
        "decided_at": None,
        "client_comments": "",
        "ai_suggestion_origin": payload.ai_suggestion_origin,
        "created_at": now,
        "updated_at": now,
    }
    await db.feature_proposals.insert_one(dict(doc))

    currency = project.get("currency", "₹")
    await record_activity(
        db,
        project_id=project_id,
        project_name=project["name"],
        actor_id=current_user["id"],
        actor_name=current_user["name"],
        actor_role="freelancer",
        action="proposal_created",
        summary=f"Created feature proposal '{doc['title']}' (+{doc['estimated_days']} days, +{currency}{doc['estimated_cost']:,.0f})",
        metadata={"proposal_id": doc["id"]},
    )

    if payload.submit_immediately:
        await record_activity(
            db,
            project_id=project_id,
            project_name=project["name"],
            actor_id=current_user["id"],
            actor_name=current_user["name"],
            actor_role="freelancer",
            action="proposal_submitted",
            summary=f"Submitted proposal '{doc['title']}' to client for approval",
            metadata={"proposal_id": doc["id"]},
        )
        client_uid = await resolve_client_user_id(db, project)
        await create_notification(
            db,
            user_id=client_uid,
            project_id=project_id,
            notif_type="new_proposal",
            title=f"New Feature Proposal: {doc['title']}",
            message=f"{current_user['name']} proposed '{doc['title']}' (+{currency}{doc['estimated_cost']:,.0f}, +{doc['estimated_days']} days) on {project['name']}.",
            link=f"/projects/{project_id}/portal",
        )

    return _enrich_proposal(project, doc)


@router.put("/api/projects/{project_id}/proposals/{proposal_id}", response_model=ProposalOut)
async def update_proposal(
    project_id: str,
    proposal_id: str,
    payload: ProposalUpdate,
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    proposal = await db.feature_proposals.find_one({"id": proposal_id, "project_id": project_id}, {"_id": 0})
    if not proposal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")

    if proposal["status"] not in ("draft", "modification_requested"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit proposal while status is '{proposal['status']}'.",
        )

    updates: Dict[str, Any] = {}
    if payload.title is not None:
        updates["title"] = payload.title.strip()
    if payload.description is not None:
        updates["description"] = payload.description.strip()
    if payload.reason is not None:
        updates["reason"] = payload.reason.strip()
    if payload.client_benefits is not None:
        updates["client_benefits"] = payload.client_benefits.strip()
    if payload.ai_estimation_explanation is not None:
        updates["ai_estimation_explanation"] = payload.ai_estimation_explanation.strip()
    if payload.additional_deliverables is not None:
        updates["additional_deliverables"] = [d.model_dump() for d in payload.additional_deliverables]
    if payload.supporting_notes is not None:
        updates["supporting_notes"] = payload.supporting_notes.strip()

    if any(
        val is not None
        for val in (
            payload.work_breakdown,
            payload.estimated_development_hours,
            payload.hourly_rate,
            payload.daily_working_hours,
            payload.estimated_cost,
            payload.estimated_days,
        )
    ) or payload.auto_calculate_from_hours:
        resolved = _resolve_effort_fields(payload=payload, current_user=current_user, existing=proposal)
        updates.update(resolved)

    if updates:
        updates["updated_at"] = utc_now_iso()
        await db.feature_proposals.update_one({"id": proposal_id}, {"$set": updates})

    updated = await db.feature_proposals.find_one({"id": proposal_id}, {"_id": 0})
    return _enrich_proposal(project, updated)


@router.post("/api/projects/{project_id}/proposals/{proposal_id}/submit", response_model=ProposalOut)
async def submit_proposal(
    project_id: str,
    proposal_id: str,
    current_user: Dict[str, Any] = Depends(require_role("freelancer")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db, require_freelancer_owner=True)
    proposal = await db.feature_proposals.find_one({"id": proposal_id, "project_id": project_id}, {"_id": 0})
    if not proposal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")

    if proposal["status"] not in ("draft", "modification_requested"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only draft or modification-requested proposals can be submitted (current: '{proposal['status']}').",
        )

    now = utc_now_iso()
    await db.feature_proposals.update_one(
        {"id": proposal_id},
        {"$set": {"status": "pending_approval", "updated_at": now}},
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
        summary=f"Submitted proposal '{proposal['title']}' to client for approval",
        metadata={"proposal_id": proposal_id},
    )

    client_uid = await resolve_client_user_id(db, project)
    await create_notification(
        db,
        user_id=client_uid,
        project_id=project_id,
        notif_type="new_proposal",
        title=f"Proposal Ready for Review: {proposal['title']}",
        message=f"{current_user['name']} submitted '{proposal['title']}' (+{currency}{proposal['estimated_cost']:,.0f}, +{proposal['estimated_days']} days) on {project['name']}.",
        link=f"/projects/{project_id}/portal",
    )

    updated = await db.feature_proposals.find_one({"id": proposal_id}, {"_id": 0})
    return _enrich_proposal(project, updated)


@router.post("/api/projects/{project_id}/proposals/{proposal_id}/decide", response_model=ProposalOut)
async def decide_proposal(
    project_id: str,
    proposal_id: str,
    payload: ProposalDecisionRequest,
    current_user: Dict[str, Any] = Depends(require_role("client")),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db)
    proposal = await db.feature_proposals.find_one({"id": proposal_id, "project_id": project_id}, {"_id": 0})
    if not proposal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")

    if proposal["status"] != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only pending proposals can be decided (current status: '{proposal['status']}').",
        )

    comments = payload.comments.strip()
    if payload.decision == "modification_requested" and not comments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide comments explaining the requested modifications.",
        )

    now = utc_now_iso()

    if payload.decision == "approved":
        if project.get("initial_scope_status") != "approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please confirm the Initial Project Scope (Version 1) before approving additional feature proposals.",
            )
        # Atomically claim pending_approval -> approved to prevent duplicate budget/version updates
        claimed = await db.feature_proposals.find_one_and_update(
            {"id": proposal_id, "project_id": project_id, "status": "pending_approval"},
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
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This proposal has already been decided and cannot be approved twice.",
            )
        await apply_approved_proposal_to_scope(
            db,
            project=project,
            proposal=claimed,
            client_user=current_user,
            comments=comments,
        )
    elif payload.decision == "rejected":
        await db.feature_proposals.update_one(
            {"id": proposal_id},
            {
                "$set": {
                    "status": "rejected",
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
            action="client_rejected",
            summary=f"Rejected proposal '{proposal['title']}' (official scope unchanged)",
            metadata={"proposal_id": proposal_id, "comments": comments},
        )
        await create_notification(
            db,
            user_id=project["freelancer_id"],
            project_id=project_id,
            notif_type="proposal_rejected",
            title=f"Proposal Rejected: {proposal['title']}",
            message=f"{current_user['name']} rejected '{proposal['title']}' on {project['name']}. Official scope remains unchanged.",
            link=f"/projects/{project_id}/proposals",
        )
    else:
        await db.feature_proposals.update_one(
            {"id": proposal_id},
            {
                "$set": {
                    "status": "modification_requested",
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
            action="modification_requested",
            summary=f"Requested modifications on '{proposal['title']}': {comments}",
            metadata={"proposal_id": proposal_id, "comments": comments},
        )
        await create_notification(
            db,
            user_id=project["freelancer_id"],
            project_id=project_id,
            notif_type="modification_requested",
            title=f"Modification Requested: {proposal['title']}",
            message=f"{current_user['name']} requested changes on '{proposal['title']}': {comments}",
            link=f"/projects/{project_id}/proposals",
        )

    # Sync linked scope_changes record (if proposal originated from ScopeChangeDetectionEngine)
    await db.scope_changes.update_many(
        {"project_id": project_id, "proposal_id": proposal_id},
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

    updated_project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    await db.scope_approvals.insert_one(
        {
            "id": new_id(),
            "project_id": project_id,
            "approval_type": "scope_change_proposal",
            "scope_change_id": proposal.get("scope_change_id"),
            "proposal_id": proposal_id,
            "decision": payload.decision,
            "decided_by_id": current_user["id"],
            "decided_by_name": current_user["name"],
            "comments": comments,
            "version_number": updated_project.get("current_version") if payload.decision == "approved" else None,
            "created_at": now,
        }
    )
    await memory_service.append_memory(
        db,
        project_id=project_id,
        entry_type="scope_decision",
        actor_role="client",
        actor_name=current_user["name"],
        content=f"Client {payload.decision} proposal '{proposal['title']}'.",
        structured_data={"proposal_id": proposal_id, "decision": payload.decision},
    )
    updated_proposal = await db.feature_proposals.find_one({"id": proposal_id}, {"_id": 0})
    return _enrich_proposal(updated_project, updated_proposal)


@router.get("/api/projects/{project_id}/proposals/{proposal_id}/impact", response_model=ScopeImpactAnalysis)
async def get_proposal_impact(
    project_id: str,
    proposal_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db)
    proposal = await db.feature_proposals.find_one({"id": proposal_id, "project_id": project_id}, {"_id": 0})
    if not proposal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal not found.")
    if current_user["role"] == "client" and proposal["status"] == "draft":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Draft proposals are not visible to clients.")
    return calculate_scope_impact(project, proposal)
