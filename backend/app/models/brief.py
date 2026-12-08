from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class BriefDeliverableItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: str = Field(default="", max_length=1000)
    category: str = Field(default="Core", max_length=80)


class BriefMetadataExtracted(BaseModel):
    target_platform: str = "Not specified"
    mentioned_budget: str = "Not specified"
    mentioned_timeline: str = "Not specified"
    client_goal_summary: str = "Not specified"


class BudgetTimelineSummary(BaseModel):
    budget: str = "Not specified"
    currency: str = "₹"
    deadline: str = "Not specified"
    duration_days: Optional[int] = None
    notes: str = ""


class BriefContent(BaseModel):
    # Phase 6 structured brief sections (all optional/defaulted for backwards compatibility)
    project_overview: str = ""
    project_objectives: List[str] = Field(default_factory=list)
    pending_requirements: List[str] = Field(default_factory=list)
    functional_scope: List[str] = Field(default_factory=list)
    technical_scope: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    budget_and_timeline: BudgetTimelineSummary = Field(default_factory=BudgetTimelineSummary)
    unresolved_questions: List[str] = Field(default_factory=list)

    # Core BriefReady 7-section fields
    confirmed_requirements: List[str] = Field(default_factory=list)
    unclear_requirements: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    original_client_quotes: List[str] = Field(default_factory=list)
    deliverables_checklist: List[BriefDeliverableItem] = Field(default_factory=list)
    questions_for_client: List[str] = Field(default_factory=list)
    suggested_assumptions: List[str] = Field(default_factory=list)
    extracted_metadata: BriefMetadataExtracted = Field(default_factory=BriefMetadataExtracted)
    approved_features: List[str] = Field(default_factory=list)


class GenerateBriefRequest(BaseModel):
    raw_client_request: str = Field(..., min_length=10, max_length=15000)


class SaveBriefRequest(BaseModel):
    raw_client_request: str = Field(..., min_length=1, max_length=15000)
    ai_mode: Literal["live_llm", "rule_based", "manual"] = "rule_based"
    ai_model: str = "briefready-nlp-v1"
    brief: BriefContent


class GenerateBriefResponse(BaseModel):
    ai_mode: Literal["live_llm", "rule_based"]
    ai_model: str
    ai_notice: str
    raw_client_request: str
    brief: BriefContent


class ProjectBriefOut(BaseModel):
    id: str
    project_id: str
    raw_client_request: str
    ai_mode: str
    ai_model: str
    original_snapshot: Optional[BriefContent] = None
    current_brief: BriefContent
    created_by: str
    created_at: str
    updated_at: str


class InitialScopeDecisionRequest(BaseModel):
    decision: Literal["approved", "revision_requested"]
    comments: str = Field(default="", max_length=2000)


class AISuggestionItem(BaseModel):
    title: str
    category: str
    purpose: str
    expected_benefit: str
    estimated_days: int
    estimated_cost: float
    suggested_deliverables: List[BriefDeliverableItem] = Field(default_factory=list)


class AISuggestionsResponse(BaseModel):
    ai_mode: Literal["live_llm", "rule_based"]
    ai_model: str
    ai_notice: str
    suggestions: List[AISuggestionItem]
