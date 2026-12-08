from typing import Any, Dict, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from .auth_service import new_id, utc_now_iso


async def record_activity(
    db: AsyncIOMotorDatabase,
    *,
    project_id: str,
    project_name: str,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    action: str,
    summary: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Persist an immutable entry in the approval & scope audit trail."""
    doc = {
        "id": new_id(),
        "project_id": project_id,
        "project_name": project_name,
        "actor_id": actor_id,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "action": action,
        "summary": summary,
        "metadata": metadata or {},
        "created_at": utc_now_iso(),
    }
    await db.activity_logs.insert_one(doc)
    doc.pop("_id", None)
    return doc


async def create_notification(
    db: AsyncIOMotorDatabase,
    *,
    user_id: Optional[str],
    project_id: str,
    notif_type: str,
    title: str,
    message: str,
    link: str,
) -> Optional[Dict[str, Any]]:
    """Create an in-app notification for a target user if user_id is known."""
    if not user_id:
        return None
    doc = {
        "id": new_id(),
        "user_id": user_id,
        "project_id": project_id,
        "type": notif_type,
        "title": title,
        "message": message,
        "link": link,
        "is_read": False,
        "created_at": utc_now_iso(),
    }
    await db.notifications.insert_one(doc)
    doc.pop("_id", None)
    return doc


async def resolve_client_user_id(db: AsyncIOMotorDatabase, project: Dict[str, Any]) -> Optional[str]:
    """Find client's user ID by stored client_id or matching email."""
    if project.get("client_id"):
        return project["client_id"]
    client_email = (project.get("client_email") or "").strip().lower()
    if not client_email:
        return None
    user = await db.users.find_one({"email": client_email, "role": "client"})
    if user:
        await db.projects.update_one({"id": project["id"]}, {"$set": {"client_id": user["id"]}})
        return user["id"]
    return None
