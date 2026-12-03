from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from app.engines.consistency_engine import _evidence_item
from app.engines.rules_engine import classify_quantity_severity
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.validation import ValidationRule


def _desc_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, (a or "").lower(), (b or "").lower()).ratio()


def run_quantity_and_cost_checks(
    docs: List[Document],
    entities: List[ExtractedEntity],
    module_filter: str = "Full Validation",
    rule_map: Optional[Dict[str, ValidationRule]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Deterministic quantity & cost reconciliation engine:
      - BOQ vs Cost Estimate item-code and description matching
      - Unit normalization & unit mismatch detection
      - Duplicate BOQ/Cost item detection within the same document
      - Missing BOQ/Estimate items across documents
      - Unit rate, item amount, subtotal, and grand total comparisons
    """
    doc_map = {d.id: d for d in docs}
    findings: List[Dict[str, Any]] = []
    stats = {"total": 0, "passed": 0, "warnings": 0, "failed": 0, "na": 0}
    rule_map = rule_map or {}

    boq_rule = rule_map.get("RULE-BOQ-003")
    cst_rule = rule_map.get("RULE-CST-006")
    qty_tol_pct = boq_rule.tolerance_value if boq_rule else 1.0
    cst_tol_pct = cst_rule.tolerance_value if cst_rule else 1.0

    run_qty = module_filter in {"Full Validation", "Quantity/BOQ Check"} and (not boq_rule or boq_rule.is_active)
    run_cost = module_filter in {"Full Validation", "Cost Estimate Consistency"} and (not cst_rule or cst_rule.is_active)
    if not run_qty and not run_cost:
        return findings, stats

    qty_by_doc: Dict[str, Dict[str, ExtractedEntity]] = defaultdict(dict)
    qty_all_per_doc: Dict[Tuple[str, str], List[ExtractedEntity]] = defaultdict(list)
    rate_groups: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    cost_by_doc: Dict[str, Dict[str, ExtractedEntity]] = defaultdict(dict)
    cost_all_per_doc: Dict[Tuple[str, str], List[ExtractedEntity]] = defaultdict(list)
    totals_by_type: Dict[str, List[ExtractedEntity]] = defaultdict(list)

    for ent in entities:
        if ent.document_id not in doc_map:
            continue
        if ent.entity_type == "quantity" and ent.subject_key and ent.normalized_value is not None:
            qty_by_doc[ent.document_id].setdefault(ent.subject_key, ent)
            qty_all_per_doc[(ent.document_id, ent.subject_key)].append(ent)
        elif ent.entity_type == "unit_rate" and ent.subject_key and ent.normalized_value is not None:
            rate_groups[ent.subject_key].append(ent)
        elif ent.entity_type == "cost" and ent.subject_key and ent.normalized_value is not None:
            cost_by_doc[ent.document_id].setdefault(ent.subject_key, ent)
            cost_all_per_doc[(ent.document_id, ent.subject_key)].append(ent)
        elif ent.entity_type == "cost_total" and ent.subject_key and ent.normalized_value is not None:
            totals_by_type[ent.subject_key].append(ent)

    boq_docs = [d for d in docs if d.doc_type == "BOQ"]
    est_docs = [d for d in docs if d.doc_type == "Cost Estimate"]

    # 1. Quantity / BOQ Checks
    if run_qty:
        # Duplicate BOQ items within the same document
        for (doc_id, item_key), dup_list in sorted(qty_all_per_doc.items()):
            if len(dup_list) > 1:
                doc = doc_map[doc_id]
                stats["total"] += 1
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-BOQ-003",
                    "severity": "MINOR",
                    "category": "Quantity mismatch",
                    "title": f"Duplicate BOQ item {item_key} in {doc.original_filename}",
                    "description": f"Item code {item_key} appears {len(dup_list)} times inside {doc.original_filename}.",
                    "source_document_id": doc.id,
                    "source_document_name": doc.original_filename,
                    "source_page": dup_list[0].page_number,
                    "source_value": dup_list[0].raw_value,
                    "related_document_id": doc.id,
                    "related_document_name": doc.original_filename,
                    "related_page": dup_list[-1].page_number,
                    "related_value": dup_list[-1].raw_value,
                    "difference_summary": f"{len(dup_list)} entries",
                    "why_inconsistent": "Duplicate item codes in BOQ/Estimate tables risk double-counting quantities.",
                    "suggested_action": f"Consolidate or uniquely code item {item_key} in {doc.original_filename}.",
                    "confidence": 0.90,
                    "evidences": [_evidence_item(doc, e, "primary" if i == 0 else "comparison") for i, e in enumerate(dup_list[:2])],
                })

        # Pairwise BOQ vs Estimate (or any two distinct docs with quantities)
        qty_doc_ids = list(qty_by_doc.keys())
        for i in range(len(qty_doc_ids)):
            for j in range(i + 1, len(qty_doc_ids)):
                id_a, id_b = qty_doc_ids[i], qty_doc_ids[j]
                doc_a, doc_b = doc_map[id_a], doc_map[id_b]
                map_a, map_b = qty_by_doc[id_a], qty_by_doc[id_b]

                matched_b = set()
                for item_key, ent_a in sorted(map_a.items()):
                    ent_b = map_b.get(item_key)
                    if not ent_b:
                        # Description similarity fallback when item codes differ
                        desc_a = (ent_a.metadata_json or {}).get("description", ent_a.attribute_name or "")
                        for cand_key, cand_ent in map_b.items():
                            desc_b = (cand_ent.metadata_json or {}).get("description", cand_ent.attribute_name or "")
                            if desc_a and desc_b and _desc_similarity(desc_a, desc_b) >= 0.85:
                                ent_b = cand_ent
                                matched_b.add(cand_key)
                                break
                    else:
                        matched_b.add(item_key)

                    if not ent_b:
                        if doc_a.doc_type == "BOQ" and doc_b.doc_type == "Cost Estimate":
                            stats["total"] += 1
                            stats["warnings"] += 1
                            findings.append({
                                "rule_code": "RULE-BOQ-003",
                                "severity": "MINOR",
                                "category": "Quantity mismatch",
                                "title": f"BOQ item {item_key} missing from Cost Estimate ({doc_b.original_filename})",
                                "description": f"BOQ item {item_key} ({ent_a.raw_value}) in {doc_a.original_filename} has no matching item in {doc_b.original_filename}.",
                                "source_document_id": doc_a.id,
                                "source_document_name": doc_a.original_filename,
                                "source_page": ent_a.page_number,
                                "source_value": ent_a.raw_value,
                                "related_document_id": doc_b.id,
                                "related_document_name": doc_b.original_filename,
                                "related_page": None,
                                "related_value": "Not found in Cost Estimate",
                                "difference_summary": "Unmatched BOQ item",
                                "why_inconsistent": "All BOQ items should correspond to items in the Cost Estimate.",
                                "suggested_action": f"Confirm whether item {item_key} is included in {doc_b.original_filename}.",
                                "confidence": 0.87,
                                "evidences": [_evidence_item(doc_a, ent_a, "primary")],
                            })
                        continue

                    stats["total"] += 1
                    unit_a = (ent_a.unit or "").lower()
                    unit_b = (ent_b.unit or "").lower()
                    if unit_a and unit_b and unit_a != unit_b:
                        stats["failed"] += 1
                        findings.append({
                            "rule_code": "RULE-BOQ-003",
                            "severity": "MAJOR",
                            "category": "Quantity mismatch",
                            "title": f"Unit mismatch for item {item_key} ({unit_a} vs {unit_b})",
                            "description": (
                                f"Item {item_key} uses unit '{unit_a}' in {doc_a.original_filename} "
                                f"but '{unit_b}' in {doc_b.original_filename}."
                            ),
                            "source_document_id": doc_a.id,
                            "source_document_name": doc_a.original_filename,
                            "source_page": ent_a.page_number,
                            "source_value": ent_a.raw_value,
                            "related_document_id": doc_b.id,
                            "related_document_name": doc_b.original_filename,
                            "related_page": ent_b.page_number,
                            "related_value": ent_b.raw_value,
                            "difference_summary": f"Unit {unit_a} != {unit_b}",
                            "why_inconsistent": "Comparing BOQ and Estimate quantities requires consistent measurement units.",
                            "suggested_action": f"Standardize measurement units for item {item_key} across BOQ and Estimate.",
                            "confidence": 0.93,
                            "evidences": [
                                _evidence_item(doc_a, ent_a, "primary"),
                                _evidence_item(doc_b, ent_b, "comparison"),
                            ],
                        })
                        continue

                    val_a = ent_a.normalized_value or 0.0
                    val_b = ent_b.normalized_value or 0.0
                    base = max(val_a, val_b, 1e-6)
                    diff = abs(val_a - val_b)
                    pct_diff = (diff / base) * 100.0
                    if pct_diff > qty_tol_pct:
                        sev, reason = classify_quantity_severity(pct_diff)
                        stats["failed"] += 1
                        item_label = ent_a.attribute_name or item_key
                        findings.append({
                            "rule_code": "RULE-BOQ-003",
                            "severity": sev,
                            "category": "Quantity mismatch",
                            "title": f"Quantity mismatch for item {item_key} ({ent_a.raw_value} vs {ent_b.raw_value})",
                            "description": (
                                f"Quantity discrepancy of {diff:,.2f} {unit_a} ({pct_diff:.2f}%) detected for "
                                f"'{item_label}' between {doc_a.original_filename} (p.{ent_a.page_number}: {ent_a.raw_value}) "
                                f"and {doc_b.original_filename} (p.{ent_b.page_number}: {ent_b.raw_value})."
                            ),
                            "source_document_id": doc_a.id,
                            "source_document_name": doc_a.original_filename,
                            "source_page": ent_a.page_number,
                            "source_value": ent_a.raw_value,
                            "related_document_id": doc_b.id,
                            "related_document_name": doc_b.original_filename,
                            "related_page": ent_b.page_number,
                            "related_value": ent_b.raw_value,
                            "difference_summary": f"{diff:,.2f} {unit_a} ({pct_diff:.2f}%)",
                            "why_inconsistent": reason,
                            "suggested_action": (
                                f"Verify quantity take-off sheets for item {item_key} and reconcile "
                                f"{doc_a.original_filename} with {doc_b.original_filename}."
                            ),
                            "confidence": 0.94,
                            "evidences": [
                                _evidence_item(doc_a, ent_a, "primary"),
                                _evidence_item(doc_b, ent_b, "comparison"),
                            ],
                        })
                    else:
                        stats["passed"] += 1

                # Unmatched Estimate items when comparing BOQ vs Cost Estimate
                if doc_a.doc_type == "BOQ" and doc_b.doc_type == "Cost Estimate":
                    for item_key, ent_b in sorted(map_b.items()):
                        if item_key not in matched_b:
                            stats["total"] += 1
                            stats["warnings"] += 1
                            findings.append({
                                "rule_code": "RULE-BOQ-003",
                                "severity": "MINOR",
                                "category": "Quantity mismatch",
                                "title": f"Estimate item {item_key} missing from BOQ ({doc_a.original_filename})",
                                "description": f"Cost Estimate item {item_key} ({ent_b.raw_value}) in {doc_b.original_filename} was not found in {doc_a.original_filename}.",
                                "source_document_id": doc_b.id,
                                "source_document_name": doc_b.original_filename,
                                "source_page": ent_b.page_number,
                                "source_value": ent_b.raw_value,
                                "related_document_id": doc_a.id,
                                "related_document_name": doc_a.original_filename,
                                "related_page": None,
                                "related_value": "Not found in BOQ",
                                "difference_summary": "Unmatched Estimate item",
                                "why_inconsistent": "Estimate items should map directly to Bill of Quantities items.",
                                "suggested_action": f"Verify inclusion of item {item_key} in {doc_a.original_filename}.",
                                "confidence": 0.87,
                                "evidences": [_evidence_item(doc_b, ent_b, "primary")],
                            })

    # 2. Cost Estimate Consistency (rates, item amounts, subtotals & grand totals)
    if run_cost:
        for (doc_id, item_key), dup_list in sorted(cost_all_per_doc.items()):
            if len(dup_list) > 1:
                doc = doc_map[doc_id]
                stats["total"] += 1
                stats["warnings"] += 1
                findings.append({
                    "rule_code": "RULE-CST-006",
                    "severity": "MINOR",
                    "category": "Cost/BOQ inconsistency",
                    "title": f"Duplicate cost item {item_key} in {doc.original_filename}",
                    "description": f"Cost item {item_key} appears {len(dup_list)} times in {doc.original_filename}.",
                    "source_document_id": doc.id,
                    "source_document_name": doc.original_filename,
                    "source_page": dup_list[0].page_number,
                    "source_value": dup_list[0].raw_value,
                    "related_document_id": doc.id,
                    "related_document_name": doc.original_filename,
                    "related_page": dup_list[-1].page_number,
                    "related_value": dup_list[-1].raw_value,
                    "difference_summary": f"{len(dup_list)} entries",
                    "why_inconsistent": "Duplicate cost rows can inflate project estimate totals.",
                    "suggested_action": f"Review and deduplicate item {item_key} in {doc.original_filename}.",
                    "confidence": 0.89,
                    "evidences": [_evidence_item(doc, e, "primary" if i == 0 else "comparison") for i, e in enumerate(dup_list[:2])],
                })

        # Unit rate comparison
        for item_key, ent_list in sorted(rate_groups.items()):
            if len(ent_list) < 2:
                continue
            for i in range(len(ent_list)):
                for j in range(i + 1, len(ent_list)):
                    ent_a, ent_b = ent_list[i], ent_list[j]
                    if ent_a.document_id == ent_b.document_id:
                        continue
                    doc_a, doc_b = doc_map[ent_a.document_id], doc_map[ent_b.document_id]
                    stats["total"] += 1
                    va, vb = ent_a.normalized_value or 0.0, ent_b.normalized_value or 0.0
                    pct = (abs(va - vb) / max(va, vb, 1e-6)) * 100.0
                    if pct > cst_tol_pct:
                        sev, reason = classify_quantity_severity(pct)
                        stats["failed"] += 1
                        findings.append({
                            "rule_code": "RULE-CST-006",
                            "severity": sev,
                            "category": "Cost/BOQ inconsistency",
                            "title": f"Unit rate mismatch for item {item_key} ({ent_a.raw_value} vs {ent_b.raw_value})",
                            "description": (
                                f"Unit rate for item {item_key} differs by {pct:.2f}% between {doc_a.original_filename} "
                                f"({ent_a.raw_value}) and {doc_b.original_filename} ({ent_b.raw_value})."
                            ),
                            "source_document_id": doc_a.id,
                            "source_document_name": doc_a.original_filename,
                            "source_page": ent_a.page_number,
                            "source_value": ent_a.raw_value,
                            "related_document_id": doc_b.id,
                            "related_document_name": doc_b.original_filename,
                            "related_page": ent_b.page_number,
                            "related_value": ent_b.raw_value,
                            "difference_summary": f"INR {abs(va - vb):,.2f} ({pct:.2f}%)",
                            "why_inconsistent": reason,
                            "suggested_action": f"Reconcile Schedule of Rates (SoR) unit rate for item {item_key}.",
                            "confidence": 0.92,
                            "evidences": [_evidence_item(doc_a, ent_a, "primary"), _evidence_item(doc_b, ent_b, "comparison")],
                        })
                    else:
                        stats["passed"] += 1

        # Item amount comparison across documents
        cost_doc_ids = list(cost_by_doc.keys())
        for i in range(len(cost_doc_ids)):
            for j in range(i + 1, len(cost_doc_ids)):
                doc_a, doc_b = doc_map[cost_doc_ids[i]], doc_map[cost_doc_ids[j]]
                map_a, map_b = cost_by_doc[cost_doc_ids[i]], cost_by_doc[cost_doc_ids[j]]
                for item_key, ent_a in sorted(map_a.items()):
                    ent_b = map_b.get(item_key)
                    if not ent_b:
                        continue
                    stats["total"] += 1
                    val_a, val_b = ent_a.normalized_value or 0.0, ent_b.normalized_value or 0.0
                    diff = abs(val_a - val_b)
                    pct_diff = (diff / max(val_a, val_b, 1e-6)) * 100.0
                    if pct_diff > cst_tol_pct:
                        sev, reason = classify_quantity_severity(pct_diff)
                        stats["failed"] += 1
                        findings.append({
                            "rule_code": "RULE-CST-006",
                            "severity": sev,
                            "category": "Cost/BOQ inconsistency",
                            "title": f"Cost amount mismatch for item {item_key} ({ent_a.raw_value} vs {ent_b.raw_value})",
                            "description": (
                                f"Estimated amount mismatch of INR {diff:,.2f} ({pct_diff:.2f}%) detected for item {item_key} "
                                f"between {doc_a.original_filename} (p.{ent_a.page_number}) and {doc_b.original_filename} (p.{ent_b.page_number})."
                            ),
                            "source_document_id": doc_a.id,
                            "source_document_name": doc_a.original_filename,
                            "source_page": ent_a.page_number,
                            "source_value": ent_a.raw_value,
                            "related_document_id": doc_b.id,
                            "related_document_name": doc_b.original_filename,
                            "related_page": ent_b.page_number,
                            "related_value": ent_b.raw_value,
                            "difference_summary": f"INR {diff:,.2f} ({pct_diff:.2f}%)",
                            "why_inconsistent": reason,
                            "suggested_action": f"Reconcile unit rates and quantities for item {item_key} across BOQ and Cost Estimate.",
                            "confidence": 0.91,
                            "evidences": [_evidence_item(doc_a, ent_a, "primary"), _evidence_item(doc_b, ent_b, "comparison")],
                        })
                    else:
                        stats["passed"] += 1

        # Subtotal / Grand Total comparison — suppress duplicate finding if itemized cost mismatches already explain the variance
        item_level_delta_sum = sum(
            abs((map_a[k].normalized_value or 0.0) - (map_b[k].normalized_value or 0.0))
            for i_idx in range(len(cost_doc_ids))
            for j_idx in range(i_idx + 1, len(cost_doc_ids))
            for map_a, map_b in [(cost_by_doc[cost_doc_ids[i_idx]], cost_by_doc[cost_doc_ids[j_idx]])]
            for k in map_a
            if k in map_b
        )

        for tot_key, tot_list in sorted(totals_by_type.items()):
            if len(tot_list) < 2:
                continue
            for i in range(len(tot_list)):
                for j in range(i + 1, len(tot_list)):
                    ent_a, ent_b = tot_list[i], tot_list[j]
                    if ent_a.document_id == ent_b.document_id:
                        continue
                    doc_a, doc_b = doc_map[ent_a.document_id], doc_map[ent_b.document_id]
                    stats["total"] += 1
                    va, vb = ent_a.normalized_value or 0.0, ent_b.normalized_value or 0.0
                    tot_diff = abs(va - vb)
                    pct = (tot_diff / max(va, vb, 1e-6)) * 100.0
                    if pct > cst_tol_pct:
                        # If itemized cost variance already equals this total variance within 1%, do not emit a redundant finding
                        if item_level_delta_sum > 0 and abs(tot_diff - item_level_delta_sum) <= max(1.0, 0.01 * tot_diff):
                            stats["warnings"] += 1
                            continue
                        sev, reason = classify_quantity_severity(pct)
                        stats["failed"] += 1
                        findings.append({
                            "rule_code": "RULE-CST-006",
                            "severity": sev,
                            "category": "Cost/BOQ inconsistency",
                            "title": f"{tot_key.replace('_', ' ').title()} mismatch ({ent_a.raw_value} vs {ent_b.raw_value})",
                            "description": (
                                f"{tot_key} differs by INR {tot_diff:,.2f} ({pct:.2f}%) between "
                                f"{doc_a.original_filename} and {doc_b.original_filename}."
                            ),
                            "source_document_id": doc_a.id,
                            "source_document_name": doc_a.original_filename,
                            "source_page": ent_a.page_number,
                            "source_value": ent_a.raw_value,
                            "related_document_id": doc_b.id,
                            "related_document_name": doc_b.original_filename,
                            "related_page": ent_b.page_number,
                            "related_value": ent_b.raw_value,
                            "difference_summary": f"INR {tot_diff:,.2f} ({pct:.2f}%)",
                            "why_inconsistent": reason,
                            "suggested_action": "Reconcile abstract summary totals with itemized BOQ totals.",
                            "confidence": 0.93,
                            "evidences": [_evidence_item(doc_a, ent_a, "primary"), _evidence_item(doc_b, ent_b, "comparison")],
                        })
                    else:
                        stats["passed"] += 1

        # Computed aggregate sum reconciliation (avoids false failures when item-level findings already explain delta)
        if boq_docs and est_docs and boq_docs[0].id in cost_by_doc and est_docs[0].id in cost_by_doc:
            boq_sum = sum((e.normalized_value or 0.0) for e in cost_by_doc[boq_docs[0].id].values())
            est_sum = sum((e.normalized_value or 0.0) for e in cost_by_doc[est_docs[0].id].values())
            if boq_sum > 0 and est_sum > 0:
                stats["total"] += 1
                pct = (abs(boq_sum - est_sum) / max(boq_sum, est_sum)) * 100.0
                if pct <= cst_tol_pct:
                    stats["passed"] += 1
                else:
                    stats["warnings"] += 1

    return findings, stats
