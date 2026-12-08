from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_current_user
from ..services.auth_service import normalize_role

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _project_access_query(user: Dict[str, Any]) -> Dict[str, Any]:
    if normalize_role(user.get("role")) == "freelancer":
        return {"freelancer_id": user["id"]}
    email = user["email"].strip().lower()
    return {"$or": [{"client_id": user["id"]}, {"client_email": email}]}


@router.get("/stats")
async def get_dashboard_stats(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Return live MongoDB-computed statistics, requests, projects, charts, and activity."""
    query = _project_access_query(current_user)
    projects = await db.projects.find(query, {"_id": 0}).sort("updated_at", -1).to_list(length=500)
    project_ids = [p["id"] for p in projects]

    # Project Request stats
    req_query = (
        {"client_id": current_user["id"]}
        if current_user["role"] == "client"
        else {"freelancer_id": current_user["id"]}
    )
    requests_list = await db.project_requests.find(req_query, {"_id": 0, "attachments.data_base64": 0}).sort("created_at", -1).to_list(length=300)
    proj_budget_map = {p["id"]: p for p in projects}
    for r in requests_list:
        linked = proj_budget_map.get(r.get("project_id"))
        if linked:
            r["current_project_budget"] = linked.get("budget")
            r["current_project_deadline"] = linked.get("deadline")
    pending_requests = sum(1 for r in requests_list if r.get("status") == "pending")
    accepted_requests = sum(1 for r in requests_list if r.get("status") == "accepted")
    rejected_requests = sum(1 for r in requests_list if r.get("status") == "rejected")

    total_projects = len(projects)
    active_projects = sum(
        1 for p in projects if p.get("status") in ("active", "brief_pending", "scope_review", "planning")
    )
    completed_projects = sum(1 for p in projects if p.get("status") == "completed")
    brief_pending_projects = sum(1 for p in projects if p.get("status") == "brief_pending")
    scope_review_projects = sum(1 for p in projects if p.get("status") == "scope_review")
    in_dev_projects = sum(1 for p in projects if p.get("status") == "active")
    archived_projects = sum(1 for p in projects if p.get("status") == "archived")
    pending_initial_scope = sum(
        1 for p in projects if p.get("initial_scope_status") == "pending_client_approval"
    )

    proposal_query: Dict[str, Any] = {"project_id": {"$in": project_ids}} if project_ids else {"project_id": "__none__"}
    if current_user["role"] == "client":
        proposal_query["status"] = {"$ne": "draft"}

    proposals = await db.feature_proposals.find(proposal_query, {"_id": 0}).to_list(length=1000)

    pending_approvals = sum(1 for pr in proposals if pr.get("status") == "pending_approval")
    approved_proposals = sum(1 for pr in proposals if pr.get("status") == "approved")
    rejected_proposals = sum(1 for pr in proposals if pr.get("status") == "rejected")
    modification_requested = sum(1 for pr in proposals if pr.get("status") == "modification_requested")
    draft_proposals = sum(1 for pr in proposals if pr.get("status") == "draft")

    pending_clarifications = (
        await db.clarifications.count_documents({"project_id": {"$in": project_ids}, "status": "pending"})
        if project_ids
        else 0
    )

    project_status_chart = [
        {"name": "Brief Prep", "count": brief_pending_projects},
        {"name": "Scope Review", "count": scope_review_projects},
        {"name": "In Development", "count": in_dev_projects},
        {"name": "Completed", "count": completed_projects},
        {"name": "Archived", "count": archived_projects},
    ]

    proposal_status_chart = [
        {"name": "Pending", "count": pending_approvals},
        {"name": "Approved", "count": approved_proposals},
        {"name": "Rejected", "count": rejected_proposals},
        {"name": "Mod Req", "count": modification_requested},
    ]
    if current_user["role"] == "freelancer":
        proposal_status_chart.insert(0, {"name": "Draft", "count": draft_proposals})

    recent_activities = (
        await db.activity_logs.find({"project_id": {"$in": project_ids}}, {"_id": 0})
        .sort("created_at", -1)
        .limit(10)
        .to_list(length=10)
        if project_ids
        else []
    )

    unread_notifications = await db.notifications.count_documents(
        {"user_id": current_user["id"], "is_read": False}
    )

    recent_notifications = (
        await db.notifications.find({"user_id": current_user["id"]}, {"_id": 0})
        .sort("created_at", -1)
        .limit(5)
        .to_list(length=5)
    )

    recent_projects: List[Dict[str, Any]] = []
    for p in projects[:5]:
        pid = p["id"]
        has_brief = await db.project_briefs.count_documents({"project_id": pid}) > 0
        deliv_total = await db.deliverables.count_documents({"project_id": pid})
        deliv_done = await db.deliverables.count_documents({"project_id": pid, "is_completed": True})
        pend_props = await db.feature_proposals.count_documents({"project_id": pid, "status": "pending_approval"})
        pend_clar = await db.clarifications.count_documents({"project_id": pid, "status": "pending"})
        recent_projects.append(
            {
                **p,
                "initial_scope_status": p.get("initial_scope_status", "not_shared"),
                "has_brief": has_brief,
                "deliverables_total": deliv_total,
                "deliverables_completed": deliv_done,
                "pending_proposals_count": pend_props,
                "pending_clarifications_count": pend_clar,
            }
        )

    return {
        "kpis": {
            "total_projects": total_projects,
            "active_projects": active_projects,
            "completed_projects": completed_projects,
            "pending_requests": pending_requests,
            "accepted_requests": accepted_requests,
            "rejected_requests": rejected_requests,
            "pending_clarifications": pending_clarifications,
            "pending_initial_scope": pending_initial_scope,
            "pending_approvals": pending_approvals,
            "approved_proposals": approved_proposals,
            "rejected_proposals": rejected_proposals,
            "modification_requested": modification_requested,
            "unread_notifications": unread_notifications,
        },
        "charts": {
            "project_status": project_status_chart,
            "proposal_status": proposal_status_chart,
        },
        "recent_requests": requests_list[:5],
        "recent_projects": recent_projects,
        "recent_activities": recent_activities,
        "recent_notifications": recent_notifications,
    }
