from typing import Any, Dict, List, Optional, Tuple

from app.engines.completeness_engine import run_completeness_checks
from app.engines.consistency_engine import run_consistency_checks
from app.engines.quantity_engine import run_quantity_and_cost_checks
from app.engines.rules_engine import get_rule_config_map
from app.engines.technical_validation_engine import run_technical_parameter_checks
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.validation import ValidationRule

VALIDATION_MODULES = [
    "Technical Schedule Validation",
    "Cross-Document Consistency",
    "Completeness Check",
    "Quantity/BOQ Check",
    "Technical Parameter Validation",
    "Drawing/Report Consistency",
    "Cost Estimate Consistency",
]


def compare_project_documents(
    docs: List[Document],
    entities: List[ExtractedEntity],
    module_name: str = "Full Validation",
    rules: Optional[List[ValidationRule]] = None,
    all_project_docs: Optional[List[Document]] = None,
) -> Dict[str, Any]:
    """
    Execute deterministic cross-document comparison and return combined findings + module breakdown.
    Never treats failed or incomplete extractions as passed checks.
    """
    rule_map = get_rule_config_map(rules or [])
    valid_docs = [d for d in docs if d.processing_status == "completed" and d.extracted_text_status != "failed"]

    all_findings: List[Dict[str, Any]] = []
    agg = {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 0}

    # Surface explicit warnings for failed or OCR-unavailable documents instead of silently passing them
    for d in (all_project_docs or docs):
        if d.processing_status == "failed" or d.extracted_text_status == "failed":
            agg["total"] += 1
            agg["failed"] += 1
            all_findings.append({
                "rule_code": "RULE-CMP-004",
                "severity": "MAJOR",
                "category": "Missing information",
                "title": f"Extraction failed for {d.original_filename} — validation incomplete",
                "description": (
                    f"Document {d.original_filename} failed text/table extraction ({d.processing_error or 'unknown error'}) "
                    f"and could not be included in automated cross-document comparisons."
                ),
                "source_document_id": d.id,
                "source_document_name": d.original_filename,
                "source_page": 1,
                "source_value": "Extraction Failed",
                "related_document_id": None,
                "related_document_name": None,
                "related_page": None,
                "related_value": "Expected extracted content",
                "difference_summary": "Extraction failed",
                "why_inconsistent": "Failed extractions cannot be counted as compliant or validated.",
                "suggested_action": f"Inspect {d.original_filename} (ensure it is uncorrupted and unlocked) and retry processing.",
                "confidence": 0.99,
                "evidences": [{
                    "document_id": d.id,
                    "document_name": d.original_filename,
                    "role": "primary",
                    "chapter_section": "Processing Status",
                    "page_number": 1,
                    "table_number": None,
                    "drawing_reference": None,
                    "extracted_text": d.processing_error or "Processing failed",
                    "extracted_value": "Failed",
                    "highlight_term": "Failed",
                    "source_location": "Document Ingestion Pipeline",
                }],
            })
        elif d.extracted_text_status in {"ocr_unavailable", "partial"}:
            agg["total"] += 1
            agg["warnings"] += 1
            all_findings.append({
                "rule_code": "RULE-CMP-004",
                "severity": "ADVISORY",
                "category": "Missing information",
                "title": f"OCR unavailable for scanned pages in {d.original_filename}",
                "description": (
                    f"Document {d.original_filename} contains image-only/scanned pages where Tesseract OCR was unavailable. "
                    f"Manual engineering verification is required for unextracted pages."
                ),
                "source_document_id": d.id,
                "source_document_name": d.original_filename,
                "source_page": 1,
                "source_value": d.extracted_text_status,
                "related_document_id": None,
                "related_document_name": None,
                "related_page": None,
                "related_value": "OCR text required",
                "difference_summary": "OCR unavailable",
                "why_inconsistent": "Image-only pages without OCR text are excluded from automated numerical comparisons.",
                "suggested_action": f"Install Tesseract OCR or review scanned pages of {d.original_filename} manually.",
                "confidence": 0.95,
                "evidences": [{
                    "document_id": d.id,
                    "document_name": d.original_filename,
                    "role": "primary",
                    "chapter_section": "OCR Diagnostics",
                    "page_number": 1,
                    "table_number": None,
                    "drawing_reference": None,
                    "extracted_text": f"extracted_text_status={d.extracted_text_status}; images={d.images_detected}",
                    "extracted_value": d.extracted_text_status,
                    "highlight_term": d.extracted_text_status,
                    "source_location": "OCR Pipeline",
                }],
            })

    engine_results = [
        run_consistency_checks(valid_docs, entities, module_name, rule_map=rule_map),
        run_quantity_and_cost_checks(valid_docs, entities, module_name, rule_map=rule_map),
        run_completeness_checks(valid_docs, entities, module_name, rule_map=rule_map),
        run_technical_parameter_checks(valid_docs, entities, module_name, rule_map=rule_map),
    ]

    for f_list, stats in engine_results:
        all_findings.extend(f_list)
        for k in agg:
            agg[k] += stats.get(k, 0)

    deduped: List[Dict[str, Any]] = []
    seen = set()
    for f in all_findings:
        # Canonicalize symmetric pair keys so A vs B isn't duplicated as B vs A
        pair_docs = tuple(sorted([f["source_document_name"], f.get("related_document_name") or ""]))
        pair_vals = tuple(sorted([f.get("source_value", ""), f.get("related_value") or ""]))
        key = (f.get("rule_code"), f["category"], pair_docs, pair_vals, f["title"][:35])
        if key not in seen:
            seen.add(key)
            deduped.append(f)

    breakdown: List[Dict[str, Any]] = []
    module_list = VALIDATION_MODULES if module_name == "Full Validation" else [module_name]
    for mod in module_list:
        _, mod_stats = _run_single_module_stats(mod, valid_docs, entities, rule_map)
        if mod_stats["total"] == 0:
            status = "not_applicable"
            mod_stats["na"] = 1
        elif mod_stats["failed"] > 0:
            status = "issues_detected"
        elif mod_stats["warnings"] > 0:
            status = "warnings"
        else:
            status = "passed"

        breakdown.append({
            "module_name": mod,
            "status": status,
            "total_checks": mod_stats["total"],
            "passed": mod_stats["passed"],
            "warnings": mod_stats["warnings"],
            "failed": mod_stats["failed"],
            "not_applicable": mod_stats["na"],
        })

    return {
        "findings": deduped,
        "stats": agg,
        "category_breakdown": breakdown,
    }


def _run_single_module_stats(
    mod: str,
    docs: List[Document],
    entities: List[ExtractedEntity],
    rule_map: Dict[str, ValidationRule],
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    if mod in {"Technical Schedule Validation", "Cross-Document Consistency", "Drawing/Report Consistency"}:
        return run_consistency_checks(docs, entities, mod, rule_map=rule_map)
    if mod in {"Quantity/BOQ Check", "Cost Estimate Consistency"}:
        return run_quantity_and_cost_checks(docs, entities, mod, rule_map=rule_map)
    if mod == "Completeness Check":
        return run_completeness_checks(docs, entities, mod, rule_map=rule_map)
    if mod == "Technical Parameter Validation":
        return run_technical_parameter_checks(docs, entities, mod, rule_map=rule_map)
    return [], {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 1}
