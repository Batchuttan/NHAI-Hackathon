import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.models.document import Document, DocumentPage
from app.models.extracted_data import ExtractedEntity
from app.models.job import ProcessingJob
from app.services.document_service import classify_document, parse_document_file
from app.services.extraction_service import extract_entities_from_page
from app.services.validation_service import execute_project_validation
from app.utils.logging import logger


def _update_job(
    db: Session,
    job: Optional[ProcessingJob],
    status: str,
    progress: int,
    stage: str,
    pages_processed: int = 0,
    total_pages: int = 0,
    duration_ms: Optional[int] = None,
    error_message: Optional[str] = None,
) -> None:
    if not job:
        return
    job.status = status
    job.progress = progress
    job.current_stage = stage
    job.pages_processed = pages_processed
    job.total_pages = total_pages
    if duration_ms is not None:
        job.duration_ms = duration_ms
    job.error_message = error_message
    db.commit()


def process_document_sync(
    db: Session,
    document_id: str,
    job_id: Optional[str] = None,
    auto_validate: bool = False,
) -> None:
    """
    Process a single document end-to-end: parse pages, OCR if needed, classify, extract entities.
    Tracks real ProcessingJob stage & page counts without fabricating progress percentages.
    """
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        return

    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first() if job_id else None
    if job and job.status == "Cancelled":
        doc.processing_status = "cancelled"
        db.commit()
        return

    t0 = time.perf_counter()
    try:
        doc.processing_status = "parsing"
        doc.processing_progress = 15
        doc.processing_error = None
        db.commit()
        _update_job(db, job, "Processing", 15, "Parsing document pages & tables")

        file_path = Path(doc.storage_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Stored file missing: {doc.filename}")

        parsed = parse_document_file(file_path, doc.file_ext)
        total_pages = int(parsed["page_count"])

        if job:
            db.refresh(job)
            if job.status == "Cancelled":
                doc.processing_status = "cancelled"
                db.commit()
                return

        if parsed.get("ocr_pages_count", 0) > 0:
            _update_job(db, job, "OCR Processing", 45, "Running OCR on scanned pages", 0, total_pages)

        doc.processing_progress = 55
        doc.processing_status = "extracting"
        db.commit()
        _update_job(db, job, "Extracting", 55, "Extracting structured engineering entities", 0, total_pages)

        auto_type, conf = classify_document(
            doc.original_filename,
            parsed["sample_text"],
            table_headers=parsed.get("table_headers"),
            metadata=parsed.get("metadata"),
        )
        doc.auto_classified_type = auto_type
        doc.classification_confidence = conf
        if not doc.doc_type or doc.doc_type in {"Auto", "Other"}:
            doc.doc_type = auto_type

        db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).delete()
        db.query(ExtractedEntity).filter(ExtractedEntity.document_id == doc.id).delete()
        db.flush()

        pages_list = parsed["pages"]
        for idx, p in enumerate(pages_list, start=1):
            page_row = DocumentPage(
                document_id=doc.id,
                page_number=p["page_number"],
                section_title=p["section_title"],
                text_content=p["text_content"],
                extraction_method=p["extraction_method"],
                ocr_confidence=p["ocr_confidence"],
                tables_json=p["tables_json"],
                images_count=p["images_count"],
            )
            db.add(page_row)

            entities = extract_entities_from_page(
                project_id=doc.project_id,
                document_id=doc.id,
                page_number=p["page_number"],
                section_title=p["section_title"],
                text_content=p["text_content"],
                tables_json=p["tables_json"],
                extraction_method=p["extraction_method"],
                ocr_confidence=p["ocr_confidence"],
            )
            for ent in entities:
                db.add(ExtractedEntity(**ent))

            if total_pages > 0 and (idx % 10 == 0 or idx == total_pages):
                pct = 55 + int((idx / total_pages) * 40)
                doc.processing_progress = pct
                _update_job(db, job, "Extracting", pct, f"Extracted page {idx} of {total_pages}", idx, total_pages)

        duration_ms = int((time.perf_counter() - t0) * 1000)
        doc.page_count = total_pages
        doc.tables_detected = parsed["tables_detected"]
        doc.images_detected = parsed["images_detected"]
        doc.ocr_pages_count = parsed["ocr_pages_count"]
        doc.extracted_text_status = parsed.get("extracted_text_status", "completed")
        doc.metadata_json = {
            **(doc.metadata_json or {}),
            "warnings": parsed.get("warnings", []),
            "image_only_pages_count": parsed.get("image_only_pages_count", 0),
        }
        doc.processing_status = "completed"
        doc.processing_progress = 100
        doc.processing_time_ms = duration_ms
        doc.last_processed_at = datetime.now(timezone.utc)
        db.commit()
        _update_job(db, job, "Completed", 100, "Completed", total_pages, total_pages, duration_ms=duration_ms)

        if auto_validate:
            execute_project_validation(db, doc.project_id, module_name="Full Validation")

        logger.info(f"Processed document {doc.original_filename} ({doc.page_count} pages) in {duration_ms}ms")
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        logger.error(f"Failed processing document {document_id}: {exc}")
        doc.processing_status = "failed"
        doc.processing_error = str(exc)
        doc.extracted_text_status = "failed"
        db.commit()
        _update_job(
            db,
            job,
            "Failed",
            0,
            "Failed",
            0,
            doc.page_count,
            duration_ms=duration_ms,
            error_message=str(exc),
        )


def process_document_background(
    document_id: str,
    job_id: Optional[str] = None,
    auto_validate: bool = False,
) -> None:
    """Background task wrapper with its own DB session."""
    db = SessionLocal()
    try:
        process_document_sync(db, document_id, job_id=job_id, auto_validate=auto_validate)
    finally:
        db.close()
