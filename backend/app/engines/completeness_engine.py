from typing import Any, Dict, List, Optional, Tuple

from app.engines.consistency_engine import _evidence_item
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.validation import ValidationRule

EXPECTED_CORE_DOC_TYPES = [
    "DPR Report",
    "Technical Schedule",
    "BOQ",
    "Cost Estimate",
]

EXPECTED_TECH_PARAMETERS = [
    "design_speed",
    "carriageway_width",
    "design_cbr",
]


def run_completeness_checks(
    docs: List[Document],
    entities: List[ExtractedEntity],
    module_filter: str = "Full Validation",
    rule_map: Optional[Dict[str, ValidationRule]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Check document completeness, GAD requirement when structures exist,
    missing technical parameters, and missing/incomplete schedule fields.
    """
    doc_map = {d.id: d for d in docs}
    findings: List[Dict[str, Any]] = []
    stats = {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 0}
    rule_map = rule_map or {}
    cmp_rule = rule_map.get("RULE-CMP-004")
    if cmp_rule and not cmp_rule.is_active:
        return findings, stats

    if module_filter not in {"Full Validation", "Completeness Check", "Technical Schedule Validation"}:
        return findings, stats

    present_types = {d.doc_type for d in docs}
    anchor_doc = docs[0] if docs else None
    has_structures = any(e.entity_type == "structure_id" for e in entities if e.document_id in doc_map)

    if module_filter in {"Full Validation", "Completeness Check"} and anchor_doc:
        for req_type in EXPECTED_CORE_DOC_TYPES:
            stats["total"] += 1
            if req_type not in present_types:
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-CMP-004",
                    "severity": "ADVISORY" if req_type == "Cost Estimate" else "MINOR",
                    "category": "Missing information",
                    "title": f"Core DPR document category missing: {req_type}",
                    "description": (
                        f"No document classified as '{req_type}' is currently uploaded in this project. "
                        f"Cross-document validation coverage for {req_type} checks is incomplete."
                    ),
                    "source_document_id": anchor_doc.id,
                    "source_document_name": anchor_doc.original_filename,
                    "source_page": 1,
                    "source_value": "Not uploaded",
                    "related_document_id": None,
                    "related_document_name": None,
                    "related_page": None,
                    "related_value": f"Expected: {req_type}",
                    "difference_summary": f"Missing {req_type}",
                    "why_inconsistent": f"Full DPR appraisal normally requires {req_type} alongside the DPR submission.",
                    "suggested_action": f"Upload the {req_type} document or verify document classification in Document Workspace.",
                    "confidence": 0.95,
                    "evidences": [{
                        "document_id": anchor_doc.id,
                        "document_name": anchor_doc.original_filename,
                        "role": "primary",
                        "chapter_section": "Project Inventory",
                        "page_number": 1,
                        "table_number": None,
                        "drawing_reference": None,
                        "extracted_text": f"Uploaded document types in project: {', '.join(sorted(present_types))}",
                        "extracted_value": "Missing " + req_type,
                        "highlight_term": req_type,
                        "source_location": "Project Document Inventory",
                    }],
                })
            else:
                stats["passed"] += 1

        if has_structures:
            stats["total"] += 1
            if "GAD" not in present_types and "Drawing" not in present_types:
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-CMP-004",
                    "severity": "MINOR",
                    "category": "Missing information",
                    "title": "GAD / Engineering Drawing missing for scheduled structures",
                    "description": "Structures were extracted from DPR/Schedules, but no GAD or Drawing document is uploaded for dimensional cross-check.",
                    "source_document_id": anchor_doc.id,
                    "source_document_name": anchor_doc.original_filename,
                    "source_page": 1,
                    "source_value": "No GAD/Drawing uploaded",
                    "related_document_id": None,
                    "related_document_name": None,
                    "related_page": None,
                    "related_value": "Expected: GAD / Drawing",
                    "difference_summary": "Missing GAD",
                    "why_inconsistent": "Bridge and structure dimensions require GAD verification during DPR appraisal.",
                    "suggested_action": "Upload corresponding General Arrangement Drawings (GADs) in New DPR Review.",
                    "confidence": 0.91,
                    "evidences": [{
                        "document_id": anchor_doc.id,
                        "document_name": anchor_doc.original_filename,
                        "role": "primary",
                        "chapter_section": "Project Inventory",
                        "page_number": 1,
                        "table_number": None,
                        "drawing_reference": None,
                        "extracted_text": f"Structures present; uploaded categories: {', '.join(sorted(present_types))}",
                        "extracted_value": "Missing GAD",
                        "highlight_term": "GAD",
                        "source_location": "Project Document Inventory",
                    }],
                })
            else:
                stats["passed"] += 1

        # Check presence of core technical parameters when a DPR Report is present
        if "DPR Report" in present_types:
            found_params = {
                e.subject_key for e in entities if e.document_id in doc_map and e.entity_type == "technical_parameter"
            }
            dpr_doc = next((d for d in docs if d.doc_type == "DPR Report"), anchor_doc)
            for req_param in EXPECTED_TECH_PARAMETERS:
                stats["total"] += 1
                if req_param not in found_params:
                    label = req_param.replace("_", " ").title()
                    stats["warnings"] += 1
                    findings.append({
                        "rule_code": "RULE-CMP-004",
                        "severity": "ADVISORY",
                        "category": "Missing information",
                        "title": f"Technical parameter not detected: {label}",
                        "description": f"Essential highway design parameter '{label}' was not extracted from uploaded DPR documents.",
                        "source_document_id": dpr_doc.id,
                        "source_document_name": dpr_doc.original_filename,
                        "source_page": 1,
                        "source_value": "Not detected",
                        "related_document_id": None,
                        "related_document_name": None,
                        "related_page": None,
                        "related_value": f"Expected numeric {label}",
                        "difference_summary": f"Missing {label}",
                        "why_inconsistent": "Design basis chapters typically specify speed, carriageway width, and subgrade CBR explicitly.",
                        "suggested_action": f"Verify whether {label} is specified in the design basis chapter or scanned pages.",
                        "confidence": 0.84,
                        "evidences": [{
                            "document_id": dpr_doc.id,
                            "document_name": dpr_doc.original_filename,
                            "role": "primary",
                            "chapter_section": "Design Parameters",
                            "page_number": 1,
                            "table_number": None,
                            "drawing_reference": None,
                            "extracted_text": f"Extracted technical parameters: {', '.join(sorted(p for p in found_params if p)) or 'None'}",
                            "extracted_value": "Missing " + label,
                            "highlight_term": label,
                            "source_location": dpr_doc.original_filename,
                        }],
                    })
                else:
                    stats["passed"] += 1

    # Missing schedule fields detected during table parsing
    for ent in entities:
        if ent.document_id not in doc_map:
            continue
        if ent.entity_type == "missing_field":
            doc = doc_map[ent.document_id]
            stats["total"] += 1
            stats["failed"] += 1
            findings.append({
                "rule_code": "RULE-CMP-004",
                "severity": "MAJOR" if ent.attribute_name in {"length", "clearance", "chainage"} else "MINOR",
                "category": "Missing information",
                "title": f"Missing {ent.attribute_name or 'parameter'} for structure {ent.subject_key}",
                "description": (
                    f"Required attribute '{ent.attribute_name}' for structure {ent.subject_key} is blank or marked '{ent.raw_value}' "
                    f"in {doc.original_filename} (p.{ent.page_number}, {ent.table_ref or 'schedule'})."
                ),
                "source_document_id": doc.id,
                "source_document_name": doc.original_filename,
                "source_page": ent.page_number,
                "source_value": ent.raw_value,
                "related_document_id": None,
                "related_document_name": None,
                "related_page": None,
                "related_value": f"Expected {ent.attribute_name}",
                "difference_summary": "Missing required field",
                "why_inconsistent": "Technical schedules require explicit dimensional, chainage, and drawing parameters for appraisal.",
                "suggested_action": f"Obtain the verified {ent.attribute_name} for {ent.subject_key} from structural drawings/GAD and populate the schedule.",
                "confidence": ent.confidence,
                "evidences": [_evidence_item(doc, ent, "primary")],
            })

    return findings, stats
