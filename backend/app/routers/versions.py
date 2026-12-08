from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user
from ..models.scope_version import ScopeVersionOut

router = APIRouter(prefix="/api/projects/{project_id}/versions", tags=["Scope Versions & Comparison"])


@router.get("", response_model=List[ScopeVersionOut])
async def list_scope_versions(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    return await db.scope_versions.find({"project_id": project_id}, {"_id": 0}).sort("version_number", 1).to_list(length=200)


@router.get("/comparison")
async def get_original_vs_updated_comparison(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Compare immutable original brief baseline (v1.0) against current official project scope."""
    project = await get_authorized_project(project_id, current_user, db)
    brief_doc = await db.project_briefs.find_one({"project_id": project_id}, {"_id": 0})
    deliverables = await db.deliverables.find({"project_id": project_id}, {"_id": 0}).sort("created_at", 1).to_list(length=500)
    approved_proposals = await db.feature_proposals.find(
        {"project_id": project_id, "status": "approved"}, {"_id": 0}
    ).sort("decided_at", 1).to_list(length=200)
    rejected_proposals = await db.feature_proposals.find(
        {"project_id": project_id, "status": "rejected"}, {"_id": 0}
    ).sort("decided_at", 1).to_list(length=200)

    if not brief_doc:
        return {
            "has_brief": False,
            "project": project,
            "original": None,
            "current": None,
            "diff": None,
        }

    orig = brief_doc.get("original_snapshot") or brief_doc.get("current_brief", {})
    curr = brief_doc.get("current_brief", {})

    orig_reqs = list(orig.get("confirmed_requirements", []))
    curr_reqs = list(curr.get("confirmed_requirements", []))

    orig_req_set = set(orig_reqs)
    curr_req_set = set(curr_reqs)

    added_reqs = [r for r in curr_reqs if r not in orig_req_set]
    removed_reqs = [r for r in orig_reqs if r not in curr_req_set]
    unchanged_reqs = [r for r in curr_reqs if r in orig_req_set]

    orig_deliverable_titles = [d.get("title", "") for d in orig.get("deliverables_checklist", [])]
    curr_deliverable_titles = [d["title"] for d in deliverables] if deliverables else [
        d.get("title", "") for d in curr.get("deliverables_checklist", [])
    ]

    orig_deliv_set = set(orig_deliverable_titles)
    new_deliverables = [d for d in deliverables if d.get("source") == "approved_proposal" or d["title"] not in orig_deliv_set]

    orig_budget = float(project.get("original_budget", project.get("budget", 0)))
    curr_budget = float(project.get("budget", 0))
    orig_days = int(project.get("original_duration_days", project.get("duration_days", 0)))
    curr_days = int(project.get("duration_days", 0))

    return {
        "has_brief": True,
        "project_id": project_id,
        "project_name": project["name"],
        "currency": project.get("currency", "₹"),
        "current_version": project.get("current_version", 1),
        "original": {
            "confirmed_requirements": orig_reqs,
            "deliverables": orig_deliverable_titles,
            "budget": orig_budget,
            "duration_days": orig_days,
            "deadline": project.get("original_deadline", project.get("deadline", "")),
        },
        "current": {
            "confirmed_requirements": curr_reqs,
            "deliverables": curr_deliverable_titles,
            "approved_features": curr.get("approved_features", []),
            "budget": curr_budget,
            "duration_days": curr_days,
            "deadline": project.get("deadline", ""),
        },
        "diff": {
            "unchanged_requirements": unchanged_reqs,
            "added_requirements": added_reqs,
            "removed_or_modified_requirements": removed_reqs,
            "newly_added_features": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "estimated_cost": p["estimated_cost"],
                    "estimated_days": p["estimated_days"],
                    "proposed_by_name": p.get("proposed_by_name", ""),
                    "decided_by_name": p.get("decided_by_name", ""),
                    "decided_at": p.get("decided_at"),
                    "client_comments": p.get("client_comments", ""),
                }
                for p in approved_proposals
            ],
            "rejected_proposals": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "estimated_cost": p["estimated_cost"],
                    "estimated_days": p["estimated_days"],
                    "proposed_by_name": p.get("proposed_by_name", ""),
                    "decided_by_name": p.get("decided_by_name", ""),
                    "decided_at": p.get("decided_at"),
                    "client_comments": p.get("client_comments", ""),
                }
                for p in rejected_proposals
            ],
            "new_deliverables": new_deliverables,
            "budget_delta": round(curr_budget - orig_budget, 2),
            "duration_days_delta": curr_days - orig_days,
        },
    }


@router.get("/compare")
async def compare_two_versions(
    project_id: str,
    from_version: int = Query(..., ge=1),
    to_version: int = Query(..., ge=1),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    project = await get_authorized_project(project_id, current_user, db)
    v_from = await db.scope_versions.find_one({"project_id": project_id, "version_number": from_version}, {"_id": 0})
    v_to = await db.scope_versions.find_one({"project_id": project_id, "version_number": to_version}, {"_id": 0})
    if not v_from or not v_to:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requested version(s) not found.")

    s_from = v_from["updated_scope"]
    s_to = v_to["updated_scope"]

    reqs_from = set(s_from.get("confirmed_requirements", []))
    reqs_to = set(s_to.get("confirmed_requirements", []))
    delivs_from = set(s_from.get("deliverables", []))
    delivs_to = set(s_to.get("deliverables", []))

    return {
        "currency": project.get("currency", "₹"),
        "from_version": v_from,
        "to_version": v_to,
        "diff": {
            "added_requirements": [r for r in s_to.get("confirmed_requirements", []) if r not in reqs_from],
            "removed_requirements": [r for r in s_from.get("confirmed_requirements", []) if r not in reqs_to],
            "added_deliverables": [d for d in s_to.get("deliverables", []) if d not in delivs_from],
            "removed_deliverables": [d for d in s_from.get("deliverables", []) if d not in delivs_to],
            "budget_delta": round(float(s_to.get("budget", 0)) - float(s_from.get("budget", 0)), 2),
            "duration_days_delta": int(s_to.get("duration_days", 0)) - int(s_from.get("duration_days", 0)),
        },
    }
