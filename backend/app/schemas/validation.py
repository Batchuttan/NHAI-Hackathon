from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ValidationRequest(BaseModel):
    module_name: str = Field(default="Full Validation")
    async_mode: bool = Field(default=False)


class ValidationCategorySummary(BaseModel):
    module_name: str
    status: str
    total_checks: int
    passed: int
    warnings: int
    failed: int
    not_applicable: int


class ValidationRunOut(BaseModel):
    id: str
    project_id: str
    module_name: str
    status: str
    total_checks: int
    passed_checks: int
    warning_checks: int
    failed_checks: int
    na_checks: int
    duration_ms: int
    category_breakdown: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class ValidationRuleOut(BaseModel):
    id: str
    rule_code: str
    category: str
    name: str
    description: str
    default_severity: str
    tolerance_value: float
    tolerance_unit: str
    reference_source: Optional[str] = None
    is_active: bool

    model_config = {"from_attributes": True}


class ValidationRuleUpdate(BaseModel):
    tolerance_value: Optional[float] = Field(default=None, ge=0.0)
    default_severity: Optional[str] = Field(default=None, pattern="^(CRITICAL|MAJOR|MINOR|ADVISORY)$")
    is_active: Optional[bool] = None
