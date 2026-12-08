from typing import List, Literal, Optional
from pydantic import BaseModel, Field

RequestStatus = Literal["pending", "accepted", "rejected"]


class AttachmentInput(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(default="application/octet-stream", max_length=120)
    size_bytes: int = Field(default=0, ge=0, le=5_000_000)
    data_base64: str = Field(default="", max_length=7_000_000)


class AttachmentMeta(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int


class ProjectRequestCreate(BaseModel):
    freelancer_id: str = Field(..., min_length=1)
    project_title: str = Field(..., min_length=2, max_length=180)
    project_description: str = Field(..., min_length=10, max_length=5000)
    detailed_requirements: str = Field(..., min_length=5, max_length=12000)
    required_skills: List[str] = Field(default_factory=list)
    expected_deliverables: List[str] = Field(default_factory=list)
    currency: str = Field(default="₹", max_length=8)
    budget: float = Field(..., ge=0)
    expected_deadline: str = Field(..., min_length=8, max_length=32)
    attachments: List[AttachmentInput] = Field(default_factory=list)


class ProjectRequestReject(BaseModel):
    rejection_reason: str = Field(default="", max_length=1000)


class ProjectRequestOut(BaseModel):
    id: str
    client_id: str
    client_name: str
    client_email: str
    client_company: str = ""
    freelancer_id: str
    freelancer_name: str
    freelancer_email: str
    project_title: str
    project_description: str
    detailed_requirements: str
    required_skills: List[str] = Field(default_factory=list)
    expected_deliverables: List[str] = Field(default_factory=list)
    currency: str
    budget: float
    expected_deadline: str
    duration_days: int
    attachments: List[AttachmentMeta] = Field(default_factory=list)
    status: RequestStatus
    rejection_reason: str = ""
    project_id: Optional[str] = None
    current_project_budget: Optional[float] = None
    current_project_deadline: Optional[str] = None
    created_at: str
    updated_at: str
