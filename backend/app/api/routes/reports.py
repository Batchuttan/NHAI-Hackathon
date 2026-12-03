import uuid
from collections import Counter
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from pydantic import BaseModel, Field

from app.config import get_settings
from app.db.database import get_db
from app.models.document import Document
from app.models.extracted_data import ReferenceChunk, ReferenceDocument
from app.models.finding import Finding
from app.models.job import EvaluationRun
from app.models.project import Project
from app.models.review import Report
from app.models.user import User
from app.models.validation import ValidationRun
from app.schemas.report import (
    DashboardAnalyticsOut,
    ReferenceChunkOut,
    ReferenceDocumentOut,
    ReferenceSearchResult,
    ReportOut,
)
from app.services.auth_service import get_current_user, require_project_access
from app.services.evaluation_service import evaluate_project_against_ground_truth
from app.services.evidence_service import (
    ingest_reference_document,
    search_reference_chunks,
    update_and_reindex_reference,
)
from app.services.report_service import (
    build_report_payload,
    export_report_csv,
    export_report_pdf,
    save_report_record,
)
from app.utils.file_utils import (
    FileValidationError,
    safe_storage_path,
    sanitize_filename,
    sha256_bytes,
    validate_extension,
    validate_file_signature,
)

router = APIRouter(tags=["Reports & Reference Library"])
settings = get_settings()


