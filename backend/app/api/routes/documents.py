import mimetypes
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import get_db
from app.models.document import Document, DocumentPage
from app.models.extracted_data import ExtractedEntity
from app.models.job import ProcessingJob
from app.models.user import User
from app.schemas.document import (
    DOCUMENT_CATEGORIES,
    DocumentClassifyUpdate,
    DocumentOut,
    DocumentPageOut,
    ExtractedEntityOut,
)
from app.services.auth_service import get_current_user, require_project_access
from app.utils.file_utils import (
    FileValidationError,
    safe_storage_path,
    sanitize_filename,
    sha256_bytes,
    validate_extension,
    validate_file_signature,
)
from app.workers.celery_app import is_redis_broker_configured, process_document_task
from app.workers.document_worker import process_document_background, process_document_sync

router = APIRouter(tags=["Documents"])
settings = get_settings()


@router.post("/projects/{project_id}/documents", response_model=List[DocumentOut], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    project_id: str,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    doc_type: str = Form(default="Auto"),
    process_immediately: bool = Form(default=True),
    sync_mode: bool = Form(default=False),
    auto_validate: bool = Form(default=False),
    allow_duplicate: bool = Form(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)

    if doc_type != "Auto" and doc_type not in DOCUMENT_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid document classification '{doc_type}'")

    uploaded_docs: List[Document] = []
    for upload in files:
        if not upload.filename:
            raise HTTPException(status_code=400, detail="Missing filename on upload")

        try:
            ext = validate_extension(upload.filename)
        except FileValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        raw_bytes = await upload.read()
        if len(raw_bytes) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File '{upload.filename}' exceeds {settings.MAX_UPLOAD_SIZE_MB} MB size limit",
            )

        try:
            validate_file_signature(
                raw_bytes,
                ext,
                max_uncompressed_bytes=settings.MAX_ARCHIVE_UNCOMPRESSED_MB * 1024 * 1024,
            )
        except FileValidationError as exc:
            raise HTTPException(status_code=400, detail=f"{upload.filename}: {exc}")

        file_hash = sha256_bytes(raw_bytes)
        if not allow_duplicate:
            existing = (
                db.query(Document)
                .filter(Document.project_id == project_id, Document.file_hash == file_hash)
                .first()
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=f"Duplicate file detected: '{upload.filename}' has identical SHA-256 hash to '{existing.original_filename}'.",
                )

        clean_orig = sanitize_filename(upload.filename)
        stored_name = f"{uuid.uuid4().hex[:10]}_{clean_orig}"
        target_path = safe_storage_path(settings.storage_path, project_id, stored_name)

        try:
            target_path.write_bytes(raw_bytes)
            doc = Document(
                project_id=project_id,
                filename=target_path.name,
                original_filename=clean_orig,
                file_ext=ext,
                file_size_bytes=len(raw_bytes),
                file_hash=file_hash,
                storage_path=str(target_path),
                doc_type=doc_type if doc_type != "Auto" else "Other",
                processing_status="queued",
                processing_progress=0,
            )
            db.add(doc)
            db.flush()

            job = ProcessingJob(
                project_id=project_id,
                document_id=doc.id,
                job_type="document_process",
                status="Uploaded" if not process_immediately else "Queued",
                progress=0,
                current_stage="Uploaded" if not process_immediately else "Queued for processing",
            )
            db.add(job)
            db.commit()
            db.refresh(doc)
            db.refresh(job)
        except Exception as exc:
            db.rollback()
            target_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail=f"Failed to persist uploaded document: {exc}")

        if process_immediately:
            if sync_mode:
                process_document_sync(db, doc.id, job_id=job.id, auto_validate=auto_validate)
                db.refresh(doc)
            elif is_redis_broker_configured():
                task = process_document_task.delay(doc.id, job.id, auto_validate)
                job.celery_task_id = str(task.id)
                db.commit()
            else:
                background_tasks.add_task(process_document_background, doc.id, job.id, auto_validate)

        uploaded_docs.append(doc)

    return uploaded_docs


@router.get("/projects/{project_id}/documents", response_model=List[DocumentOut])
def list_project_documents(
    project_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    return (
        db.query(Document)
        .filter(Document.project_id == project_id)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    return doc


@router.get("/documents/{document_id}/file")
def download_or_preview_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    path = Path(doc.storage_path).resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored document file missing")
    mime_type, _ = mimetypes.guess_type(doc.original_filename)
    return FileResponse(
        path=str(path),
        media_type=mime_type or "application/octet-stream",
        filename=doc.original_filename,
        headers={"Content-Disposition": f'inline; filename="{doc.original_filename}"'},
    )


@router.patch("/documents/{document_id}/classify", response_model=DocumentOut)
def update_document_classification(
    document_id: str,
    payload: DocumentClassifyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.doc_type not in DOCUMENT_CATEGORIES:
        raise HTTPException(status_code=400, detail="Unsupported document classification")
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    doc.doc_type = payload.doc_type
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/documents/{document_id}/pages", response_model=List[DocumentPageOut])
def get_document_pages(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    return (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number)
        .all()
    )


@router.get("/documents/{document_id}/entities", response_model=List[ExtractedEntityOut])
def get_document_entities(
    document_id: str,
    entity_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    q = db.query(ExtractedEntity).filter(ExtractedEntity.document_id == document_id)
    if entity_type:
        q = q.filter(ExtractedEntity.entity_type == entity_type)
    return q.order_by(ExtractedEntity.page_number).all()


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    Path(doc.storage_path).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
