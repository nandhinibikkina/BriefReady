from typing import Literal, Optional
from pydantic import BaseModel, Field

DeliverableSource = Literal["initial_brief", "manual", "approved_proposal"]
DeliverableStatus = Literal["pending", "in_progress", "completed"]


class DeliverableCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: str = Field(default="", max_length=1000)
    category: str = Field(default="Core", max_length=80)
    status: DeliverableStatus = "pending"


class DeliverableUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=300)
    description: Optional[str] = Field(default=None, max_length=1000)
    category: Optional[str] = Field(default=None, max_length=80)
    status: Optional[DeliverableStatus] = None
    is_completed: Optional[bool] = None


class DeliverableOut(BaseModel):
    id: str
    project_id: str
    title: str
    description: str
    category: str
    status: DeliverableStatus = "pending"
    is_completed: bool
    source: DeliverableSource
    proposal_id: Optional[str] = None
    version_added: int
    created_at: str
    updated_at: str
