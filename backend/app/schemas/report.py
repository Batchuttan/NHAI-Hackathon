from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReportOut(BaseModel):
    id: str
    project_id: str
    title: str
    generated_by: str
    summary_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = {"from_attributes": True}


class ReferenceDocumentOut(BaseModel):
    id: str
    title: str
    issuing_organization: str
    document_code: str
    version_date: str
    filename: str
    page_count: int
    is_authorized: bool
    chunks_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ReferenceChunkOut(BaseModel):
    id: str
    reference_document_id: str
    section: str
    clause_id: Optional[str] = None
    page_number: int
    content: str

    model_config = {"from_attributes": True}


class ReferenceSearchResult(BaseModel):
    reference_title: str
    document_code: str
    issuing_organization: str
    section: str
    clause_id: Optional[str] = None
    page_number: int
    excerpt: str
    score: float


class DashboardAnalyticsOut(BaseModel):
    total_projects: int
    total_documents: int
    documents_processed: int
    documents_requiring_review: int
    total_pages_processed: int
    total_findings: int
    critical_findings: int
    major_findings: int
    minor_findings: int
    advisory_findings: int
    findings_by_severity: List[Dict[str, Any]]
    findings_by_category: List[Dict[str, Any]]
    documents_status_chart: List[Dict[str, Any]]
    validation_status_chart: List[Dict[str, Any]]
    evaluation_metrics: Dict[str, Any]
