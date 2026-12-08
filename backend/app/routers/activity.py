from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..database import get_db
from ..dependencies import get_authorized_project, get_current_user
from ..models.activity_log import ActivityLogOut

router = APIRouter(prefix="/api/activity", tags=["Approval Audit Trail"])


@router.get("", response_model=List[ActivityLogOut])
async def list_global_activity(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if current_user["role"] == "freelancer":
        proj_query: Dict[str, Any] = {"freelancer_id": current_user["id"]}
    else:
        email = current_user["email"].lower()
        proj_query = {"$or": [{"client_id": current_user["id"]}, {"client_email": email}]}

    projects = await db.projects.find(proj_query, {"id": 1}).to_list(length=500)
    project_ids = [p["id"] for p in projects]
    if not project_ids:
        return []

    return (
        await db.activity_logs.find({"project_id": {"$in": project_ids}}, {"_id": 0})
        .sort("created_at", -1)
        .limit(200)
        .to_list(length=200)
    )


@router.get("/projects/{project_id}", response_model=List[ActivityLogOut])
async def list_project_activity(
    project_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    return (
        await db.activity_logs.find({"project_id": project_id}, {"_id": 0})
        .sort("created_at", -1)
        .limit(200)
        .to_list(length=200)
    )
