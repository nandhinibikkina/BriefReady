from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


RequirementClassification = Literal[
    "Confirmed",
    "Unclear",
    "Missing",
    "Needs Client Confirmation",
]

RequirementCategory = Literal[
    "Objective",
    "Functional",
    "Non-Functional",
    "Technical",
    "Deliverable",
    "Technology",
    "Integration",
    "Constraint",
    "Budget",
    "Deadline",
]


class ExtractedRequirementItem(BaseModel):
    """Single extracted requirement classified with verbatim evidence."""

    id: str
    category: str = "Functional"
    statement: str = Field(..., min_length=1, max_length=2000)
    status: RequirementClassification = "Needs Client Confirmation"
    evidence: str = Field(default="Not explicitly stated in client input.", max_length=2000)
    rationale: str = Field(default="", max_length=1000)
    resolved_by_clarification_id: Optional[str] = None


class RequirementExtractionResult(BaseModel):
    """Structured output from Requirement Extraction Engine."""

    project_title: str = "Not specified"
    project_description: str = "Not specified"
    project_objectives: List[str] = Field(default_factory=list)
    functional_requirements: List[str] = Field(default_factory=list)
    non_functional_requirements: List[str] = Field(default_factory=list)
    technical_requirements: List[str] = Field(default_factory=list)
    expected_deliverables: List[str] = Field(default_factory=list)
    budget: str = "Not specified"
    deadline: str = "Not specified"
    required_technologies: List[str] = Field(default_factory=list)
    third_party_integrations: List[str] = Field(default_factory=list)
    project_constraints: List[str] = Field(default_factory=list)
    classified_requirements: List[ExtractedRequirementItem] = Field(default_factory=list)
    original_client_quotes: List[str] = Field(default_factory=list)
    unconfirmed_assumptions: List[str] = Field(default_factory=list)


class AmbiguityItem(BaseModel):
    """Identified ambiguity with explanation of why clarification is required."""

    id: str
    ambiguity_type: Literal[
        "vague_description",
        "incomplete_requirement",
        "conflicting_statement",
        "missing_technical_detail",
        "unclear_feature",
        "unspecified_deliverable",
        "missing_constraint",
    ] = "unclear_feature"
    excerpt: str = Field(..., min_length=1, max_length=1000)
    issue: str = Field(..., min_length=1, max_length=1500)
    why_clarification_needed: str = Field(..., min_length=1, max_length=1500)
    severity: Literal["low", "medium", "high"] = "medium"
    related_requirement: str = ""


class AmbiguityDetectionResult(BaseModel):
    """Structured output from Ambiguity Detection Engine."""

    ambiguities: List[AmbiguityItem] = Field(default_factory=list)
    summary: str = ""


class MissingInfoItem(BaseModel):
    """Missing project requirement or technical/operational detail."""

    id: str
    area: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=1500)
    why_important: str = Field(default="", max_length=1000)
    priority: Literal["low", "medium", "high"] = "medium"
    resolved: bool = False
    resolution_evidence: str = ""


class MissingInfoDetectionResult(BaseModel):
    """Structured output from Missing Information Detection Engine."""

    missing_items: List[MissingInfoItem] = Field(default_factory=list)
    resolved_items: List[MissingInfoItem] = Field(default_factory=list)


class GeneratedClarificationQuestion(BaseModel):
    """Targeted clarification question linked to an unclear or missing item."""

    question: str = Field(..., min_length=3, max_length=2000)
    context: str = Field(default="", max_length=1000)
    target_area: str = Field(default="General", max_length=120)
    priority: Literal["low", "medium", "high"] = "medium"


class ClarificationGenerationResult(BaseModel):
    """Structured output from Clarification Question Generator."""

    questions: List[GeneratedClarificationQuestion] = Field(default_factory=list)
    skipped_already_confirmed: List[str] = Field(default_factory=list)


class AnalyzeRequirementsRequest(BaseModel):
    raw_client_request: Optional[str] = Field(default=None, max_length=15000)
    include_memory: bool = True


class ReanalyzeWithAnswersRequest(BaseModel):
    update_brief: bool = True


