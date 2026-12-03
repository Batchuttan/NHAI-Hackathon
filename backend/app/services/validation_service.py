import time
from typing import Optional

from sqlalchemy.orm import Session

from app.engines.rules_engine import ensure_default_rules
from app.models.document import Document
from app.models.extracted_data import ExtractedEntity
from app.models.finding import Evidence, Finding
from app.models.validation import ValidationRun
from app.services.ai_service import generate_grounded_explanation
from app.services.comparison_service import compare_project_documents
from app.services.evidence_service import search_reference_chunks


def execute_project_validation(
    db: Session,
    project_id: str,
    module_name: str = "Full Validation",
) -> ValidationRun:
    """
    Run deterministic validation + grounded RAG reference lookup + AI explanation generation
    for a project, persisting ValidationRun, Findings, and Evidences.
    """
    t0 = time.perf_counter()
    rules = ensure_default_rules(db)

    all_docs = db.query(Document).filter(Document.project_id == project_id).all()
    completed_docs = [d for d in all_docs if d.processing_status == "completed"]
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.project_id == project_id).all()

    result = compare_project_documents(
        completed_docs,
        entities,
        module_name=module_name,
        rules=rules,
        all_project_docs=all_docs,
    )
    stats = result["stats"]

    existing_findings = db.query(Finding).filter(Finding.project_id == project_id).all()
    preserved_signatures = set()
    for ef in existing_findings:
        if ef.status == "New" and module_name == "Full Validation":
            db.delete(ef)
        else:
            preserved_signatures.add((ef.title, ef.source_document_name, ef.related_document_name))
    db.flush()

    next_index = db.query(Finding).filter(Finding.project_id == project_id).count() + 1

    run = ValidationRun(
        project_id=project_id,
        module_name=module_name,
        status="completed",
        total_checks=stats["total"],
        passed_checks=stats["passed"],
        warning_checks=stats["warnings"],
        failed_checks=stats["failed"],
        na_checks=stats["na"],
        duration_ms=0,
        category_breakdown=result["category_breakdown"],
    )
    db.add(run)
    db.flush()

    for f_data in result["findings"]:
        sig = (f_data["title"], f_data["source_document_name"], f_data.get("related_document_name"))
        if sig in preserved_signatures:
            continue

        rag_query = f"{f_data['category']} {f_data['title']} {f_data['why_inconsistent']}"
        ref_matches = search_reference_chunks(db, rag_query, top_k=1)
        ref_citation: Optional[dict] = ref_matches[0] if ref_matches else None

        if ref_citation:
            clause_str = f" — {ref_citation['clause_id']}" if ref_citation.get("clause_id") else ""
            applicable_req = (
                f"{ref_citation['document_code']} ({ref_citation['reference_title']}, "
                f"{ref_citation['section']}{clause_str}, Page {ref_citation['page_number']}): "
                f"\"{ref_citation['excerpt'][:220]}...\""
            )
        else:
            applicable_req = "Reference requirement unavailable — expert verification required."

        ai_expl = generate_grounded_explanation(f_data, ref_citation)

        finding = Finding(
            finding_code=f"F-{next_index:03d}",
            project_id=project_id,
            validation_run_id=run.id,
            rule_code=f_data.get("rule_code"),
            severity=f_data["severity"],
            category=f_data["category"],
            title=f_data["title"],
            description=f_data["description"],
            source_document_id=f_data.get("source_document_id"),
            source_document_name=f_data["source_document_name"],
            source_page=f_data.get("source_page"),
            source_value=f_data.get("source_value", ""),
            related_document_id=f_data.get("related_document_id"),
            related_document_name=f_data.get("related_document_name"),
            related_page=f_data.get("related_page"),
            related_value=f_data.get("related_value"),
            difference_summary=f_data.get("difference_summary"),
            why_inconsistent=f_data.get("why_inconsistent", ""),
            applicable_requirement=applicable_req,
            reference_citation_json=ref_citation,
            suggested_action=f_data.get("suggested_action", ""),
            ai_explanation=ai_expl,
            confidence=f_data.get("confidence", 0.85),
            status="New",
            ai_notice="AI-generated finding — requires expert review.",
        )
        db.add(finding)
        db.flush()

        for ev in f_data.get("evidences", []):
            db.add(Evidence(finding_id=finding.id, **ev))

        if ref_citation:
            db.add(Evidence(
                finding_id=finding.id,
                document_id=None,
                document_name=ref_citation["source"],
                role="reference",
                chapter_section=ref_citation["section"],
                page_number=ref_citation["page_number"],
                table_number=ref_citation.get("clause_id"),
                drawing_reference=None,
                extracted_text=ref_citation["excerpt"],
                extracted_value=ref_citation["document_code"],
                highlight_term=ref_citation.get("clause_id") or ref_citation["document_code"],
                source_location=f"{ref_citation['document_code']} | {ref_citation['section']} | Page {ref_citation['page_number']}",
            ))

        next_index += 1

    run.duration_ms = int((time.perf_counter() - t0) * 1000)
    db.commit()
    db.refresh(run)
    return run
