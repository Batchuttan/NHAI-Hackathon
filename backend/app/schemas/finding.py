from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EvidenceOut(BaseModel):
    id: str
    finding_id: str
    document_id: Optional[str] = None
    document_name: str
    role: str
    chapter_section: Optional[str] = None
    page_number: Optional[int] = None
    table_number: Optional[str] = None
    drawing_reference: Optional[str] = None
    extracted_text: str
    extracted_value: str
    highlight_term: Optional[str] = None
    source_location: str

    model_config = {"from_attributes": True}


class ReviewActionOut(BaseModel):
    id: str
    finding_id: str
    reviewer_name: str
    action_type: str
    previous_status: str
    new_status: str
    comment: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FindingOut(BaseModel):
    id: str
    finding_code: str
    project_id: str
    validation_run_id: Optional[str] = None
    rule_code: Optional[str] = None
    severity: str
    category: str
    title: str
    description: str
    source_document_id: Optional[str] = None
    source_document_name: str
    source_page: Optional[int] = None
    source_value: str
    related_document_id: Optional[str] = None
    related_document_name: Optional[str] = None
    related_page: Optional[int] = None
    related_value: Optional[str] = None
    difference_summary: Optional[str] = None
    why_inconsistent: str
    applicable_requirement: str
    reference_citation_json: Optional[Dict[str, Any]] = None
    suggested_action: str
    ai_explanation: Optional[str] = None
    confidence: float
    status: str
    ai_notice: str
    created_at: datetime
    updated_at: datetime
    evidences: List[EvidenceOut] = Field(default_factory=list)
    review_actions: List[ReviewActionOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class FindingReviewRequest(BaseModel):
    action_type: str = Field(..., pattern="^(mark_reviewed|accept|reject|resolve|comment)$")
    reviewer_name: str = Field(default="NHAI Domain Reviewer", max_length=255)
    comment: Optional[str] = None
