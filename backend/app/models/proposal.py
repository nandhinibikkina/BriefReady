from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ProposalStatus = Literal[
    "draft",
    "pending_approval",
    "approved",
    "rejected",
    "modification_requested",
]


class FeatureWorkBreakdown(BaseModel):
    frontend_hours: float = Field(default=0.0, ge=0.0, le=500.0)
    backend_hours: float = Field(default=0.0, ge=0.0, le=500.0)
    database_hours: float = Field(default=0.0, ge=0.0, le=500.0)
    integration_hours: float = Field(default=0.0, ge=0.0, le=500.0)
    testing_hours: float = Field(default=0.0, ge=0.0, le=500.0)


class FeatureAnalyzeRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=3, max_length=4000)
    reason: str = Field(default="", max_length=2000)
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    daily_working_hours: Optional[float] = Field(default=None, ge=1.0, le=16.0)
    save_rate_to_profile: bool = False
    use_live_llm: bool = True


class ProposalDeliverableItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: str = Field(default="", max_length=1000)


class FeatureAnalyzeResponse(BaseModel):
    ai_mode: str
    ai_model: str
    work_breakdown: FeatureWorkBreakdown
    estimated_development_hours: float
    hourly_rate: Optional[float] = None
    hourly_rate_configured: bool = False
    daily_working_hours: float
    additional_feature_cost: float
    additional_working_days: float
    estimated_days: int
    required_tasks: List[str] = Field(default_factory=list)
    suggested_deliverables: List[ProposalDeliverableItem] = Field(default_factory=list)
    ai_estimation_explanation: str
    currency: str = "₹"
    original_project_budget: float = 0.0
    current_project_budget: float = 0.0
    estimated_updated_budget: float = 0.0


class ProposalCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=5, max_length=4000)
    reason: str = Field(..., min_length=3, max_length=2000)
    client_benefits: str = Field(..., min_length=3, max_length=2000)
    estimated_days: Optional[int] = Field(default=None, ge=0, le=365)
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    work_breakdown: Optional[FeatureWorkBreakdown] = None
    estimated_development_hours: Optional[float] = Field(default=None, ge=0.0, le=2000.0)
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    daily_working_hours: Optional[float] = Field(default=None, ge=1.0, le=16.0)
    ai_estimation_explanation: str = Field(default="", max_length=2000)
    auto_calculate_from_hours: bool = False
    additional_deliverables: List[ProposalDeliverableItem] = Field(default_factory=list)
    supporting_notes: str = Field(default="", max_length=2000)
    submit_immediately: bool = False
    ai_suggestion_origin: bool = False


class ProposalUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    reason: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    client_benefits: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    estimated_days: Optional[int] = Field(default=None, ge=0, le=365)
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    work_breakdown: Optional[FeatureWorkBreakdown] = None
    estimated_development_hours: Optional[float] = Field(default=None, ge=0.0, le=2000.0)
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    daily_working_hours: Optional[float] = Field(default=None, ge=1.0, le=16.0)
    ai_estimation_explanation: Optional[str] = Field(default=None, max_length=2000)
    auto_calculate_from_hours: bool = False
    additional_deliverables: Optional[List[ProposalDeliverableItem]] = None
    supporting_notes: Optional[str] = Field(default=None, max_length=2000)


class ProposalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected", "modification_requested"]
    comments: str = Field(default="", max_length=2000)


class ScopeImpactAnalysis(BaseModel):
    is_estimate: bool = True
    estimate_label: str = "ESTIMATE — Official scope, budget, and deadline do not change until client approval."
    currency: str
    original_project_budget: float = 0.0
    current_budget: float
    additional_cost: float
    estimated_updated_budget: float
    budget_increase_percent: float
    estimated_development_hours: float = 0.0
    hourly_rate: Optional[float] = None
    daily_working_hours: float = 6.0
    additional_working_days: float = 0.0
    work_breakdown: Optional[FeatureWorkBreakdown] = None
    ai_estimation_explanation: str = ""
    current_duration_days: int
    additional_days: int
    estimated_updated_duration_days: int
    current_deadline: str
    estimated_updated_deadline: str
    additional_deliverables_count: int
    additional_deliverables: List[ProposalDeliverableItem] = Field(default_factory=list)
    overall_impact_level: Literal["Low", "Medium", "High"]
    impact_summary: str


class ProposalOut(BaseModel):
    id: str
    project_id: str
    project_name: str = ""
    title: str
    description: str
    reason: str
    client_benefits: str
    estimated_days: int
    estimated_cost: float
    work_breakdown: Optional[FeatureWorkBreakdown] = None
    estimated_development_hours: float = 0.0
    hourly_rate: Optional[float] = None
    daily_working_hours: float = 6.0
    additional_working_days: float = 0.0
    ai_estimation_explanation: str = ""
    original_project_budget: float = 0.0
    updated_project_budget: Optional[float] = None
    additional_deliverables: List[ProposalDeliverableItem]
    supporting_notes: str
    status: ProposalStatus
    proposed_by_id: str
    proposed_by_name: str
    decided_by_id: Optional[str] = None
    decided_by_name: Optional[str] = None
    decided_at: Optional[str] = None
    client_comments: str = ""
    ai_suggestion_origin: bool = False
    impact_analysis: Optional[ScopeImpactAnalysis] = None
    created_at: str
    updated_at: str
