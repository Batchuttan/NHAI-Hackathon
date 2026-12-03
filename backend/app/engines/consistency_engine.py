from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from app.engines.rules_engine import (
    classify_chainage_severity,
    classify_dimension_severity,
)
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.validation import ValidationRule


def _evidence_item(doc: Document, ent: ExtractedEntity, role: str) -> Dict[str, Any]:
    loc_parts = [f"Page {ent.page_number}"]
    if ent.section:
        loc_parts.append(ent.section)
    if ent.table_ref:
        loc_parts.append(ent.table_ref)
    if ent.drawing_ref:
        loc_parts.append(f"Drawing {ent.drawing_ref}")
    meta = ent.metadata_json or {}
    text_prefix = "[Experimental — Requires Manual Engineering Verification] " if meta.get("experimental") else ""
    return {
        "document_id": doc.id,
        "document_name": doc.original_filename,
        "role": role,
        "chapter_section": ent.section,
        "page_number": ent.page_number,
        "table_number": ent.table_ref,
        "drawing_reference": ent.drawing_ref,
        "extracted_text": text_prefix + (ent.snippet or ent.raw_value),
        "extracted_value": ent.raw_value,
        "highlight_term": ent.raw_value,
        "source_location": " | ".join(loc_parts),
    }


def _pick_pair_priority(ent_list: List[ExtractedEntity]) -> List[Tuple[ExtractedEntity, ExtractedEntity]]:
    """Generate unique entity pairs, deduplicating per-document normalized values while keeping intra-doc conflicts."""
    pairs: List[Tuple[ExtractedEntity, ExtractedEntity]] = []
    by_doc_val: Dict[Tuple[str, Optional[float]], ExtractedEntity] = {}
    for e in ent_list:
        norm_key = round(e.normalized_value, 3) if e.normalized_value is not None else None
        key = (e.document_id, norm_key)
        if key not in by_doc_val:
            by_doc_val[key] = e
    unique_ents = list(by_doc_val.values())

    for i in range(len(unique_ents)):
        for j in range(i + 1, len(unique_ents)):
            pairs.append((unique_ents[i], unique_ents[j]))
    return pairs


