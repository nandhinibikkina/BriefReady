from typing import Literal
from pydantic import BaseModel

NotificationType = Literal[
    "new_project_request",
    "request_accepted",
    "request_rejected",
    "clarification_asked",
    "clarification_answered",
    "initial_scope_shared",
    "initial_scope_approved",
    "initial_scope_revision_requested",
    "new_proposal",
    "proposal_approved",
    "proposal_rejected",
    "modification_requested",
    "scope_updated",
]


class NotificationOut(BaseModel):
    id: str
    user_id: str
    project_id: str
    type: NotificationType
    title: str
    message: str
    link: str
    is_read: bool
    created_at: str
