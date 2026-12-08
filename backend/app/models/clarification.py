from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ClarificationStatus = Literal[
    "pending",
    "needs_freelancer_clarification",
    "answered",
    "applied_to_brief",
]


class ClarificationThreadMessage(BaseModel):
    sender_role: Literal["freelancer", "client"]
    sender_name: str
    message: str
    created_at: str


class ClarificationQuestionInput(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    context: str = Field(default="", max_length=1000)


class ClarificationBatchCreate(BaseModel):
    questions: List[ClarificationQuestionInput] = Field(..., min_length=1)


class ClarificationAnswerRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=5000)


class ClarificationFollowUpRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=3000)


class ClarificationApplyRequest(BaseModel):
    clarified_requirement: str = Field(..., min_length=2, max_length=2000)


class ClarificationOut(BaseModel):
    id: str
    project_id: str
    project_name: str = ""
    question: str
    context: str = ""
    answer: str = ""
    client_clarification_request: str = ""
    thread: List[ClarificationThreadMessage] = Field(default_factory=list)
    status: ClarificationStatus
    asked_by_id: str
    asked_by_name: str
    answered_by_id: Optional[str] = None
    answered_by_name: Optional[str] = None
    answered_at: Optional[str] = None
    applied_at: Optional[str] = None
    created_at: str
    updated_at: str