class ProjectRequirementsOut(BaseModel):
    """Full persisted requirement analysis record for a project."""

    id: str
    project_id: str
    raw_client_request: str
    ai_mode: str
    ai_model: str
    ai_notice: str = ""
    extraction: RequirementExtractionResult
    ambiguity_detection: AmbiguityDetectionResult
    missing_info_detection: MissingInfoDetectionResult
    generated_questions: List[GeneratedClarificationQuestion] = Field(default_factory=list)
    answers_incorporated_count: int = 0
    created_by: str
    created_at: str
    updated_at: str


class ScopeChangeAnalyzeRequest(BaseModel):
    requested_change: str = Field(..., min_length=5, max_length=8000)
    requester_notes: str = Field(default="", max_length=2000)


class ScopeChangeFeatureAssessment(BaseModel):
    feature_name: str
    inclusion_status: Literal["already_included", "partially_included", "new_out_of_scope"]
    explanation: str
    affected_deliverables: List[str] = Field(default_factory=list)


class ScopeChangeComparison(BaseModel):
    original_approved_scope: List[str] = Field(default_factory=list)
    newly_requested_features: List[str] = Field(default_factory=list)
    additional_work: List[str] = Field(default_factory=list)
    estimated_time_impact: str = ""
    estimated_cost_impact: str = ""


class ScopeChangeProposalDraft(BaseModel):
    title: str
    description: str
    reason: str
    client_benefits: str
    estimated_days: int = Field(default=0, ge=0, le=365)
    estimated_cost: float = Field(default=0.0, ge=0)
    additional_deliverables: List[Dict[str, str]] = Field(default_factory=list)
    supporting_notes: str = ""


class ScopeChangeAnalysisResult(BaseModel):
    """Validated AI output for Scope Analysis & Scope Change Detection Engines."""

    is_scope_change: bool = True
    summary: str
    feature_assessments: List[ScopeChangeFeatureAssessment] = Field(default_factory=list)
    already_included_items: List[str] = Field(default_factory=list)
    new_requirements: List[str] = Field(default_factory=list)
    affected_deliverables: List[str] = Field(default_factory=list)
    time_impact_explanation: str = ""
    cost_impact_explanation: str = ""
    estimated_additional_days: int = Field(default=0, ge=0, le=365)
    estimated_additional_cost: float = Field(default=0.0, ge=0)
    comparison: ScopeChangeComparison
    proposed_scope_change: ScopeChangeProposalDraft
    ai_can_approve: Literal[False] = False
    requires_client_approval: Literal[True] = True


class ScopeChangeSubmitProposalRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    reason: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    client_benefits: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    estimated_days: Optional[int] = Field(default=None, ge=0, le=365)
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    additional_deliverables: Optional[List[Dict[str, str]]] = None
    supporting_notes: Optional[str] = None


class ScopeChangeDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected", "modification_requested"]
    comments: str = Field(default="", max_length=2000)


class ScopeChangeOut(BaseModel):
    id: str
    project_id: str
    project_name: str = ""
    requested_change: str
    requester_id: str
    requester_name: str
    requester_role: str
    ai_mode: str
    ai_model: str
    ai_notice: str = ""
    analysis: ScopeChangeAnalysisResult
    status: Literal[
        "analyzed",
        "pending_client_approval",
        "approved",
        "rejected",
        "modification_requested",
    ] = "analyzed"
    proposal_id: Optional[str] = None
    decided_by_id: Optional[str] = None
    decided_by_name: Optional[str] = None
    decided_at: Optional[str] = None
    client_comments: str = ""
    created_at: str
    updated_at: str


class ScopeApprovalOut(BaseModel):
    id: str
    project_id: str
    approval_type: Literal["initial_scope", "scope_change_proposal"]
    scope_change_id: Optional[str] = None
    proposal_id: Optional[str] = None
    decision: Literal["approved", "rejected", "modification_requested", "revision_requested"]
    decided_by_id: str
    decided_by_name: str
    comments: str = ""
    version_number: Optional[int] = None
    created_at: str


class LLMAnalysisHistoryOut(BaseModel):
    id: str
    project_id: str
    analysis_type: str
    ai_mode: str
    ai_model: str
    prompt_version: str = "v1"
    validation_status: Literal["valid", "repaired", "fallback"] = "valid"
    input_summary: str = ""
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    triggered_by_id: str
    triggered_by_role: str
    created_at: str


class ProjectConversationHistoryOut(BaseModel):
    id: str
    project_id: str
    entry_type: str
    actor_role: str
    actor_name: str
    content: str
    structured_data: Dict[str, Any] = Field(default_factory=dict)
    created_at: str