@router.get("/dashboard/analytics", response_model=DashboardAnalyticsOut)
def get_dashboard_analytics(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    proj_q = db.query(Project)
    if current_user.role not in {"admin", "principal_expert"}:
        proj_q = proj_q.filter((Project.owner_id == current_user.id) | (Project.owner_id.is_(None)))
    projects = proj_q.all()
    allowed_pids = [p.id for p in projects]

    if project_id:
        require_project_access(db, project_id, current_user)
        target_pids = [project_id]
    else:
        target_pids = allowed_pids

    if target_pids:
        docs = db.query(Document).filter(Document.project_id.in_(target_pids)).all()
        findings = db.query(Finding).filter(Finding.project_id.in_(target_pids)).all()
        runs = db.query(ValidationRun).filter(ValidationRun.project_id.in_(target_pids)).all()
    else:
        docs, findings, runs = [], [], []

    sev_counts = Counter(f.severity for f in findings)
    cat_counts = Counter(f.category for f in findings)
    doc_status_counts = Counter(d.processing_status for d in docs)

    val_passed = sum(r.passed_checks for r in runs)
    val_warn = sum(r.warning_checks for r in runs)
    val_fail = sum(r.failed_checks for r in runs)

    pending_docs = sum(1 for d in docs if d.processing_status != "completed")
    docs_with_findings = {f.source_document_id for f in findings if f.source_document_id} | {
        f.related_document_id for f in findings if f.related_document_id
    }

    latest_eval = None
    if target_pids:
        latest_eval = (
            db.query(EvaluationRun)
            .filter(EvaluationRun.project_id.in_(target_pids))
            .order_by(EvaluationRun.created_at.desc())
            .first()
        )

    eval_payload = (
        {
            "status": f"Evaluated ({latest_eval.dataset_name})",
            "entity_precision": latest_eval.entity_precision,
            "entity_recall": latest_eval.entity_recall,
            "entity_f1": latest_eval.entity_f1,
            "finding_precision": latest_eval.finding_precision,
            "finding_recall": latest_eval.finding_recall,
            "finding_f1": latest_eval.finding_f1,
            "cross_doc_match_accuracy": latest_eval.cross_doc_match_accuracy,
            "documents_processed": doc_status_counts.get("completed", 0),
            "pages_processed": sum(d.page_count for d in docs if d.processing_status == "completed"),
            "avg_processing_time_ms": (
                round(
                    sum(d.processing_time_ms or 0 for d in docs if d.processing_time_ms)
                    / max(1, sum(1 for d in docs if d.processing_time_ms))
                )
                if any(d.processing_time_ms for d in docs)
                else 0
            ),
        }
        if latest_eval
        else {
            "status": "Evaluation dataset not yet configured.",
            "documents_processed": doc_status_counts.get("completed", 0),
            "pages_processed": sum(d.page_count for d in docs if d.processing_status == "completed"),
            "avg_processing_time_ms": (
                round(
                    sum(d.processing_time_ms or 0 for d in docs if d.processing_time_ms)
                    / max(1, sum(1 for d in docs if d.processing_time_ms))
                )
                if any(d.processing_time_ms for d in docs)
                else 0
            ),
        }
    )

    return DashboardAnalyticsOut(
        total_projects=len(projects),
        total_documents=len(docs),
        documents_processed=doc_status_counts.get("completed", 0),
        documents_requiring_review=max(pending_docs, len(docs_with_findings)),
        total_pages_processed=sum(d.page_count for d in docs if d.processing_status == "completed"),
        total_findings=len(findings),
        critical_findings=sev_counts.get("CRITICAL", 0),
        major_findings=sev_counts.get("MAJOR", 0),
        minor_findings=sev_counts.get("MINOR", 0),
        advisory_findings=sev_counts.get("ADVISORY", 0),
        findings_by_severity=[
            {"name": sev, "count": sev_counts.get(sev, 0)}
            for sev in ["CRITICAL", "MAJOR", "MINOR", "ADVISORY"]
        ],
        findings_by_category=[
            {"name": cat, "count": cnt}
            for cat, cnt in cat_counts.most_common(10)
        ],
        documents_status_chart=[
            {"name": st.title(), "count": cnt}
            for st, cnt in doc_status_counts.items()
        ],
        validation_status_chart=[
            {"name": "Passed", "count": val_passed},
            {"name": "Warnings", "count": val_warn},
            {"name": "Failed", "count": val_fail},
        ],
        evaluation_metrics=eval_payload,
    )


class GroundTruthEvaluationRequest(BaseModel):
    dataset_name: str = Field(default="Labelled Evaluation Benchmark")
    expected_entities: List[dict] = Field(default_factory=list)
    expected_findings: List[dict] = Field(default_factory=list)


@router.post("/projects/{project_id}/evaluate")
def run_project_evaluation(
    project_id: str,
    payload: GroundTruthEvaluationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    ev = evaluate_project_against_ground_truth(
        db=db,
        project_id=project_id,
        dataset_name=payload.dataset_name,
        expected_entities=payload.expected_entities,
        expected_findings=payload.expected_findings,
    )
    return {
        "id": ev.id,
        "dataset_name": ev.dataset_name,
        "expected_entities_count": ev.expected_entities_count,
        "matched_entities_count": ev.matched_entities_count,
        "entity_precision": ev.entity_precision,
        "entity_recall": ev.entity_recall,
        "entity_f1": ev.entity_f1,
        "expected_findings_count": ev.expected_findings_count,
        "detected_findings_count": ev.detected_findings_count,
        "matched_findings_count": ev.matched_findings_count,
        "finding_precision": ev.finding_precision,
        "finding_recall": ev.finding_recall,
        "finding_f1": ev.finding_f1,
        "cross_doc_match_accuracy": ev.cross_doc_match_accuracy,
        "details": ev.details_json,
    }


@router.get("/projects/{project_id}/evaluation")
def get_project_evaluation(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    ev = (
        db.query(EvaluationRun)
        .filter(EvaluationRun.project_id == project_id)
        .order_by(EvaluationRun.created_at.desc())
        .first()
    )
    if not ev:
        return {"status": "Evaluation dataset not yet configured."}
    return {
        "id": ev.id,
        "status": f"Evaluated ({ev.dataset_name})",
        "dataset_name": ev.dataset_name,
        "entity_precision": ev.entity_precision,
        "entity_recall": ev.entity_recall,
        "entity_f1": ev.entity_f1,
        "finding_precision": ev.finding_precision,
        "finding_recall": ev.finding_recall,
        "finding_f1": ev.finding_f1,
        "cross_doc_match_accuracy": ev.cross_doc_match_accuracy,
        "created_at": ev.created_at,
    }


@router.post("/projects/{project_id}/report", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def generate_project_report(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    return save_report_record(db, project_id, generated_by=current_user.full_name)


@router.get("/projects/{project_id}/report")
def get_project_report(
    project_id: str,
    format: str = Query(default="json", pattern="^(json|csv|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    payload = build_report_payload(db, project_id)

    if format == "csv":
        csv_text = export_report_csv(payload)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="nhai_dpr_report_{project_id[:8]}.csv"'},
        )
    if format == "pdf":
        pdf_bytes = export_report_pdf(payload)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="nhai_dpr_report_{project_id[:8]}.pdf"'},
        )
    return payload


@router.get("/projects/{project_id}/reports", response_model=List[ReportOut])
def list_project_reports(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    return (
        db.query(Report)
        .filter(Report.project_id == project_id)
        .order_by(Report.created_at.desc())
        .all()
    )


@router.post("/references", response_model=ReferenceDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_reference_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    issuing_organization: str = Form(default="Authorized Technical Source"),
    document_code: str = Form(...),
    version_date: str = Form(default=""),
    is_authorized: bool = Form(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    try:
        ext = validate_extension(file.filename)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    raw_bytes = await file.read()
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Reference file exceeds size limit")

    try:
        validate_file_signature(raw_bytes, ext)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_hash = sha256_bytes(raw_bytes)
    clean_name = sanitize_filename(file.filename)
    target_path = safe_storage_path(settings.storage_path, "references", f"{uuid.uuid4().hex[:8]}_{clean_name}")
    target_path.write_bytes(raw_bytes)

    try:
        return ingest_reference_document(
            db=db,
            file_path=target_path,
            file_ext=ext,
            title=title,
            issuing_organization=issuing_organization,
            document_code=document_code,
            version_date=version_date,
            original_filename=clean_name,
            file_hash=file_hash,
            is_authorized=is_authorized,
        )
    except ValueError as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail=str(exc))


@router.put("/references/{reference_id}", response_model=ReferenceDocumentOut)
async def update_reference_document(
    reference_id: str,
    title: Optional[str] = Form(default=None),
    issuing_organization: Optional[str] = Form(default=None),
    document_code: Optional[str] = Form(default=None),
    version_date: Optional[str] = Form(default=None),
    is_authorized: Optional[bool] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ref = db.query(ReferenceDocument).filter(ReferenceDocument.id == reference_id).first()
    if not ref:
        raise HTTPException(status_code=404, detail="Reference document not found")

    new_path: Optional[Path] = None
    new_ext: Optional[str] = None
    new_name: Optional[str] = None
    new_hash: Optional[str] = None

    if file and file.filename:
        try:
            new_ext = validate_extension(file.filename)
            raw_bytes = await file.read()
            validate_file_signature(raw_bytes, new_ext)
        except FileValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        new_name = sanitize_filename(file.filename)
        new_hash = sha256_bytes(raw_bytes)
        new_path = safe_storage_path(settings.storage_path, "references", f"{uuid.uuid4().hex[:8]}_{new_name}")
        new_path.write_bytes(raw_bytes)

    return update_and_reindex_reference(
        db=db,
        ref_doc=ref,
        title=title,
        issuing_organization=issuing_organization,
        document_code=document_code,
        version_date=version_date,
        is_authorized=is_authorized,
        new_file_path=new_path,
        new_file_ext=new_ext,
        new_filename=new_name,
        new_hash=new_hash,
    )


@router.get("/references", response_model=List[ReferenceDocumentOut])
def list_references(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(ReferenceDocument).order_by(ReferenceDocument.created_at.desc()).all()


@router.get("/references/{reference_id}/chunks", response_model=List[ReferenceChunkOut])
def list_reference_chunks(
    reference_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(ReferenceChunk)
        .filter(ReferenceChunk.reference_document_id == reference_id)
        .order_by(ReferenceChunk.page_number)
        .all()
    )


@router.delete("/references/{reference_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reference(
    reference_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ref = db.query(ReferenceDocument).filter(ReferenceDocument.id == reference_id).first()
    if not ref:
        raise HTTPException(status_code=404, detail="Reference document not found")
    Path(ref.storage_path).unlink(missing_ok=True)
    db.delete(ref)
    db.commit()


@router.get("/references/search", response_model=List[ReferenceSearchResult])
def search_references(
    q: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return search_reference_chunks(db, q, top_k=5, min_score=0.15)
