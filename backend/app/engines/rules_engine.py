from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from app.models.validation import ValidationRule

DEFAULT_VALIDATION_RULES = [
    {
        "rule_code": "RULE-SCH-001",
        "category": "Technical Schedule Validation",
        "name": "Structure Chainage Consistency",
        "description": "Same structure ID must not have conflicting chainages across DPR Report, Technical Schedules, and Drawings beyond configurable tolerance.",
        "default_severity": "MAJOR",
        "tolerance_value": 10.0,
        "tolerance_unit": "m",
        "reference_source": "Configured Cross-Document Consistency Rule (Project Appraisal)",
    },
    {
        "rule_code": "RULE-DRG-002",
        "category": "Drawing/Report Consistency",
        "name": "Structure Dimension & Span Consistency",
        "description": "Bridge/structure length, width, span arrangement, and vertical clearance must match across DPR Report, Technical Schedules, and GADs/Drawings.",
        "default_severity": "MAJOR",
        "tolerance_value": 0.1,
        "tolerance_unit": "m",
        "reference_source": "Configured Cross-Document Consistency Rule (Project Appraisal)",
    },
    {
        "rule_code": "RULE-BOQ-003",
        "category": "Quantity/BOQ Check",
        "name": "BOQ vs Cost Estimate Quantity Alignment",
        "description": "Quantities for matching BOQ items must align between BOQ schedules and Cost Estimates within tolerance.",
        "default_severity": "MAJOR",
        "tolerance_value": 1.0,
        "tolerance_unit": "%",
        "reference_source": "Configured Financial & Quantity Reconciliation Rule",
    },
    {
        "rule_code": "RULE-CMP-004",
        "category": "Completeness Check",
        "name": "Required Schedule Fields & Submission Completeness",
        "description": "Core DPR volumes and Technical Schedule fields (structure ID, chainage, span/length, width, drawing ref) must be complete.",
        "default_severity": "MINOR",
        "tolerance_value": 0.0,
        "tolerance_unit": "",
        "reference_source": "Configured Submission Completeness Rule",
    },
    {
        "rule_code": "RULE-TEC-005",
        "category": "Technical Parameter Validation",
        "name": "Design Parameter Cross-Document & Reference Check",
        "description": "Geometric and pavement design parameters (design speed, carriageway width, vertical clearance, CBR, crust thickness) must be consistent across volumes and checked against uploaded authorized references.",
        "default_severity": "MAJOR",
        "tolerance_value": 0.05,
        "tolerance_unit": "unit",
        "reference_source": "Authorized Reference Library (when uploaded) / Expert Verification",
    },
    {
        "rule_code": "RULE-CST-006",
        "category": "Cost Estimate Consistency",
        "name": "Cost Item, Rate & Grand Total Reconciliation",
        "description": "Corresponding item rates, amounts, subtotals, and grand totals between BOQ and Cost Estimate abstracts must reconcile without unexplained variance.",
        "default_severity": "MAJOR",
        "tolerance_value": 1.0,
        "tolerance_unit": "%",
        "reference_source": "Configured Cost Reconciliation Rule",
    },
    {
        "rule_code": "RULE-CON-007",
        "category": "Cross-Document Consistency",
        "name": "Intra-Document Duplicate / Conflicting Entry & Survey Alignment",
        "description": "A single Technical Schedule must not list duplicate/conflicting structure entries, and DPR parameters must align with Survey/Investigation reports.",
        "default_severity": "MAJOR",
        "tolerance_value": 5.0,
        "tolerance_unit": "m",
        "reference_source": "Configured Schedule & Investigation Integrity Rule",
    },
]


def ensure_default_rules(db: Session) -> List[ValidationRule]:
    existing = {r.rule_code: r for r in db.query(ValidationRule).all()}
    created = False
    for rule_def in DEFAULT_VALIDATION_RULES:
        if rule_def["rule_code"] not in existing:
            db.add(ValidationRule(**rule_def))
            created = True
    if created:
        db.commit()
    return db.query(ValidationRule).order_by(ValidationRule.rule_code).all()


def get_rule_config_map(rules: List[ValidationRule]) -> Dict[str, ValidationRule]:
    return {r.rule_code: r for r in rules}


def classify_chainage_severity(diff_meters: float) -> Tuple[str, str]:
    if diff_meters >= 500:
        return "CRITICAL", "Chainage discrepancy >= 500 m may materially alter alignment, land acquisition, and structure siting."
    if diff_meters >= 25:
        return "MAJOR", "Significant chainage mismatch (> 25 m) requires schedule and DPR reconciliation."
    return "MINOR", "Minor chainage offset detected across documents."


def classify_dimension_severity(diff_meters: float, attr: str) -> Tuple[str, str]:
    if attr == "clearance" and diff_meters >= 0.3:
        return "CRITICAL", "Vertical clearance mismatch >= 0.3 m can affect highway safety and clearance compliance."
    if diff_meters >= 2.0:
        return "MAJOR", "Material structural dimension discrepancy (>= 2.0 m) impacts structural design and cost."
    return "MINOR", "Limited dimension variation detected across documents."


def classify_quantity_severity(pct_diff: float) -> Tuple[str, str]:
    if pct_diff >= 20.0:
        return "CRITICAL", "Quantity/cost variance >= 20% materially affects project cost estimate and tender BOQ."
    if pct_diff >= 3.0:
        return "MAJOR", "Quantity/cost variance >= 3% requires reconciliation between BOQ and Cost Estimate."
    return "MINOR", "Small quantity/cost difference detected."
