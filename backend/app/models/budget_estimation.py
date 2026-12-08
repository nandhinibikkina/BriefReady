from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

ComplexityLevel = Literal["Simple", "Medium", "Complex"]
PricingModel = Literal["hourly", "fixed", "milestone"]
ClientBudgetStatus = Literal[
    "Budget is sufficient.",
    "Budget may be insufficient.",
    "Budget is higher than the estimated requirement.",
    "Budget cannot be evaluated because information is missing.",
]


class BudgetEstimationRequest(BaseModel):
    """Configurable estimation assumptions supplied when generating or recalculating a budget estimate."""

    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    pricing_model: PricingModel = "fixed"
    daily_working_hours: float = Field(default=6.0, ge=1.0, le=12.0)
    contingency_percent: float = Field(default=15.0, ge=0.0, le=50.0)
    urgency_multiplier: Optional[float] = Field(default=None, ge=1.0, le=2.5)
    additional_revision_rounds: int = Field(default=2, ge=0, le=20)
    maintenance_months: int = Field(default=0, ge=0, le=36)
    include_live_llm_enhancement: bool = True


class FeatureEffortItem(BaseModel):
    """Per-feature or cross-cutting module development effort breakdown (deduplicated)."""

    id: str
    feature_name: str
    module: str
    source: Literal[
        "confirmed_requirement",
        "deliverable",
        "clarified_answer",
        "approved_proposal",
        "project_architecture",
    ] = "confirmed_requirement"
    complexity: ComplexityLevel = "Medium"
    technologies: List[str] = Field(default_factory=list)
    ui_ux_hours: float = Field(default=0.0, ge=0.0)
    frontend_hours: float = Field(default=0.0, ge=0.0)
    backend_hours: float = Field(default=0.0, ge=0.0)
    database_hours: float = Field(default=0.0, ge=0.0)
    integration_hours: float = Field(default=0.0, ge=0.0)
    testing_hours: float = Field(default=0.0, ge=0.0)
    deployment_hours: float = Field(default=0.0, ge=0.0)
    total_hours: float = Field(default=0.0, ge=0.0)
    deduplication_note: str = ""


class PotentialAdditionalCostItem(BaseModel):
    """Cost exposure from an unresolved missing or unclear requirement (kept separate from confirmed scope)."""

    area: str
    reason: str
    min_hours: float = 0.0
    max_hours: float = 0.0
    min_cost: float = 0.0
    max_cost: float = 0.0


class BudgetParameterAnalysis(BaseModel):
    """Explicit assessment across all 16 estimation parameters."""

    project_type_and_domain: str
    project_complexity: ComplexityLevel
    complexity_score: int
    complexity_rationale: str
    confirmed_features_count: int
    deliverables_count: int
    deliverables_complexity_summary: str
    frontend_effort_hours: float
    backend_effort_hours: float
    database_integration_hours: float
    ui_ux_complexity: Literal["Low", "Medium", "High"]
    ui_ux_effort_hours: float
    third_party_and_payment_integrations: List[str] = Field(default_factory=list)
    authentication_and_security_requirements: List[str] = Field(default_factory=list)
    testing_qa_debugging_hours: float
    deployment_and_hosting_hours: float
    deployment_notes: str = ""
    estimated_development_hours: float
    freelancer_experience_years: int
    freelancer_experience_level: str
    expected_deadline: str
    client_duration_days: int
    urgency_level: Literal["Normal", "Tight", "Critical"]
    revisions_and_maintenance_summary: str


class HourlyRateAssumption(BaseModel):
    rate: float
    currency: str
    pricing_model: PricingModel
    is_editable_assumption: bool = True
    rate_source_label: str
    experience_tier: str
    disclaimer: str


class CostBreakdown(BaseModel):
    base_development_cost: float
    frontend_development_cost: float
    backend_development_cost: float
    database_and_integration_cost: float
    ui_ux_design_cost: float
    testing_and_deployment_cost: float
    additional_costs: float
    additional_costs_items: List[Dict[str, Any]] = Field(default_factory=list)
    contingency_percent: float
    contingency_cost: float
    estimated_min_budget: float
    estimated_max_budget: float
    recommended_budget: float
    formula_summary: str


class ClientBudgetComparison(BaseModel):
    client_budget: Optional[float] = None
    currency: str = "₹"
    status: ClientBudgetStatus
    difference_amount: Optional[float] = None
    difference_percent: Optional[float] = None
    explanation: str


class TimelineMilestone(BaseModel):
    phase: str
    title: str
    working_days: float
    dependencies: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)


class TimelineEstimate(BaseModel):
    estimated_working_days: int
    daily_working_hours: float
    development_days: float
    testing_and_qa_days: float
    revision_buffer_days: float
    client_deadline: str = "Not specified"
    client_duration_days: Optional[int] = None
    is_deadline_realistic: bool = True
    additional_days_needed: int = 0
    milestones: List[TimelineMilestone] = Field(default_factory=list)
    explanation: str


class EstimationChangeSummary(BaseModel):
    previous_estimation_id: Optional[str] = None
    previous_recommended_budget: Optional[float] = None
    recommended_budget_delta: float = 0.0
    hours_delta: float = 0.0
    working_days_delta: int = 0
    confirmed_features_delta: int = 0
    changes: List[str] = Field(default_factory=list)


class BudgetEstimationOut(BaseModel):
    id: str
    project_id: str
    project_name: str
    currency: str = "₹"
    ai_mode: str
    ai_model: str
    ai_notice: str = ""
    estimation_config: BudgetEstimationRequest
    hourly_rate_assumption: HourlyRateAssumption
    parameter_analysis: BudgetParameterAnalysis
    effort_breakdown: List[FeatureEffortItem] = Field(default_factory=list)
    deduplicated_overlaps: List[str] = Field(default_factory=list)
    excluded_unapproved_proposals_count: int = 0
    cost_breakdown: CostBreakdown
    client_budget_comparison: ClientBudgetComparison
    timeline_estimate: TimelineEstimate
    missing_or_unclear_items: List[str] = Field(default_factory=list)
    unconfirmed_assumptions: List[str] = Field(default_factory=list)
    potential_additional_costs: List[PotentialAdditionalCostItem] = Field(default_factory=list)
    calculation_explanation: str
    change_from_previous: Optional[EstimationChangeSummary] = None
    triggered_by_id: str
    triggered_by_name: str
    created_at: str
