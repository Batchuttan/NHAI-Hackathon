from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    highway_number: str = Field(default="NH-44", max_length=64)
    state: str = Field(default="", max_length=128)
    project_section: str = Field(default="", max_length=255)
    length_km: Optional[float] = Field(default=None, ge=0)
    review_date: Optional[str] = None
    reviewer_team: str = Field(default="NHAI Technical Appraisal Team", max_length=255)
    description: str = Field(default="")
    is_synthetic_demo: bool = False


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    highway_number: Optional[str] = None
    state: Optional[str] = None
    project_section: Optional[str] = None
    length_km: Optional[float] = Field(default=None, ge=0)
    review_date: Optional[str] = None
    reviewer_team: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class ProjectCounts(BaseModel):
    total_documents: int = 0
    processed_documents: int = 0
    total_pages: int = 0
    total_findings: int = 0
    critical_findings: int = 0
    major_findings: int = 0
    minor_findings: int = 0
    advisory_findings: int = 0
    pending_review_findings: int = 0


class ProjectOut(BaseModel):
    id: str
    name: str
    highway_number: str
    state: str
    project_section: str
    length_km: Optional[float] = None
    review_date: Optional[str] = None
    reviewer_team: str
    description: str
    status: str
    is_synthetic_demo: bool
    created_at: datetime
    updated_at: datetime
    counts: ProjectCounts = Field(default_factory=ProjectCounts)

    model_config = {"from_attributes": True}
