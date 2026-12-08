from typing import Any, Dict
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorDatabase
from .database import get_db
from .services.auth_service import decode_access_token, normalize_role

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Dict[str, Any]:
    """Resolve authenticated user from Bearer JWT token and load authoritative DB role."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload.")

    user = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0, "hashed_password": 0})
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found.")
    if user.get("is_deleted") is True or user.get("is_active") is False:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account inactive.")

    user["role"] = normalize_role(user.get("role"))
    if user["role"] not in ("freelancer", "client"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authentication error: invalid user role.")
    return user


def require_role(required_role: str):
    """Role-based access guard dependency with normalized role comparison."""
    expected = normalize_role(required_role)

    async def _guard(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        actual = normalize_role(user.get("role"))
        if actual != expected:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires the '{expected}' role (authenticated as '{actual}').",
            )
        return user

    return _guard


async def get_authorized_project(
    project_id: str,
    user: Dict[str, Any],
    db: AsyncIOMotorDatabase,
    require_freelancer_owner: bool = False,
) -> Dict[str, Any]:
    """Fetch a project and enforce strict freelancer/client ownership authorization."""
    project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    role = normalize_role(user.get("role"))
    if role == "freelancer":
        if project.get("freelancer_id") != user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned freelancer for this project can perform this action.",
            )
    elif role == "client":
        if require_freelancer_owner:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned project freelancer can perform this action.",
            )
        user_email = (user.get("email") or "").strip().lower()
        client_email = (project.get("client_email") or "").strip().lower()
        if project.get("client_id") != user["id"] and client_email != user_email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This project has not been shared with your client account.",
            )
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role.")

    return project
