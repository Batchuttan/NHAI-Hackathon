from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.extracted_data import ExtractedEntity
from app.models.finding import Finding
from app.models.job import EvaluationRun


def _f1(precision: float, recall: float) -> float:
    if precision + recall <= 0:
        return 0.0
    return round((2 * precision * recall) / (precision + recall), 4)


def evaluate_project_against_ground_truth(
    db: Session,
    project_id: str,
    dataset_name: str,
    expected_entities: List[Dict[str, Any]],
    expected_findings: List[Dict[str, Any]],
) -> EvaluationRun:
    """
    Compare actual extracted entities and detected findings against an explicit labelled ground-truth dataset.
    Computes exact Precision, Recall, F1, and cross-document match accuracy without fabricating numbers.
    """
    actual_entities = db.query(ExtractedEntity).filter(ExtractedEntity.project_id == project_id).all()
    actual_findings = db.query(Finding).filter(Finding.project_id == project_id).all()

    # 1. Entity extraction evaluation
    matched_ent = 0
    unmatched_expected_ents = []
    used_actual_ent_ids = set()

    for exp in expected_entities:
        exp_type = (exp.get("entity_type") or "").lower()
        exp_subj = (exp.get("subject_key") or "").upper()
        exp_val = (exp.get("raw_value") or "").lower()

        match = None
        for act in actual_entities:
            if act.id in used_actual_ent_ids:
                continue
            if act.entity_type.lower() != exp_type:
                continue
            if exp_subj and (act.subject_key or "").upper() != exp_subj:
                continue
            if exp_val and exp_val not in act.raw_value.lower() and act.raw_value.lower() not in exp_val:
                continue
            match = act
            break

        if match:
            matched_ent += 1
            used_actual_ent_ids.add(match.id)
        else:
            unmatched_expected_ents.append(exp)

    exp_ent_count = len(expected_entities)
    act_ent_count = len(actual_entities)
    ent_recall = round(matched_ent / exp_ent_count, 4) if exp_ent_count > 0 else 0.0
    ent_precision = round(matched_ent / max(matched_ent, act_ent_count), 4) if act_ent_count > 0 else 0.0
    ent_f1 = _f1(ent_precision, ent_recall)

    # 2. Discrepancy / Finding detection evaluation
    matched_find = 0
    unmatched_expected_finds = []
    used_actual_find_ids = set()

    for exp in expected_findings:
        exp_cat = (exp.get("category") or "").lower()
        exp_kw = (exp.get("keyword") or "").lower()
        exp_src = (exp.get("source_value") or "").lower()
        exp_rel = (exp.get("related_value") or "").lower()

        match = None
        for act in actual_findings:
            if act.id in used_actual_find_ids:
                continue
            if exp_cat and exp_cat not in act.category.lower():
                continue
            haystack = f"{act.title} {act.description} {act.source_value} {act.related_value or ''}".lower()
            if exp_kw and exp_kw not in haystack:
                continue
            if exp_src and exp_src not in haystack:
                continue
            if exp_rel and exp_rel not in haystack:
                continue
            match = act
            break

        if match:
            matched_find += 1
            used_actual_find_ids.add(match.id)
        else:
            unmatched_expected_finds.append(exp)

    exp_find_count = len(expected_findings)
    act_find_count = len(actual_findings)
    find_recall = round(matched_find / exp_find_count, 4) if exp_find_count > 0 else 0.0
    find_precision = round(matched_find / act_find_count, 4) if act_find_count > 0 else 0.0
    find_f1 = _f1(find_precision, find_recall)
    cross_doc_acc = round(matched_find / exp_find_count, 4) if exp_find_count > 0 else 0.0

    run = EvaluationRun(
        project_id=project_id,
        dataset_name=dataset_name,
        expected_entities_count=exp_ent_count,
        matched_entities_count=matched_ent,
        entity_precision=ent_precision,
        entity_recall=ent_recall,
        entity_f1=ent_f1,
        expected_findings_count=exp_find_count,
        detected_findings_count=act_find_count,
        matched_findings_count=matched_find,
        finding_precision=find_precision,
        finding_recall=find_recall,
        finding_f1=find_f1,
        cross_doc_match_accuracy=cross_doc_acc,
        details_json={
            "unmatched_expected_entities": unmatched_expected_ents,
            "unmatched_expected_findings": unmatched_expected_finds,
        },
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
