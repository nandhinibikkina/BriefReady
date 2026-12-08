from typing import List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field

ProjectStatus = Literal[
    "brief_pending",
    "scope_review",
    "planning",
    "active",
    "on_hold",
    "completed",
    "archived",
]

InitialScopeStatus = Literal[
    "not_shared",
    "pending_client_approval",
    "revision_requested",
    "approved",
]


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    client_name: str = Field(..., min_length=2, max_length=120)
    client_email: EmailStr
    description: str = Field(default="", max_length=4000)
    required_skills: List[str] = Field(default_factory=list)
    currency: str = Field(default="₹", max_length=8)
    budget: float = Field(..., ge=0)
    duration_days: int = Field(default=20, ge=1, le=3650)
    deadline: Optional[str] = None
    status: ProjectStatus = "brief_pending"


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=4000)
    currency: Optional[str] = Field(default=None, max_length=8)
    budget: Optional[float] = Field(default=None, ge=0)
    duration_days: Optional[int] = Field(default=None, ge=1, le=3650)
    deadline: Optional[str] = None
    status: Optional[ProjectStatus] = None


class ProjectOut(BaseModel):
    id: str
    request_id: Optional[str] = None
    name: str
    client_name: str
    client_email: EmailStr
    client_id: Optional[str] = None
    freelancer_id: str
    freelancer_name: str
    description: str
    required_skills: List[str] = Field(default_factory=list)
    currency: str
    original_budget: float
    budget: float
    original_duration_days: int
    duration_days: int
    original_deadline: str
    deadline: str
    status: ProjectStatus
    initial_scope_status: InitialScopeStatus = "not_shared"
    initial_scope_comments: str = ""
    initial_scope_approved_at: Optional[str] = None
    current_version: int
    has_brief: bool = False
    deliverables_total: int = 0
    deliverables_completed: int = 0
    pending_proposals_count: int = 0
    pending_clarifications_count: int = 0
    created_at: str
    updated_at: str