def run_consistency_checks(
    docs: List[Document],
    entities: List[ExtractedEntity],
    module_filter: str = "Full Validation",
    rule_map: Optional[Dict[str, ValidationRule]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Deterministic consistency engine covering:
      - Chainage mismatches (DPR vs Schedule vs GAD & intra-schedule duplicates)
      - Dimension & span mismatches (DPR vs Schedule vs GAD/Drawing)
      - Drawing revision conflicts
      - Structure cross-presence (Schedule/GAD vs DPR)
      - Invalid/negative/zero dimensional values in schedules
      - Survey/Investigation parameter consistency vs DPR
    """
    doc_map = {d.id: d for d in docs}
    findings: List[Dict[str, Any]] = []
    stats = {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 0}
    rule_map = rule_map or {}

    sch_rule = rule_map.get("RULE-SCH-001")
    drg_rule = rule_map.get("RULE-DRG-002")
    con_rule = rule_map.get("RULE-CON-007")
    chainage_tol = sch_rule.tolerance_value if sch_rule else 10.0
    intra_tol = con_rule.tolerance_value if con_rule else 5.0
    dim_tol = drg_rule.tolerance_value if drg_rule else 0.1

    chainages_by_struct: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    dims_by_struct_attr: Dict[Tuple[str, str], List[ExtractedEntity]] = defaultdict(list)
    spans_by_struct: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    revs_by_drg: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    structs_by_doc_type: Dict[str, Dict[str, ExtractedEntity]] = defaultdict(dict)
    survey_by_param: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    struct_rows_per_doc: Dict[Tuple[str, str], List[ExtractedEntity]] = defaultdict(list)

    for ent in entities:
        if ent.document_id not in doc_map:
            continue
        if ent.entity_type == "chainage" and ent.subject_key and ent.normalized_value is not None:
            chainages_by_struct[ent.subject_key].append(ent)
        elif ent.entity_type == "dimension" and ent.subject_key and ent.attribute_name and ent.normalized_value is not None:
            dims_by_struct_attr[(ent.subject_key, ent.attribute_name)].append(ent)
        elif ent.entity_type == "span_detail" and ent.subject_key and ent.normalized_value is not None:
            spans_by_struct[ent.subject_key].append(ent)
        elif ent.entity_type == "drawing_revision" and ent.subject_key:
            revs_by_drg[ent.subject_key].append(ent)
        elif ent.entity_type == "survey_parameter" and ent.subject_key and ent.normalized_value is not None:
            survey_by_param[ent.subject_key].append(ent)
        elif ent.entity_type == "structure_id" and ent.subject_key:
            doc = doc_map[ent.document_id]
            structs_by_doc_type[doc.doc_type].setdefault(ent.subject_key, ent)
            if ent.table_ref:
                struct_rows_per_doc[(ent.document_id, ent.subject_key)].append(ent)

    run_schedule_check = module_filter in {"Full Validation", "Technical Schedule Validation", "Cross-Document Consistency"}
    run_drawing_check = module_filter in {"Full Validation", "Drawing/Report Consistency", "Cross-Document Consistency"}

    # 1. Invalid / non-positive schedule dimensions & duplicate structure entries within a schedule
    if run_schedule_check and (not con_rule or con_rule.is_active):
        for (doc_id, sid), row_ents in sorted(struct_rows_per_doc.items()):
            doc = doc_map[doc_id]
            if doc.doc_type == "Technical Schedule" and len(row_ents) > 1:
                stats["total"] += 1
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-CON-007",
                    "severity": "MINOR",
                    "category": "Schedule inconsistency",
                    "title": f"Duplicate structure row {sid} detected in {doc.original_filename}",
                    "description": (
                        f"Structure {sid} appears {len(row_ents)} times in table rows within {doc.original_filename} "
                        f"(pages {', '.join(str(e.page_number) for e in row_ents)})."
                    ),
                    "source_document_id": doc.id,
                    "source_document_name": doc.original_filename,
                    "source_page": row_ents[0].page_number,
                    "source_value": f"{len(row_ents)} rows for {sid}",
                    "related_document_id": doc.id,
                    "related_document_name": doc.original_filename,
                    "related_page": row_ents[-1].page_number,
                    "related_value": f"Duplicate entry ({row_ents[-1].table_ref or 'Schedule'})",
                    "difference_summary": f"{len(row_ents)} occurrences",
                    "why_inconsistent": "Technical Schedules should list each structure ID uniquely unless explicitly split by abutment/span.",
                    "suggested_action": f"Verify whether duplicate rows for {sid} in {doc.original_filename} represent distinct structures or redundant entries.",
                    "confidence": 0.90,
                    "evidences": [_evidence_item(doc, e, "primary" if idx == 0 else "comparison") for idx, e in enumerate(row_ents[:2])],
                })

        for (sid, attr), ent_list in sorted(dims_by_struct_attr.items()):
            for ent in ent_list:
                if (ent.normalized_value or 0.0) <= 0.0:
                    doc = doc_map[ent.document_id]
                    stats["total"] += 1
                    stats["failed"] += 1
                    findings.append({
                        "rule_code": "RULE-SCH-001",
                        "severity": "MAJOR",
                        "category": "Schedule inconsistency",
                        "title": f"Invalid non-positive {attr} ({ent.raw_value}) for {sid}",
                        "description": f"Structure {sid} has non-positive {attr} value '{ent.raw_value}' in {doc.original_filename} (p.{ent.page_number}).",
                        "source_document_id": doc.id,
                        "source_document_name": doc.original_filename,
                        "source_page": ent.page_number,
                        "source_value": ent.raw_value,
                        "related_document_id": None,
                        "related_document_name": None,
                        "related_page": None,
                        "related_value": f"Expected positive {attr} (> 0 m)",
                        "difference_summary": "Invalid value",
                        "why_inconsistent": "Structural length, width, and vertical clearance must be strictly positive.",
                        "suggested_action": f"Correct the {attr} value for {sid} in {doc.original_filename}.",
                        "confidence": 0.95,
                        "evidences": [_evidence_item(doc, ent, "primary")],
                    })

    # 2. Chainage consistency checks
    if run_schedule_check and (not sch_rule or sch_rule.is_active):
        for struct_id, ent_list in sorted(chainages_by_struct.items()):
            if len(ent_list) < 2:
                continue
            for ent_a, ent_b in _pick_pair_priority(ent_list):
                doc_a = doc_map.get(ent_a.document_id)
                doc_b = doc_map.get(ent_b.document_id)
                if not doc_a or not doc_b:
                    continue
                stats["total"] += 1
                diff_m = abs((ent_a.normalized_value or 0.0) - (ent_b.normalized_value or 0.0))
                is_same_doc = doc_a.id == doc_b.id
                tol = intra_tol if is_same_doc else chainage_tol
                if diff_m > tol:
                    sev, reason = classify_chainage_severity(diff_m)
                    involves_drawing = doc_a.doc_type in {"Drawing", "GAD"} or doc_b.doc_type in {"Drawing", "GAD"}
                    cat = "Schedule inconsistency" if is_same_doc else ("Drawing/report inconsistency" if involves_drawing else "Chainage mismatch")
                    rule_code = "RULE-CON-007" if is_same_doc else "RULE-SCH-001"
                    stats["failed"] += 1
                    findings.append({
                        "rule_code": rule_code,
                        "severity": sev,
                        "category": cat,
                        "title": f"Chainage mismatch for structure {struct_id} ({ent_a.raw_value} vs {ent_b.raw_value})",
                        "description": (
                            f"A chainage discrepancy of {diff_m:.1f} m was detected for structure {struct_id} "
                            f"between {doc_a.original_filename} (p.{ent_a.page_number}: {ent_a.raw_value}) and "
                            f"{doc_b.original_filename} (p.{ent_b.page_number}: {ent_b.raw_value})."
                        ),
                        "source_document_id": doc_a.id,
                        "source_document_name": doc_a.original_filename,
                        "source_page": ent_a.page_number,
                        "source_value": ent_a.raw_value,
                        "related_document_id": doc_b.id,
                        "related_document_name": doc_b.original_filename,
                        "related_page": ent_b.page_number,
                        "related_value": ent_b.raw_value,
                        "difference_summary": f"{diff_m:.1f} m",
                        "why_inconsistent": reason,
                        "suggested_action": (
                            f"Verify the approved alignment chainage for {struct_id} and reconcile "
                            f"{doc_a.original_filename} (Page {ent_a.page_number}) with {doc_b.original_filename} (Page {ent_b.page_number})."
                        ),
                        "confidence": round(min(ent_a.confidence, ent_b.confidence), 2),
                        "evidences": [
                            _evidence_item(doc_a, ent_a, "primary"),
                            _evidence_item(doc_b, ent_b, "comparison"),
                        ],
                    })
                else:
                    stats["passed"] += 1

    # 3. Dimension & Span consistency checks (DPR, Technical Schedule, GAD/Drawing)
    if run_drawing_check and (not drg_rule or drg_rule.is_active):
        for (struct_id, attr), ent_list in sorted(dims_by_struct_attr.items()):
            if len(ent_list) < 2:
                continue
            for ent_a, ent_b in _pick_pair_priority(ent_list):
                doc_a = doc_map.get(ent_a.document_id)
                doc_b = doc_map.get(ent_b.document_id)
                if not doc_a or not doc_b:
                    continue
                stats["total"] += 1
                diff_m = abs((ent_a.normalized_value or 0.0) - (ent_b.normalized_value or 0.0))
                if diff_m > dim_tol:
                    sev, reason = classify_dimension_severity(diff_m, attr)
                    involves_drawing = doc_a.doc_type in {"Drawing", "GAD"} or doc_b.doc_type in {"Drawing", "GAD"}
                    cat = "Drawing/report inconsistency" if involves_drawing else "Dimension mismatch"
                    exp_note = (
                        " (Note: includes OCR-derived drawing text — Experimental — Requires Manual Engineering Verification.)"
                        if (ent_a.metadata_json or {}).get("experimental") or (ent_b.metadata_json or {}).get("experimental")
                        else ""
                    )
                    stats["failed"] += 1
                    findings.append({
                        "rule_code": "RULE-DRG-002",
                        "severity": sev,
                        "category": cat,
                        "title": f"{attr.title()} mismatch for {struct_id} ({ent_a.raw_value} vs {ent_b.raw_value})",
                        "description": (
                            f"A {attr} inconsistency of {diff_m:.2f} m was detected for {struct_id} "
                            f"between {doc_a.original_filename} (p.{ent_a.page_number}: {ent_a.raw_value}) and "
                            f"{doc_b.original_filename} (p.{ent_b.page_number}: {ent_b.raw_value}).{exp_note}"
                        ),
                        "source_document_id": doc_a.id,
                        "source_document_name": doc_a.original_filename,
                        "source_page": ent_a.page_number,
                        "source_value": ent_a.raw_value,
                        "related_document_id": doc_b.id,
                        "related_document_name": doc_b.original_filename,
                        "related_page": ent_b.page_number,
                        "related_value": ent_b.raw_value,
                        "difference_summary": f"{diff_m:.2f} m",
                        "why_inconsistent": reason,
                        "suggested_action": (
                            f"Cross-check structural design calculations and GAD/Drawings for {struct_id} ({attr}) "
                            f"and update the conflicting document before appraisal."
                        ),
                        "confidence": round(min(ent_a.confidence, ent_b.confidence), 2),
                        "evidences": [
                            _evidence_item(doc_a, ent_a, "primary"),
                            _evidence_item(doc_b, ent_b, "comparison"),
                        ],
                    })
                else:
                    stats["passed"] += 1

        # Span arrangement consistency
        for struct_id, ent_list in sorted(spans_by_struct.items()):
            if len(ent_list) < 2:
                continue
            for ent_a, ent_b in _pick_pair_priority(ent_list):
                doc_a = doc_map.get(ent_a.document_id)
                doc_b = doc_map.get(ent_b.document_id)
                if not doc_a or not doc_b:
                    continue
                stats["total"] += 1
                diff_m = abs((ent_a.normalized_value or 0.0) - (ent_b.normalized_value or 0.0))
                if diff_m > dim_tol:
                    stats["failed"] += 1
                    findings.append({
                        "rule_code": "RULE-DRG-002",
                        "severity": "MAJOR",
                        "category": "Drawing/report inconsistency",
                        "title": f"Span arrangement mismatch for {struct_id} ({ent_a.raw_value} vs {ent_b.raw_value})",
                        "description": (
                            f"Total span length differs by {diff_m:.2f} m for {struct_id} between "
                            f"{doc_a.original_filename} ({ent_a.raw_value}) and {doc_b.original_filename} ({ent_b.raw_value})."
                        ),
                        "source_document_id": doc_a.id,
                        "source_document_name": doc_a.original_filename,
                        "source_page": ent_a.page_number,
                        "source_value": ent_a.raw_value,
                        "related_document_id": doc_b.id,
                        "related_document_name": doc_b.original_filename,
                        "related_page": ent_b.page_number,
                        "related_value": ent_b.raw_value,
                        "difference_summary": f"{diff_m:.2f} m",
                        "why_inconsistent": "Bridge span arrangement must match between GAD drawings, Technical Schedule, and DPR.",
                        "suggested_action": f"Reconcile span configuration of {struct_id} across GAD and DPR.",
                        "confidence": round(min(ent_a.confidence, ent_b.confidence), 2),
                        "evidences": [
                            _evidence_item(doc_a, ent_a, "primary"),
                            _evidence_item(doc_b, ent_b, "comparison"),
                        ],
                    })
                else:
                    stats["passed"] += 1

        # Drawing revision conflicts
        for drg_ref, rev_list in sorted(revs_by_drg.items()):
            unique_revs = {}
            for r in rev_list:
                unique_revs.setdefault(r.raw_value, r)
            if len(unique_revs) > 1:
                rev_ents = list(unique_revs.values())
                doc_a = doc_map[rev_ents[0].document_id]
                doc_b = doc_map[rev_ents[1].document_id]
                stats["total"] += 1
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-DRG-002",
                    "severity": "MINOR",
                    "category": "Drawing/report inconsistency",
                    "title": f"Conflicting drawing revisions for {drg_ref} ({rev_ents[0].raw_value} vs {rev_ents[1].raw_value})",
                    "description": (
                        f"Drawing {drg_ref} is cited as {rev_ents[0].raw_value} in {doc_a.original_filename} "
                        f"but {rev_ents[1].raw_value} in {doc_b.original_filename}."
                    ),
                    "source_document_id": doc_a.id,
                    "source_document_name": doc_a.original_filename,
                    "source_page": rev_ents[0].page_number,
                    "source_value": rev_ents[0].raw_value,
                    "related_document_id": doc_b.id,
                    "related_document_name": doc_b.original_filename,
                    "related_page": rev_ents[1].page_number,
                    "related_value": rev_ents[1].raw_value,
                    "difference_summary": "Revision mismatch",
                    "why_inconsistent": "All DPR volumes and schedules should reference the latest approved drawing revision.",
                    "suggested_action": f"Confirm the latest revision of {drg_ref} and update superseded references.",
                    "confidence": 0.89,
                    "evidences": [
                        _evidence_item(doc_a, rev_ents[0], "primary"),
                        _evidence_item(doc_b, rev_ents[1], "comparison"),
                    ],
                })

    # 4. Structure cross-presence (Technical Schedule / GAD vs DPR Report)
    if module_filter in {"Full Validation", "Cross-Document Consistency", "Technical Schedule Validation", "Drawing/Report Consistency"}:
        sched_structs = structs_by_doc_type.get("Technical Schedule", {})
        dpr_structs = structs_by_doc_type.get("DPR Report", {})
        gad_structs = structs_by_doc_type.get("GAD", {})

        if sched_structs and dpr_structs:
            dpr_doc = doc_map[next(iter(dpr_structs.values())).document_id]
            for sid, ent in sorted(sched_structs.items()):
                stats["total"] += 1
                if sid not in dpr_structs:
                    sched_doc = doc_map[ent.document_id]
                    stats["warnings"] += 1
                    findings.append({
                        "rule_code": "RULE-CMP-004",
                        "severity": "MAJOR",
                        "category": "Structure inconsistency",
                        "title": f"Structure {sid} listed in Technical Schedule but not found in DPR Report",
                        "description": (
                            f"Structure {sid} appears in {sched_doc.original_filename} (p.{ent.page_number}) "
                            f"but was not detected in {dpr_doc.original_filename}."
                        ),
                        "source_document_id": sched_doc.id,
                        "source_document_name": sched_doc.original_filename,
                        "source_page": ent.page_number,
                        "source_value": f"{sid} (Present)",
                        "related_document_id": dpr_doc.id,
                        "related_document_name": dpr_doc.original_filename,
                        "related_page": None,
                        "related_value": "Not found in DPR text/tables",
                        "difference_summary": "Missing cross-reference",
                        "why_inconsistent": "All structures scheduled in Technical Schedules must be accounted for in the main DPR report narrative and inventory.",
                        "suggested_action": f"Verify whether structure {sid} is part of the approved scope and update {dpr_doc.original_filename} or remove from the schedule.",
                        "confidence": 0.88,
                        "evidences": [_evidence_item(sched_doc, ent, "primary")],
                    })
                else:
                    stats["passed"] += 1

            sched_doc = doc_map[next(iter(sched_structs.values())).document_id]
            for sid, ent in sorted(dpr_structs.items()):
                stats["total"] += 1
                if sid not in sched_structs:
                    dpr_doc_item = doc_map[ent.document_id]
                    stats["warnings"] += 1
                    findings.append({
                        "rule_code": "RULE-CMP-004",
                        "severity": "MAJOR",
                        "category": "Structure inconsistency",
                        "title": f"Structure {sid} mentioned in DPR Report but missing from Technical Schedule",
                        "description": (
                            f"Structure {sid} appears in {dpr_doc_item.original_filename} (p.{ent.page_number}) "
                            f"but is absent from {sched_doc.original_filename}."
                        ),
                        "source_document_id": dpr_doc_item.id,
                        "source_document_name": dpr_doc_item.original_filename,
                        "source_page": ent.page_number,
                        "source_value": f"{sid} (Present)",
                        "related_document_id": sched_doc.id,
                        "related_document_name": sched_doc.original_filename,
                        "related_page": None,
                        "related_value": "Not found in Technical Schedule",
                        "difference_summary": "Missing from schedule",
                        "why_inconsistent": "Structures included in DPR design chapters must be itemized in Technical Schedules for contract clarity.",
                        "suggested_action": f"Confirm scope of {sid} and incorporate it into {sched_doc.original_filename} if required.",
                        "confidence": 0.87,
                        "evidences": [_evidence_item(dpr_doc_item, ent, "primary")],
                    })
                else:
                    stats["passed"] += 1

        # GAD structures absent from Technical Schedule
        if gad_structs and sched_structs:
            sched_doc = doc_map[next(iter(sched_structs.values())).document_id]
            for sid, ent in sorted(gad_structs.items()):
                stats["total"] += 1
                if sid not in sched_structs:
                    gad_doc = doc_map[ent.document_id]
                    stats["warnings"] += 1
                    findings.append({
                        "rule_code": "RULE-DRG-002",
                        "severity": "MAJOR",
                        "category": "Drawing/report inconsistency",
                        "title": f"Structure {sid} in GAD ({gad_doc.original_filename}) missing from Technical Schedule",
                        "description": f"GAD {gad_doc.original_filename} references structure {sid} which is absent from {sched_doc.original_filename}.",
                        "source_document_id": gad_doc.id,
                        "source_document_name": gad_doc.original_filename,
                        "source_page": ent.page_number,
                        "source_value": sid,
                        "related_document_id": sched_doc.id,
                        "related_document_name": sched_doc.original_filename,
                        "related_page": None,
                        "related_value": "Not found",
                        "difference_summary": "Missing from schedule",
                        "why_inconsistent": "Every structure with a submitted GAD should be consistently scheduled.",
                        "suggested_action": f"Verify {sid} alignment between {gad_doc.original_filename} and {sched_doc.original_filename}.",
                        "confidence": 0.86,
                        "evidences": [_evidence_item(gad_doc, ent, "primary")],
                    })
                else:
                    stats["passed"] += 1

    # 5. Survey / Geotechnical parameter consistency (DPR vs Survey Data / Investigation Report)
    if module_filter in {"Full Validation", "Cross-Document Consistency"}:
        for param_name, ent_list in sorted(survey_by_param.items()):
            if len(ent_list) < 2:
                continue
            for ent_a, ent_b in _pick_pair_priority(ent_list):
                if ent_a.document_id == ent_b.document_id:
                    continue
                doc_a = doc_map[ent_a.document_id]
                doc_b = doc_map[ent_b.document_id]
                stats["total"] += 1
                val_a = ent_a.normalized_value or 0.0
                val_b = ent_b.normalized_value or 0.0
                if abs(val_a - val_b) > max(0.05, 0.02 * max(val_a, val_b)):
                    stats["failed"] += 1
                    label = param_name.replace("_", " ").upper()
                    findings.append({
                        "rule_code": "RULE-CON-007",
                        "severity": "MAJOR",
                        "category": "Technical parameter issue",
                        "title": f"Survey/Investigation mismatch for {label} ({ent_a.raw_value} vs {ent_b.raw_value})",
                        "description": (
                            f"{label} reported in {doc_a.original_filename} (p.{ent_a.page_number}: {ent_a.raw_value}) "
                            f"conflicts with {doc_b.original_filename} (p.{ent_b.page_number}: {ent_b.raw_value})."
                        ),
                        "source_document_id": doc_a.id,
                        "source_document_name": doc_a.original_filename,
                        "source_page": ent_a.page_number,
                        "source_value": ent_a.raw_value,
                        "related_document_id": doc_b.id,
                        "related_document_name": doc_b.original_filename,
                        "related_page": ent_b.page_number,
                        "related_value": ent_b.raw_value,
                        "difference_summary": f"{abs(val_a - val_b):.2f} {ent_a.unit or ''}".strip(),
                        "why_inconsistent": "Design values in the DPR report must match underlying survey and geotechnical investigation reports.",
                        "suggested_action": f"Verify {label} against the primary survey/investigation report and update the DPR.",
                        "confidence": 0.88,
                        "evidences": [
                            _evidence_item(doc_a, ent_a, "primary"),
                            _evidence_item(doc_b, ent_b, "comparison"),
                        ],
                    })
                else:
                    stats["passed"] += 1

    return findings, stats
