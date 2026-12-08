from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ScopeSnapshot(BaseModel):
    confirmed_requirements: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    approved_features: List[str] = Field(default_factory=list)
    budget: float = 0.0
    duration_days: int = 0
    deadline: str = ""


class ScopeVersionOut(BaseModel):
    id: str
    project_id: str
    version_number: int
    version_label: str
    change_type: Literal["initial_brief", "feature_approved"]
    feature_name: str
    proposal_id: Optional[str] = None
    freelancer_name: str
    client_name: str
    decision_date: str
    budget_before: float
    budget_after: float
    deadline_before: str
    deadline_after: str
    duration_days_before: int
    duration_days_after: int
    previous_scope: Dict[str, Any]
    updated_scope: Dict[str, Any]
    comments: str = ""
    created_at: str
