from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


DOCUMENT_CATEGORIES = [
    "DPR Report",
    "Technical Schedule",
    "Drawing",
    "GAD",
    "BOQ",
    "Cost Estimate",
    "Survey Data",
    "Investigation Report",
    "Other",
]


class DocumentOut(BaseModel):
    id: str
    project_id: str
    filename: str
    original_filename: str
    file_ext: str
    file_size_bytes: int
    doc_type: str
    auto_classified_type: Optional[str] = None
    classification_confidence: float
    processing_status: str
    processing_progress: int
    processing_error: Optional[str] = None
    processing_time_ms: Optional[int] = None
    page_count: int
    extracted_text_status: str
    tables_detected: int
    images_detected: int
    ocr_pages_count: int
    last_processed_at: Optional[datetime] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentClassifyUpdate(BaseModel):
    doc_type: str


class DocumentPageOut(BaseModel):
    id: str
    document_id: str
    page_number: int
    section_title: Optional[str] = None
    text_content: str
    extraction_method: str
    ocr_confidence: Optional[float] = None
    tables_json: List[Any] = Field(default_factory=list)
    images_count: int

    model_config = {"from_attributes": True}


class ExtractedEntityOut(BaseModel):
    id: str
    project_id: str
    document_id: str
    page_number: int
    section: Optional[str] = None
    table_ref: Optional[str] = None
    drawing_ref: Optional[str] = None
    entity_type: str
    subject_key: Optional[str] = None
    attribute_name: Optional[str] = None
    raw_value: str
    normalized_value: Optional[float] = None
    unit: Optional[str] = None
    snippet: str
    confidence: float

    model_config = {"from_attributes": True}


class DocumentStatusOut(BaseModel):
    id: str
    processing_status: str
    processing_progress: int
    processing_error: Optional[str] = None
    page_count: int
    tables_detected: int
    images_detected: int
    extracted_text_status: str
    last_processed_at: Optional[datetime] = None
