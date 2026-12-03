from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from app.engines.consistency_engine import _evidence_item
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.validation import ValidationRule


def run_technical_parameter_checks(
    docs: List[Document],
    entities: List[ExtractedEntity],
    module_filter: str = "Full Validation",
    rule_map: Optional[Dict[str, ValidationRule]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Validate technical & geometric design parameters across documents.
    Strict safety: never fabricates IRC/MoRTH clauses; attaches ReferenceDocument citations
    only when matched from uploaded authorized reference material.
    """
    doc_map = {d.id: d for d in docs}
    findings: List[Dict[str, Any]] = []
    stats = {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 0}
    rule_map = rule_map or {}
    tec_rule = rule_map.get("RULE-TEC-005")
    if tec_rule and not tec_rule.is_active:
        return findings, stats
    tol = tec_rule.tolerance_value if tec_rule else 0.05

    if module_filter not in {"Full Validation", "Technical Parameter Validation", "Cross-Document Consistency"}:
        return findings, stats

    params_by_name: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    for ent in entities:
        if ent.document_id not in doc_map:
            continue
        if ent.entity_type == "technical_parameter" and ent.subject_key and ent.normalized_value is not None:
            params_by_name[ent.subject_key].append(ent)

    for param_name, ent_list in sorted(params_by_name.items()):
        if len(ent_list) < 2:
            if len(ent_list) == 1:
                stats["total"] += 1
                stats["passed"] += 1
            continue

        seen_doc_vals: Dict[Tuple[str, str], ExtractedEntity] = {}
        for e in ent_list:
            seen_doc_vals.setdefault((e.document_id, e.raw_value), e)
        unique_ents = list(seen_doc_vals.values())

        for i in range(len(unique_ents)):
            for j in range(i + 1, len(unique_ents)):
                ent_a, ent_b = unique_ents[i], unique_ents[j]
                if ent_a.document_id == ent_b.document_id:
                    continue
                doc_a = doc_map.get(ent_a.document_id)
                doc_b = doc_map.get(ent_b.document_id)
                if not doc_a or not doc_b:
                    continue
                stats["total"] += 1
                diff = abs((ent_a.normalized_value or 0.0) - (ent_b.normalized_value or 0.0))
                if diff > tol:
                    stats["failed"] += 1
                    label = param_name.replace("_", " ").title()
                    findings.append({
                        "rule_code": "RULE-TEC-005",
                        "severity": "CRITICAL" if param_name in {"design_speed", "vertical_clearance"} else "MAJOR",
                        "category": "Technical parameter issue",
                        "title": f"Inconsistent {label} across documents ({ent_a.raw_value} vs {ent_b.raw_value})",
                        "description": (
                            f"Technical design parameter '{label}' differs between {doc_a.original_filename} "
                            f"(p.{ent_a.page_number}: {ent_a.raw_value}) and {doc_b.original_filename} "
                            f"(p.{ent_b.page_number}: {ent_b.raw_value})."
                        ),
                        "source_document_id": doc_a.id,
                        "source_document_name": doc_a.original_filename,
                        "source_page": ent_a.page_number,
                        "source_value": ent_a.raw_value,
                        "related_document_id": doc_b.id,
                        "related_document_name": doc_b.original_filename,
                        "related_page": ent_b.page_number,
                        "related_value": ent_b.raw_value,
                        "difference_summary": f"{diff:.2f} {ent_a.unit or ''}".strip(),
                        "why_inconsistent": f"Conflicting {label} values across DPR volumes indicate unaligned design assumptions.",
                        "suggested_action": (
                            f"Verify the governing {label} against approved design basis / applicable technical standards "
                            f"and harmonize all DPR chapters and schedules."
                        ),
                        "confidence": round(min(ent_a.confidence, ent_b.confidence), 2),
                        "evidences": [
                            _evidence_item(doc_a, ent_a, "primary"),
                            _evidence_item(doc_b, ent_b, "comparison"),
                        ],
                    })
                else:
                    stats["passed"] += 1

    return findings, stats
